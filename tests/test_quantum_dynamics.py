"""Independent public-boundary regressions for bounded supplied dynamics samples."""

import math
from dataclasses import FrozenInstanceError

import pytest

from epsilonmu.quantum import (
    QuantumResult,
    Tolerance,
    check_energy_conservation,
    check_normalization,
)
from epsilonmu.verification import Status


H_X = ((0, 1), (1, 0))
H_ZERO = ((0, 0), (0, 0))
TOL = Tolerance(atol=1e-10, rtol=1e-10)
DECLARED = {
    "tolerance": TOL,
    "sample_error": 1e-14,
    "closed_system": True,
    "time_independent": True,
}


def grid(step=1 / 32, intervals=8, start=0):
    return tuple(start + index * step for index in range(intervals + 1))


def rabi(times, sign=-1):
    return tuple((math.cos(time), sign * 1j * math.sin(time)) for time in times)


def constant(times, state=(1, 0)):
    return tuple(state for _ in times)


@pytest.mark.parametrize("missing", ["closed_system", "time_independent"])
def test_model_assumptions_must_be_explicit(missing):
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    options = dict(DECLARED)
    del options[missing]
    times = grid()
    assert (
        check_schrodinger_residual(H_X, times, rabi(times), **options).status
        is Status.UNKNOWN
    )


def test_analytic_dynamics_passes_conditional_central_difference_bound():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    result = check_schrodinger_residual(H_X, times, rabi(times), **DECLARED)
    assert result.status is Status.PASS
    assert result.metrics["max_residual"] == pytest.approx(
        1 - math.sin(1 / 32) / (1 / 32)
    )
    assert result.metrics["truncation_allowance"] == pytest.approx(
        8 * (1 / 32) ** 2 / 6
    )


def test_reverse_phase_fails_dynamics_while_invariants_pass():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    states = rabi(times, sign=1)
    assert all(check_normalization(state).status is Status.PASS for state in states)
    assert (
        check_energy_conservation(
            H_X, states, closed_system=True, time_independent=True
        ).status
        is Status.PASS
    )
    result = check_schrodinger_residual(H_X, times, states, **DECLARED)
    assert result.status is Status.FAIL
    assert result.metrics["max_residual"] == pytest.approx(
        1 + math.sin(1 / 32) / (1 / 32)
    )


def test_observations_cover_only_interior_supplied_timestamps():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    result = check_schrodinger_residual(H_X, times, rabi(times), **DECLARED)
    assert isinstance(result, QuantumResult)
    assert result.timestamps == times
    assert isinstance(result.observations, tuple)
    assert tuple(row[0] for row in result.observations) == times[1:-1]
    assert len(result.observations) == len(times) - 2
    assert all(row[1] >= 0 and row[2] is not None for row in result.observations)
    assert result.scheme


def test_zero_hamiltonian_constant_state_passes_with_undefined_scaled_residual():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    result = check_schrodinger_residual(H_ZERO, times, constant(times), **DECLARED)
    assert result.status is Status.PASS
    assert result.metrics["max_residual"] == 0
    assert all(row[1:] == (0, None) for row in result.observations)


def test_smallest_supported_grid_has_one_interior_observation():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid(intervals=2)
    result = check_schrodinger_residual(H_X, times, rabi(times), **DECLARED)
    assert result.status is Status.PASS
    assert len(result.observations) == 1


def test_largest_supported_grid_is_accepted():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid(step=1 / 1024, intervals=255)
    result = check_schrodinger_residual(H_X, times, rabi(times), **DECLARED)
    assert result.status is Status.PASS
    assert len(result.observations) == 254


def test_nonzero_origin_is_supported_for_residual():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid(start=1)
    assert (
        check_schrodinger_residual(H_X, times, rabi(times), **DECLARED).status
        is Status.PASS
    )


@pytest.mark.parametrize(
    "declarations", [{}, {"tolerance": TOL}, {"sample_error": 1e-14}]
)
def test_residual_requires_both_accuracy_declarations(declarations):
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    assert (
        check_schrodinger_residual(H_X, times, rabi(times), **declarations).status
        is Status.UNKNOWN
    )


@pytest.mark.parametrize(
    "case",
    [
        "too_short",
        "too_long",
        "duplicate",
        "decreasing",
        "nonuniform",
        "nonfinite_time",
        "missing_state",
        "nonfinite_state",
        "unnormalized",
        "nonhermitian",
        "underresolved",
        "negative_error",
        "nonfinite_error",
        "open_system",
        "time_dependent",
        "invalid_tolerance",
    ],
)
def test_residual_unsupported_inputs_are_unknown(case):
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    states = rabi(times)
    hamiltonian = H_X
    kwargs = dict(DECLARED)
    if case == "too_short":
        times, states = times[:2], states[:2]
    elif case == "too_long":
        times = grid(step=1 / 1024, intervals=256)
        states = rabi(times)
    elif case == "duplicate":
        times = (0, 0, 1 / 16)
        states = rabi(times)
    elif case == "decreasing":
        times, states = times[::-1], states[::-1]
    elif case == "nonuniform":
        times = (0, 1 / 32, 3 / 32)
        states = rabi(times)
    elif case == "nonfinite_time":
        times = (0, float("inf"), 1)
        states = constant(times)
    elif case == "missing_state":
        states = states[:-1]
    elif case == "nonfinite_state":
        states = ((float("nan"), 0),) + states[1:]
    elif case == "unnormalized":
        states = constant(times, (2, 0))
    elif case == "nonhermitian":
        hamiltonian = ((0, 1), (1 + 1e-12, 0))
    elif case == "underresolved":
        times = grid(step=1, intervals=2)
        states = rabi(times)
    elif case == "negative_error":
        kwargs["sample_error"] = -1e-14
    elif case == "nonfinite_error":
        kwargs["sample_error"] = float("inf")
    elif case == "open_system":
        kwargs["closed_system"] = False
    elif case == "time_dependent":
        kwargs["time_independent"] = False
    elif case == "invalid_tolerance":
        kwargs["tolerance"] = Tolerance(atol=-1)
    assert (
        check_schrodinger_residual(hamiltonian, times, states, **kwargs).status
        is Status.UNKNOWN
    )


def test_property_tolerance_does_not_relax_normalization():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    result = check_schrodinger_residual(
        H_X,
        times,
        constant(times, (2, 0)),
        tolerance=Tolerance(atol=100),
        sample_error=1e-14,
    )
    assert result.status is Status.UNKNOWN


def test_result_snapshot_and_metrics_are_immutable():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = list(grid())
    states = [list(state) for state in rabi(times)]
    result = check_schrodinger_residual(H_X, times, states, **DECLARED)
    digest, timestamps, observations = (
        result.input_digest,
        result.timestamps,
        result.observations,
    )
    times[1] = 99
    states[1][0] = 99
    assert (result.input_digest, result.timestamps, result.observations) == (
        digest,
        timestamps,
        observations,
    )
    with pytest.raises((FrozenInstanceError, AttributeError)):
        result.scheme = "modified"
    with pytest.raises(TypeError):
        result.metrics["max_residual"] = 99


def test_hamiltonian_digest_is_independent_of_trajectory_samples():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    forward = check_schrodinger_residual(H_X, times, rabi(times), **DECLARED)
    reverse = check_schrodinger_residual(H_X, times, rabi(times, 1), **DECLARED)
    assert forward.hamiltonian_digest == reverse.hamiltonian_digest
    assert forward.hamiltonian_digest
    assert forward.input_digest != reverse.input_digest


def test_refinement_of_analytic_samples_passes_without_order_claim():
    from epsilonmu.quantum_dynamics import compare_refinement

    coarse, fine = grid(), grid(step=1 / 64, intervals=16)
    result = compare_refinement(
        H_X, coarse, rabi(coarse), H_X, fine, rabi(fine), **DECLARED
    )
    assert result.status is Status.PASS
    assert result.metrics["max_discrepancy"] == 0
    assert result.metrics["rms_discrepancy"] == 0
    assert result.metrics["coarse_residual"] == pytest.approx(
        1 - math.sin(1 / 32) / (1 / 32)
    )
    assert result.metrics["fine_residual"] == pytest.approx(
        1 - math.sin(1 / 64) / (1 / 64)
    )
    assert "order" not in result.metrics


def test_identically_wrong_trajectories_can_agree_but_fail_dynamics():
    from epsilonmu.quantum_dynamics import (
        check_schrodinger_residual,
        compare_refinement,
    )

    coarse, fine = grid(), grid(step=1 / 64, intervals=16)
    result = compare_refinement(
        H_X, coarse, constant(coarse), H_X, fine, constant(fine), **DECLARED
    )
    assert result.status is Status.PASS
    assert result.metrics["max_discrepancy"] == 0
    assert (
        check_schrodinger_residual(H_X, coarse, constant(coarse), **DECLARED).status
        is Status.FAIL
    )


def test_refinement_detects_disagreement_at_shared_samples():
    from epsilonmu.quantum_dynamics import compare_refinement

    coarse, fine = grid(), grid(step=1 / 64, intervals=16)
    result = compare_refinement(
        H_X, coarse, rabi(coarse), H_X, fine, rabi(fine, 1), **DECLARED
    )
    assert result.status is Status.FAIL
    assert result.metrics["max_discrepancy"] > 0
    assert result.metrics["rms_discrepancy"] > 0


@pytest.mark.parametrize(
    "case",
    [
        "duration",
        "hamiltonian",
        "initial",
        "duplicate",
        "nonmonotone",
        "nonfinite",
        "missing",
        "offgrid",
        "no_tolerance",
        "no_error",
    ],
)
def test_refinement_requires_supported_comparable_evidence(case):
    from epsilonmu.quantum_dynamics import compare_refinement

    coarse, fine = grid(), grid(step=1 / 64, intervals=16)
    coarse_states, fine_states = rabi(coarse), rabi(fine)
    fine_h = H_X
    kwargs = dict(DECLARED)
    if case == "duration":
        fine = grid(step=1 / 32, intervals=16)
        fine_states = rabi(fine)
    elif case == "hamiltonian":
        fine_h = ((0, 2), (2, 0))
    elif case == "initial":
        fine_states = ((0, 1),) + fine_states[1:]
    elif case == "duplicate":
        fine = (fine[0], fine[0]) + fine[2:]
    elif case == "nonmonotone":
        fine = fine[::-1]
        fine_states = fine_states[::-1]
    elif case == "nonfinite":
        fine_states = fine_states[:2] + ((float("inf"), 0),) + fine_states[3:]
    elif case == "missing":
        fine_states = fine_states[:-1]
    elif case == "offgrid":
        fine = fine[:3] + (fine[3] + 1 / 1024,) + fine[4:]
    elif case == "no_tolerance":
        kwargs.pop("tolerance")
    elif case == "no_error":
        kwargs.pop("sample_error")
    result = compare_refinement(
        H_X, coarse, coarse_states, fine_h, fine, fine_states, **kwargs
    )
    assert result.status is Status.UNKNOWN


def test_supplied_constant_samples_do_not_establish_between_sample_dynamics():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    # The same samples could be taken from cos(64*pi*t), sin(64*pi*t).
    # This deliberate alias has unseen motion; only the supplied grid is checked.
    times = grid()
    result = check_schrodinger_residual(H_ZERO, times, constant(times), **DECLARED)
    assert result.status is Status.PASS
    assert "supplied" in result.scope.lower() or "sample" in result.scope.lower()


def test_checkerboard_alias_can_pass_both_sampled_checks():
    from epsilonmu.quantum_dynamics import (
        check_schrodinger_residual,
        compare_refinement,
    )

    coarse, fine = grid(), grid(step=1 / 64, intervals=16)
    coarse_states = constant(coarse)
    fine_states = tuple(((-1) ** index, 0) for index in range(len(fine)))
    residual = check_schrodinger_residual(H_ZERO, fine, fine_states, **DECLARED)
    comparison = compare_refinement(
        H_ZERO, coarse, coarse_states, H_ZERO, fine, fine_states, **DECLARED
    )
    assert residual.status is Status.PASS
    assert comparison.status is Status.PASS
    assert residual.metrics["max_residual"] == 0
    assert comparison.metrics["max_discrepancy"] == 0
    assert "sample" in residual.scope.lower() or "supplied" in residual.scope.lower()


def test_record_preserves_dynamics_evidence_and_is_independent():
    from epsilonmu.quantum_dynamics import check_schrodinger_residual

    times = grid()
    result = check_schrodinger_residual(H_X, times, rabi(times), **DECLARED)
    record = result.as_record()
    assert tuple(record["timestamps"]) == result.timestamps
    assert record["hamiltonian_digest"] == result.hamiltonian_digest
    assert record["scheme"] == result.scheme
    assert len(record["observations"]) == len(result.observations)
    record["metrics"]["max_residual"] = 99
    assert result.metrics["max_residual"] != 99
