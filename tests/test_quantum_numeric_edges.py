"""Boundary calculations independently derived for represented two-level inputs."""

import importlib
import math

import pytest


def api():
    return importlib.import_module("epsilonmu.quantum")


@pytest.mark.parametrize("amplitude", [1e-200, 1e200])
def test_wrong_eigenvector_cannot_hide_by_amplitude_scaling(amplitude):
    q = api()
    result = q.check_eigenpair(((1, 0), (0, -1)), 0, (amplitude, 0))
    assert result.status.value == "FAIL"
    assert result.metrics["absolute_residual"] > 0
    assert result.metrics["scaled_residual"] == pytest.approx(0.5)


def test_exact_large_integer_eigenpair_avoids_binary64_conversion():
    q = api()
    energy = 10**400
    result = q.check_eigenpair(((energy, 0), (0, -energy)), energy, (1, 0))
    assert result.status.value == "PASS"
    assert result.metrics["absolute_residual"] == 0
    assert result.metrics["scaled_residual"] == 0


def test_zero_operator_has_exact_zero_residual_without_fabricated_ratio():
    result = api().check_eigenpair(((0, 0), (0, 0)), 0, (1e300, 1e300))
    assert result.status.value == "PASS"
    assert result.metrics["absolute_residual"] == 0
    assert "scaled_residual" not in result.metrics
    assert result.metrics["unit_vector_residual"] == 0
    assert "undefined" in result.reason.lower()


@pytest.mark.parametrize("offset,expected", [(0, "PASS"), (-1, "FAIL"), (1, "PASS")])
def test_exact_normalization_tolerance_boundary(offset, expected):
    q = api()
    # ||(1,2^-27)||^2 - 1 = 2^-54 exactly; compare the actual represented tolerance.
    threshold = 2.0**-54
    if offset:
        threshold = math.nextafter(threshold, 0.0 if offset < 0 else math.inf)
    result = q.check_normalization(
        (1, 2.0**-27), tolerance=q.Tolerance(atol=threshold, rtol=0)
    )
    assert result.status.value == expected
    assert result.metrics["normalization_residual"] == 2.0**-54


def test_python_sum_rounding_does_not_prove_exact_input_normalization():
    q = api()
    # Python's rounded sum is1, but exact squared norm of these binary64 values differs.
    assert 0.6**2 + 0.8**2 == 1.0
    result = q.check_normalization((0.6, 0.8), tolerance=q.Tolerance(atol=0, rtol=0))
    assert result.status.value == "FAIL"
    assert result.metrics["normalization_residual"] > 0


def test_nonzero_underflowing_residual_cannot_be_reported_as_zero():
    result = api().check_normalization((1, 1e-200))
    assert result.status.value == "UNKNOWN"
    assert not any(v == math.inf for v in result.metrics.values())


@pytest.mark.parametrize("kind", ["norm", "unitarity"])
def test_unrepresentable_residual_abstains_without_infinity(kind):
    q = api()
    result = (
        q.check_normalization((1e308, 0))
        if kind == "norm"
        else q.check_unitarity(((1e308, 0), (0, 1)))
    )
    assert result.status.value == "UNKNOWN"
    assert all(math.isfinite(v) for v in result.metrics.values())


def test_nearly_identical_ray_discrepancy_survives_cancellation():
    q = api()
    # Exact infidelity is ~1e-24. Computing1-fidelity in binary64 loses this error.
    result = q.check_rabi_trajectory(
        0, (0, 1), ((1, 0), (1, 1e-12)), tolerance=q.Tolerance(atol=1e-13, rtol=0)
    )
    assert result.status.value == "FAIL"
    assert result.metrics["max_reference_discrepancy"] == pytest.approx(1e-12)


def test_finite_inputs_with_unbounded_reference_phase_abstain():
    result = api().check_rabi_trajectory(1e308, (0, 1e308), ((1, 0), (1, 0)))
    assert result.status.value == "UNKNOWN"


def test_zero_frequency_with_large_time_is_valid_stationary_reference():
    result = api().check_rabi_trajectory(0, (0, 1e308), ((1, 0), (1j, 0)))
    assert result.status.value == "PASS"


@pytest.mark.parametrize("check", ["energy", "reference"])
def test_loose_property_tolerance_cannot_relax_state_normalization(check):
    q = api()
    options = dict(tolerance=q.Tolerance(atol=10, rtol=0))
    states = ((2, 0), (2, 0))
    if check == "energy":
        result = q.check_energy_conservation(
            ((1, 0), (0, -1)),
            states,
            time_independent=True,
            closed_system=True,
            **options,
        )
    else:
        result = q.check_rabi_trajectory(0, (0, 1), states, **options)
    assert result.status.value == "UNKNOWN"


def test_zero_state_is_not_a_quantum_state_even_with_loose_precondition_tolerance():
    q = api()
    result = q.check_energy_conservation(
        ((1, 0), (0, -1)),
        ((0, 0), (0, 0)),
        time_independent=True,
        closed_system=True,
        normalization_tolerance=q.Tolerance(atol=10, rtol=0),
    )
    assert result.status.value == "UNKNOWN"


def test_zero_norm_never_passes_normalization_even_with_loose_tolerance():
    q = api()
    assert (
        q.check_normalization(
            (0, 0), tolerance=q.Tolerance(atol=10, rtol=0)
        ).status.value
        == "FAIL"
    )
