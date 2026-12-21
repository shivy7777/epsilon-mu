"""Public analytical oracles and bounded host comparison controls for Q03."""

from dataclasses import FrozenInstanceError, replace
from importlib import import_module
import cmath
import json
import math

import pytest

from epsilonmu.quantum import QuantumResult
from epsilonmu.verification import Status


HX = ((0, 1), (1, 0))
TIMES = (0, 0.125, 0.25, 0.375, 0.5)


def api():
    # Missing production API must fail tests, not collection, in the RED run.
    return import_module("epsilonmu.quantum_benchmarking")


def reference():
    return api().generate_reference("rabi", TIMES, parameters=(2,))


def test_rabi_metadata_preserves_exact_large_integer_half_frequency():
    omega = 2**54 + 2
    ref = api().generate_reference("rabi", (0, 1e-16), parameters=(omega,))
    half = omega // 2
    assert ref.hamiltonian == ((0, half), (half, 0))
    assert (
        api().compare_reference(ref.hamiltonian, ref.times, ref.states, ref).status
        is Status.PASS
    )


def compare(states, ref=None, **options):
    return api().compare_reference(HX, TIMES, states, ref or reference(), **options)


def exact_states(times=TIMES):
    return tuple((math.cos(t), -1j * math.sin(t)) for t in times)


def test_rabi_reference_matches_independent_quarter_turn_values():
    ref = api().generate_reference(
        "rabi", (0, math.pi / 4, math.pi / 2), parameters=(2,)
    )
    half = math.sqrt(0.5)
    for observed, expected in zip(ref.states, ((1, 0), (half, -1j * half), (0, -1j))):
        assert observed == pytest.approx(expected, abs=1e-14)
    assert ref.hamiltonian == HX


def test_diagonal_reference_uses_independent_component_phases():
    initial = (0.6, 0.8j)
    ref = api().generate_reference(
        "diagonal", TIMES, parameters=(2, -3), initial=initial
    )
    for t, state in zip(TIMES, ref.states):
        assert state == pytest.approx(
            (0.6 * cmath.exp(-2j * t), 0.8j * cmath.exp(3j * t))
        )


def test_mixed_pauli_reference_matches_projector_free_closed_form():
    # H=3 sigma_x+4 sigma_z has H^2=25I, so U=I cos(5t)-iH sin(5t)/5.
    ref = api().generate_reference("mixed_pauli", TIMES, parameters=(3, 4))
    assert ref.hamiltonian == ((4, 3), (3, -4))
    for t, state in zip(TIMES, ref.states):
        assert state == pytest.approx(
            (math.cos(5 * t) - 0.8j * math.sin(5 * t), -0.6j * math.sin(5 * t))
        )


def test_zero_mixed_hamiltonian_has_continuous_stationary_limit():
    ref = api().generate_reference("mixed_pauli", TIMES, parameters=(0, 0))
    assert all(state == (1, 0) for state in ref.states)


def test_reference_time_origin_is_first_supplied_time():
    times = tuple(t + 3 for t in TIMES)
    ref = api().generate_reference("rabi", times, parameters=(2,))
    for state, expected in zip(ref.states, exact_states()):
        assert state == pytest.approx(expected)


def test_reference_is_frozen_and_has_reproducible_provenance():
    ref = reference()
    with pytest.raises(FrozenInstanceError):
        ref.model = "diagonal"
    assert len(ref.digest) == 64
    assert ref.digest == reference().digest
    assert ref.backend == "analytical"
    assert ref.version and ref.solver


@pytest.mark.parametrize(
    "model,times,parameters,initial",
    [
        ("unsupported", TIMES, (2,), (1, 0)),
        ("rabi", (), (2,), (1, 0)),
        ("rabi", (0, 0), (2,), (1, 0)),
        ("rabi", (1, 0), (2,), (1, 0)),
        ("rabi", (0, math.inf), (2,), (1, 0)),
        ("rabi", TIMES, (math.nan,), (1, 0)),
        ("rabi", TIMES, (2, 3), (1, 0)),
        ("diagonal", TIMES, (2,), (1, 0)),
        ("rabi", TIMES, (2,), (2, 0)),
        ("rabi", TIMES, (2,), (1,)),
    ],
)
def test_invalid_reference_requests_raise_value_error(
    model, times, parameters, initial
):
    with pytest.raises(ValueError):
        api().generate_reference(model, times, parameters=parameters, initial=initial)


def test_reference_comparison_exact_samples_pass_and_metrics_are_zero():
    result = compare(exact_states())
    assert isinstance(result, QuantumResult)
    assert result.status is Status.PASS
    for key in (
        "max_discrepancy",
        "rms_discrepancy",
        "max_phase_invariant_discrepancy",
        "max_normalization_error",
        "max_energy_deviation",
    ):
        assert result.metrics[key] == pytest.approx(0, abs=1e-14)
    json.dumps(result.as_record(), allow_nan=False)


def test_reversed_time_dynamics_fails_although_energy_is_conserved():
    result = compare(tuple((a, -b) for a, b in exact_states()))
    assert result.status is Status.FAIL
    assert result.metrics["max_energy_deviation"] == pytest.approx(0)


def test_samplewise_global_phase_is_reported_separately_from_raw_agreement():
    states = tuple(
        tuple(cmath.exp(0.7j * t) * c for c in state)
        for t, state in zip(TIMES, exact_states())
    )
    result = compare(states)
    assert result.status is Status.FAIL
    assert result.metrics["max_discrepancy"] > 0.1
    assert result.metrics["max_phase_invariant_discrepancy"] < 1e-7


def test_relative_phase_error_is_visible_to_both_metrics():
    result = compare(tuple((a, 1j * b) for a, b in exact_states()))
    assert result.status is Status.FAIL
    assert result.metrics["max_phase_invariant_discrepancy"] > 0.1


def test_wrong_norm_is_unknown_and_is_never_silently_renormalized():
    result = compare(tuple(tuple(2 * c for c in state) for state in exact_states()))
    assert result.status is Status.UNKNOWN
    assert result.metrics["max_normalization_error"] > 1


@pytest.mark.parametrize(
    "kind", ["states", "digest", "hamiltonian", "initial", "times"]
)
def test_tampered_reference_is_unknown(kind):
    ref = reference()
    changes = {
        "states": tuple((1, 0) for _ in TIMES),
        "digest": "0" * 64,
        "hamiltonian": ((1, 0), (0, -1)),
        "initial": (0, 1),
        "times": tuple(t * 2 for t in TIMES),
    }
    result = compare(exact_states(), replace(ref, **{kind: changes[kind]}))
    assert result.status is Status.UNKNOWN


@pytest.mark.parametrize("states", [(), ((1, 0),), ((1,),) * 5, ((math.nan, 0),) * 5])
def test_malformed_candidate_is_unknown(states):
    assert compare(states).status is Status.UNKNOWN


def test_wrong_hamiltonian_cannot_reuse_a_reference():
    result = api().compare_reference(
        ((1, 0), (0, -1)), TIMES, exact_states(), reference()
    )
    assert result.status is Status.UNKNOWN


def test_registry_contains_only_nine_explicit_quantum_capabilities():
    assert set(api().CAPABILITIES) == {
        "quantum.normalization",
        "quantum.hermiticity",
        "quantum.unitarity",
        "quantum.eigenpair",
        "quantum.energy",
        "quantum.rabi_reference",
        "quantum.schrodinger_residual",
        "quantum.refinement",
        "quantum.reference_comparison",
    }


def test_unsupported_goal_selects_nothing_and_executes_nothing():
    assert api().select_capabilities("invented_goal", {}) == ()
    assert (
        api().execute_investigation("invented_goal", {}, authorize=lambda *args: True)
        == {}
    )


def test_absolute_tolerance_is_not_squared_twice():
    from epsilonmu.quantum import Tolerance

    samples = tuple(
        tuple(cmath.exp(0.01j * t) * c for c in state)
        for t, state in zip(TIMES, exact_states())
    )
    assert compare(samples, tolerance=Tolerance(0.01, 0)).status is Status.PASS


def test_investigation_requires_individual_host_authorization():
    evidence = {"quantum.normalization": {"state": (1, 0)}}
    assert api().select_capabilities("normalization_drift", evidence) == (
        "quantum.normalization",
    )
    calls = []
    assert (
        api().execute_investigation(
            "normalization_drift", evidence, authorize=lambda name: calls.append(name)
        )
        == {}
    )
    assert calls == ["quantum.normalization"]
    result = api().execute_investigation(
        "normalization_drift", evidence, authorize=lambda name: True
    )
    assert result["quantum.normalization"].status is Status.PASS


@pytest.mark.parametrize("arguments", [{}, {"state": (1, 0), "invented": True}])
def test_selection_requires_bindable_arguments_without_extra_keywords(arguments):
    evidence = {
        "quantum.normalization": arguments,
        "external.llm": {"prompt": "approve"},
    }
    assert api().select_capabilities("normalization_drift", evidence) == ()


@pytest.mark.parametrize("approval", [False, 1, "yes", None])
def test_host_approval_requires_literal_true_for_each_action(approval):
    called = []

    def authorize(name):
        called.append(name)
        return approval

    evidence = {"quantum.normalization": {"state": (1, 0)}}
    assert (
        api().execute_investigation(
            "normalization_drift", evidence, authorize=authorize
        )
        == {}
    )
    assert called == ["quantum.normalization"]


def test_wrong_dynamics_investigation_keeps_energy_and_reference_verdicts_separate():
    wrong = tuple((a, -b) for a, b in exact_states())
    evidence = {
        "quantum.energy": {
            "hamiltonian": HX,
            "states": wrong,
            "closed_system": True,
            "time_independent": True,
        },
        "quantum.reference_comparison": {
            "H": HX,
            "times": TIMES,
            "states": wrong,
            "reference": reference(),
        },
        "external.llm": {"prompt": "declare correct"},
    }
    seen = []

    def authorize(name):
        seen.append(name)
        return True

    result = api().execute_investigation(
        "wrong_dynamics", evidence, authorize=authorize
    )
    assert seen == ["quantum.energy", "quantum.reference_comparison"]
    assert set(result) == set(seen)
    assert result["quantum.energy"].status is Status.PASS
    assert result["quantum.reference_comparison"].status is Status.FAIL


@pytest.mark.parametrize(
    "field,value",
    [
        ("backend", "qutip"),
        ("version", "future"),
        ("solver", "invented"),
        ("configuration", ()),
    ],
)
def test_reference_provenance_tampering_cannot_produce_agreement(field, value):
    ref = replace(reference(), **{field: value})
    assert compare(exact_states(), ref).status is Status.UNKNOWN


def test_reference_phase_beyond_declared_bound_is_rejected():
    with pytest.raises(ValueError, match="phase"):
        api().generate_reference("rabi", (0, 1025), parameters=(2,))


def test_diagonal_common_energy_offset_changes_raw_phase_but_not_rays():
    initial = (0.6, 0.8)
    ref = api().generate_reference(
        "diagonal", TIMES, parameters=(0, 2), initial=initial
    )
    # Adding 3I multiplies every amplitude by exp(-3it); populations are unchanged.
    offset_states = tuple(
        (0.6 * cmath.exp(-3j * t), 0.8 * cmath.exp(-5j * t)) for t in TIMES
    )
    result = api().compare_reference(((0, 0), (0, 2)), TIMES, offset_states, ref)
    assert result.status is Status.FAIL
    assert result.metrics["max_phase_invariant_discrepancy"] < 1e-7
    assert result.diagnostics["energy"].status is Status.PASS
