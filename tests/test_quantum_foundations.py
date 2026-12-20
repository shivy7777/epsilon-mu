"""Public, supplied-input controls for the bounded two-level quantum checks.

The Rabi oracle uses the known quarter turns of exp(-i * t * sigma_x),
not a production propagator. Invariant and reference verdicts stay separate.
"""

from dataclasses import FrozenInstanceError
from importlib import import_module
import math

import pytest

from epsilonmu.verification import Status


IDENTITY = ((1, 0), (0, 1))
SIGMA_X = ((0, 1), (1, 0))
SIGMA_Y = ((0, -1j), (1j, 0))
SIGMA_Z = ((1, 0), (0, -1))
GROUND = (1, 0)


def quantum():
    # Import inside each test so the missing API produces test failures, not a
    # collection error or fixture setup error, in the preimplementation RED run.
    return import_module("epsilonmu.quantum")


def assert_status(result, expected):
    assert result.status is expected, result.reason
    assert isinstance(result.reason, str) and result.reason
    return result


def rabi_quarter_turns():
    # omega=2 gives exp(-i*t*sigma_x)|0>=(cos(t), -i*sin(t)).
    # At t=0, pi/4, pi/2 the amplitudes are known without a numerical solver.
    half = math.sqrt(0.5)
    return [0, math.pi / 4, math.pi / 2], [(1, 0), (half, -1j * half), (0, -1j)]


@pytest.mark.parametrize(
    "state", [GROUND, (0, 1j), (math.sqrt(0.5), 1j * math.sqrt(0.5))]
)
def test_normalized_real_and_complex_states_pass(state):
    assert_status(quantum().check_normalization(state), Status.PASS)


@pytest.mark.parametrize("state", [(0, 0), (2, 0)])
def test_finite_wrong_norm_fails_without_renormalizing(state):
    assert_status(quantum().check_normalization(state), Status.FAIL)


@pytest.mark.parametrize("state", [(1,), (math.nan, 0), (True, 0)])
def test_malformed_nonfinite_or_boolean_state_is_unknown(state):
    assert_status(quantum().check_normalization(state), Status.UNKNOWN)


@pytest.mark.parametrize("atol,rtol", [(-1, 0), (0, -1), (math.inf, 0), (0, math.nan)])
def test_invalid_tolerances_cannot_produce_a_verdict(atol, rtol):
    q = quantum()
    assert_status(
        q.check_normalization(GROUND, tolerance=q.Tolerance(atol=atol, rtol=rtol)),
        Status.UNKNOWN,
    )


def test_result_preserves_metadata_and_is_immutable():
    q = quantum()
    tolerance = q.Tolerance(atol=1e-9, rtol=2e-9)
    result = assert_status(
        q.check_normalization(GROUND, tolerance=tolerance), Status.PASS
    )
    assert isinstance(result.name, str) and result.name
    assert isinstance(result.input_digest, str) and result.input_digest
    assert result.assumptions
    assert result.tolerance == tolerance
    assert result.scope
    assert result.provenance
    with pytest.raises((FrozenInstanceError, AttributeError, TypeError)):
        result.status = Status.FAIL
    with pytest.raises(TypeError):
        result.metrics["fabricated_metric"] = 0


def test_digest_tracks_supplied_values_without_mutating_them():
    q = quantum()
    state = [1, 0]
    first = q.check_normalization(state)
    same = q.check_normalization([1, 0])
    changed = q.check_normalization([0, 1])
    assert first.input_digest == same.input_digest
    assert first.input_digest != changed.input_digest
    assert state == [1, 0]


@pytest.mark.parametrize("hamiltonian", [SIGMA_Z, ((2, 1 + 2j), (1 - 2j, -3))])
def test_real_and_complex_hermitian_matrices_pass(hamiltonian):
    assert_status(quantum().check_hermiticity(hamiltonian), Status.PASS)


@pytest.mark.parametrize(
    "hamiltonian", [((0, 1j), (1j, 0)), ((1j, 0), (0, 1)), ((1, 1), (0, 2))]
)
def test_nonhermitian_matrices_fail_even_with_real_eigenvalues(hamiltonian):
    # The triangular example has real eigenvalues 1,2; that is insufficient.
    assert_status(quantum().check_hermiticity(hamiltonian), Status.FAIL)


def test_nonfinite_matrix_is_unknown():
    assert_status(
        quantum().check_hermiticity(((1, 0), (0, complex(0, math.inf)))), Status.UNKNOWN
    )


def test_complex_unitary_passes():
    assert_status(quantum().check_unitarity(((1j, 0), (0, -1))), Status.PASS)


@pytest.mark.parametrize("operator", [((1, 1), (0, 1)), ((2, 0), (0, 2))])
def test_finite_nonunitary_operators_fail(operator):
    assert_status(quantum().check_unitarity(operator), Status.FAIL)


def test_malformed_operator_is_unknown():
    assert_status(quantum().check_unitarity(((1, 0),)), Status.UNKNOWN)


def test_unitarity_does_not_certify_hamiltonian_evolution():
    q = quantum()
    times, _ = rabi_quarter_turns()
    # Identity is unitary, but at pi/2 sigma_x transfers |0> entirely to |1>.
    assert_status(q.check_unitarity(IDENTITY), Status.PASS)
    assert_status(q.check_rabi_trajectory(2, times, [GROUND] * 3), Status.FAIL)


@pytest.mark.parametrize(
    "hamiltonian,energy,vector", [(SIGMA_Z, 1, (3, 0)), (SIGMA_Y, 1, (1, 1j))]
)
def test_exact_real_and_complex_eigenpairs_pass(hamiltonian, energy, vector):
    # sigma_y*(1,i)=(1,i), and an eigenvector need not be normalized.
    result = assert_status(
        quantum().check_eigenpair(hamiltonian, energy, vector), Status.PASS
    )
    assert result.metrics["absolute_residual"] == 0
    assert result.metrics["scaled_residual"] == 0


def test_wrong_eigenpair_reports_independently_known_residual():
    # (H-EI)*(0,1)=(0,-2), so its Euclidean norm is exactly 2.
    result = assert_status(quantum().check_eigenpair(SIGMA_Z, 1, (0, 1)), Status.FAIL)
    assert result.metrics["absolute_residual"] == pytest.approx(2)
    assert result.metrics["scaled_residual"] > 0


def test_zero_eigenvector_is_unknown():
    assert_status(quantum().check_eigenpair(SIGMA_Z, 1, (0, 0)), Status.UNKNOWN)


def test_nonhermitian_eigenpair_is_outside_scope():
    assert_status(
        quantum().check_eigenpair(((1, 1), (0, 2)), 1, (1, 0)), Status.UNKNOWN
    )


def test_complex_typed_energy_is_unsupported_even_when_imaginary_part_is_zero():
    assert_status(quantum().check_eigenpair(SIGMA_Z, 1 + 0j, GROUND), Status.UNKNOWN)


def energy_check(q, hamiltonian, states, **kwargs):
    return q.check_energy_conservation(
        hamiltonian, states, time_independent=True, closed_system=True, **kwargs
    )


def test_energy_conservation_passes_for_constant_expectation():
    result = assert_status(
        energy_check(quantum(), SIGMA_Z, [GROUND, GROUND]), Status.PASS
    )
    assert result.metrics["max_energy_deviation"] == 0


def test_energy_drift_has_exact_known_magnitude():
    # <0|sigma_z|0>=1, <1|sigma_z|1>=-1: deviation is exactly 2.
    result = assert_status(
        energy_check(quantum(), SIGMA_Z, [GROUND, (0, 1)]), Status.FAIL
    )
    assert result.metrics["max_energy_deviation"] == pytest.approx(2)


def test_energy_expectation_uses_complex_conjugation():
    half = math.sqrt(0.5)
    state = (half, 1j * half)
    phased = (1j * half, -half)
    # These differ by global phase i. For H=[[1,-i],[i,0]], both energies
    # are 3/2; incorrectly using transpose instead of adjoint flips a term.
    result = assert_status(
        energy_check(quantum(), ((1, -1j), (1j, 0)), [state, phased]), Status.PASS
    )
    assert result.metrics["max_energy_deviation"] == pytest.approx(0, abs=1e-14)


@pytest.mark.parametrize(
    "assumptions",
    [
        {},
        {"time_independent": False, "closed_system": True},
        {"time_independent": True, "closed_system": False},
    ],
)
def test_energy_requires_explicit_supported_assumptions(assumptions):
    assert_status(
        quantum().check_energy_conservation(SIGMA_Z, [GROUND, GROUND], **assumptions),
        Status.UNKNOWN,
    )


def test_scaled_states_are_rejected_before_energy_comparison():
    # Renormalizing would hide that the supplied evidence is invalid.
    assert_status(energy_check(quantum(), SIGMA_Z, [(2, 0), (2, 0)]), Status.UNKNOWN)


def test_energy_requires_exactly_hermitian_represented_input():
    hamiltonian = ((1, 1e-12), (0, -1))
    q = quantum()
    assert_status(q.check_hermiticity(hamiltonian), Status.PASS)
    assert_status(energy_check(q, hamiltonian, [GROUND, GROUND]), Status.UNKNOWN)


@pytest.mark.parametrize("states", [[GROUND], [GROUND] * 257])
def test_energy_sample_count_is_bounded(states):
    assert_status(energy_check(quantum(), SIGMA_Z, states), Status.UNKNOWN)


def test_independent_rabi_quarter_turn_reference_passes():
    times, states = rabi_quarter_turns()
    result = assert_status(
        quantum().check_rabi_trajectory(2, times, states), Status.PASS
    )
    assert result.metrics["max_reference_discrepancy"] == pytest.approx(0, abs=1e-14)


def test_rabi_reference_allows_independent_global_phases():
    times, states = rabi_quarter_turns()
    phased = [
        tuple(phase * amplitude for amplitude in state)
        for phase, state in zip([1j, -1, -1j], states)
    ]
    assert_status(quantum().check_rabi_trajectory(2, times, phased), Status.PASS)


def test_reverse_rabi_phase_passes_invariants_but_fails_reference():
    q = quantum()
    times, states = rabi_quarter_turns()
    reversed_states = [
        tuple(complex(value).conjugate() for value in state) for state in states
    ]
    for state in reversed_states:
        assert_status(q.check_normalization(state), Status.PASS)
    assert_status(energy_check(q, SIGMA_X, reversed_states), Status.PASS)
    result = assert_status(
        q.check_rabi_trajectory(2, times, reversed_states), Status.FAIL
    )
    # At pi/4, forward and reversed states are orthogonal.
    assert result.metrics["max_reference_discrepancy"] > 0.9


def test_wrong_initial_state_fails_rabi_reference():
    assert_status(
        quantum().check_rabi_trajectory(0, [0, 1], [(0, 1), (0, 1)]), Status.FAIL
    )


def test_unnormalized_rabi_states_are_unknown():
    assert_status(
        quantum().check_rabi_trajectory(0, [0, 1], [(2, 0), (2, 0)]), Status.UNKNOWN
    )


@pytest.mark.parametrize("times", [[1, 2], [0, 0], [0, -1]])
def test_rabi_times_require_zero_origin_and_strict_increase(times):
    assert_status(
        quantum().check_rabi_trajectory(0, times, [GROUND, GROUND]), Status.UNKNOWN
    )


def test_rabi_state_and_time_counts_must_match():
    assert_status(
        quantum().check_rabi_trajectory(0, [0, 1], [GROUND] * 3), Status.UNKNOWN
    )


def test_rabi_sample_count_is_bounded():
    assert_status(
        quantum().check_rabi_trajectory(0, list(range(257)), [GROUND] * 257),
        Status.UNKNOWN,
    )


@pytest.mark.parametrize("omega", [True, math.nan])
def test_unsupported_rabi_frequency_is_unknown(omega):
    assert_status(
        quantum().check_rabi_trajectory(omega, [0, 1], [GROUND, GROUND]), Status.UNKNOWN
    )


def test_slight_nonunitarity_has_known_residual():
    delta = 2.0**-20
    result = quantum().check_unitarity(((1 + delta, 0), (0, 1)))
    assert_status(result, Status.FAIL)
    assert result.metrics["unitarity_residual"] == 2 * delta + delta**2


@pytest.mark.parametrize(
    "kind,value",
    [
        ("state", ((1, 0), (0, 1))),
        ("state", (object(), 0)),
        ("matrix", (1, 0, 0, 1)),
        ("matrix", ((1, 0, 0),) * 3),
        ("matrix", ((True, 0), (0, 1))),
        ("matrix", ((1, 0), (0, math.nan))),
    ],
)
def test_additional_malformed_domains_abstain(kind, value):
    q = quantum()
    check = q.check_normalization if kind == "state" else q.check_hermiticity
    assert_status(check(value), Status.UNKNOWN)


@pytest.mark.parametrize(
    "times,states",
    [
        ((0, math.inf), (GROUND, GROUND)),
        ((0, 1), (GROUND, (math.inf, 0))),
        ((0, 1), (GROUND, (complex(math.nan, 0), 0))),
    ],
)
def test_nonfinite_rabi_evidence_abstains(times, states):
    assert_status(quantum().check_rabi_trajectory(2, times, states), Status.UNKNOWN)


def test_tolerances_assumptions_and_check_kind_are_digested():
    q = quantum()
    first = q.check_normalization(GROUND)
    assert (
        first.input_digest
        != q.check_normalization(GROUND, tolerance=q.Tolerance(1e-8, 0)).input_digest
    )
    assert (
        q.check_hermiticity(IDENTITY).input_digest
        != q.check_unitarity(IDENTITY).input_digest
    )
    supplied = q.check_energy_conservation(
        SIGMA_Z, (GROUND, GROUND), time_independent=True, closed_system=True
    )
    unsupported = q.check_energy_conservation(
        SIGMA_Z, (GROUND, GROUND), time_independent=False, closed_system=True
    )
    assert supplied.input_digest != unsupported.input_digest
    norm_tolerance = q.Tolerance(1e-9, 0)
    changed = q.check_energy_conservation(
        SIGMA_Z,
        (GROUND, GROUND),
        time_independent=True,
        closed_system=True,
        normalization_tolerance=norm_tolerance,
    )
    assert supplied.input_digest != changed.input_digest
    assert changed.normalization_tolerance == norm_tolerance


def test_reference_digest_is_independent_of_candidate_states():
    q = quantum()
    times, states = rabi_quarter_turns()
    correct = q.check_rabi_trajectory(2, times, states)
    wrong = q.check_rabi_trajectory(2, times, [GROUND] * 3)
    assert correct.reference_digest == wrong.reference_digest
    assert correct.input_digest != wrong.input_digest
    assert (
        correct.reference_digest
        != q.check_rabi_trajectory(1, times, states).reference_digest
    )
    assert len(correct.reference_digest) == 64


def test_reporting_records_are_copies_and_cannot_become_classical_evidence():
    from epsilonmu.reporting import scientific_report

    result = quantum().check_normalization(GROUND)
    record = result.as_record()
    record["metrics"]["norm_squared"] = 999
    record["tolerance"]["atol"] = 999
    record["assumptions"].clear()
    assert result.metrics["norm_squared"] == 1
    assert result.tolerance.atol == 1e-10
    assert result.assumptions
    record = dict(result.as_record(), id="Q1")
    state = dict(
        run_id="classical-run",
        overall="INCONCLUSIVE",
        calls=[],
        hypotheses=[],
        findings=[record],
    )
    proposal = dict(
        defects=[
            dict(
                predicate="energy_exceeds_tolerance",
                scope=result.scope,
                evidence_ids=["Q1"],
                supporting_ids=["Q1"],
                contradicting_ids=[],
            )
        ]
    )
    report = scientific_report(state, proposal)
    assert (
        report["assertion_assessments"][0]["classification"]
        == "unsupported_suspected_defect"
    )
    assert report["verdict"] == "INCONCLUSIVE"


def test_norm_preserving_wrong_dynamics_can_fail_energy_and_reference():
    q = quantum()
    times, _ = rabi_quarter_turns()
    half = math.sqrt(0.5)
    states = (GROUND, (half, half), (0, 1))
    assert all(q.check_normalization(s).status is Status.PASS for s in states)
    assert energy_check(q, SIGMA_X, states).status is Status.FAIL
    assert q.check_rabi_trajectory(2, times, states).status is Status.FAIL
