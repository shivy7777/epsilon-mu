"""Independent public controls for bounded verification arithmetic."""
from dataclasses import asdict
from fractions import Fraction
import json
from math import inf, isfinite, nan, nextafter

import pytest

from epsilonmu.verification import (
    Status,
    check_conservation,
    check_convergence,
    check_energy_conservation,
)


STEPS = [0.4, 0.2, 0.1]
LARGE = 10**400


def test_original_convergence_overflow_never_establishes_pass():
    values = [-9.5e307, 9.5e307, -7.5e307]
    exact = [Fraction.from_float(value) for value in values]
    expected = abs(exact[2] - exact[1]) / abs(exact[1] - exact[0])
    assert expected > Fraction.from_float(0.8)
    check = check_convergence(STEPS, values)
    assert check.status in (Status.FAIL, Status.UNKNOWN)
    if check.status == Status.FAIL:
        assert check.metrics['ratio'] == pytest.approx(0.8947368421052632)


@pytest.mark.parametrize('values,status,ratio', [
    ([-1e308, 1e308, 0.0], Status.PASS, 0.5),
    ([-1e308, 1e308, -1e308], Status.FAIL, 1.0),
    ([0, LARGE, 3 * LARGE // 2], Status.PASS, 0.5),
    ([-LARGE, LARGE, -4 * LARGE // 5], Status.FAIL, 0.9),
], ids=['overflowing-coarse', 'both-differences-overflow', 'large-int-pass', 'large-int-fail'])
def test_large_convergence_values_keep_supported_ratios(values, status, ratio):
    check = check_convergence(STEPS, values)
    assert check.status == status
    assert isfinite(check.metrics['ratio'])
    assert check.metrics['ratio'] == pytest.approx(ratio)


@pytest.mark.parametrize('last,status', [
    (nextafter(1.8, 0.0), Status.PASS),
    (1.8, Status.FAIL),
    (nextafter(1.8, inf), Status.FAIL),
], ids=['below-threshold', 'above-threshold-binary-input', 'next-float-above'])
def test_convergence_near_threshold_retains_binary_input_order(last, status):
    # The expected order is derived from the actual binary input, not from the
    # implementation's floating subtraction or serialized ratio.
    exact_ratio = Fraction.from_float(last) - 1
    assert (exact_ratio < Fraction.from_float(0.8)) == (status == Status.PASS)
    assert check_convergence(STEPS, [0.0, 1.0, last]).status == status


def test_convergence_exact_decimal_boundary_cannot_become_a_rounded_pass():
    # Exact 4/5 is below binary64 0.8, but serializes to that boundary. FAIL or
    # conservative UNKNOWN is safe; rounding ambiguity must never produce PASS.
    check = check_convergence(STEPS, [0, 5, 9])
    assert check.status in (Status.FAIL, Status.UNKNOWN)


def test_unresolvable_small_coarse_difference_remains_unknown():
    assert check_convergence(STEPS, [0.0, 5e-324, 1e-323]).status == Status.UNKNOWN


def test_nonzero_convergence_ratio_underflow_does_not_fabricate_zero():
    check = check_convergence(STEPS, [1e308, 0.0, 5e-324])
    assert check.status == Status.UNKNOWN
    assert 'ratio' not in check.metrics
    assert check.reason


@pytest.mark.parametrize('steps,values', [
    (STEPS, [0.0, 1.0, inf]),
    ([0.4, nan, 0.1], [0.0, 1.0, 1.5]),
], ids=['nonfinite-observation', 'nonfinite-timestep'])
def test_nonfinite_convergence_input_is_unknown(steps, values):
    assert check_convergence(steps, values).status == Status.UNKNOWN


def test_convergence_out_of_budget_integer_is_unknown_without_conversion():
    check = check_convergence(STEPS, [0, 1 << 20000, 1 << 19999])
    assert check.status == Status.UNKNOWN
    assert check.reason


@pytest.mark.parametrize('sign', [1, -1])
def test_constant_large_integer_energy_is_finite_and_conserved(sign):
    check = check_energy_conservation([sign * LARGE, sign * LARGE], [0, 0])
    assert check.status == Status.PASS
    assert check.metrics['relative_drift'] == 0.0


@pytest.mark.parametrize('sign', [1, -1])
def test_changing_large_integer_energy_preserves_relative_drift(sign):
    check = check_energy_conservation([sign * LARGE, sign * (LARGE + LARGE // 50)], [0, 0])
    assert check.status == Status.FAIL
    assert check.metrics['relative_drift'] == pytest.approx(0.02)


@pytest.mark.parametrize('final,status', [(1124, Status.PASS), (1125, Status.PASS), (1126, Status.FAIL)])
def test_conservation_boundary_uses_inclusive_exact_tolerance(final, status):
    assert check_conservation([1000, final], 'energy', 0.125).status == status


def test_mixed_finite_integer_and_float_samples_do_not_force_integer_to_float():
    check = check_conservation([LARGE, 1e308], 'energy')
    assert check.status == Status.FAIL
    assert check.metrics['relative_drift'] == pytest.approx(1.0)


def test_energy_addition_retains_python_floating_point_rounding():
    # Python rounds the two sums to 1e16 and 1e16+4. Rationally adding the
    # original operands first would instead invent a smaller, passing drift.
    check = check_energy_conservation([1e16, 1e16 + 2], [1.0, 1.0], 3e-16)
    assert check.status == Status.FAIL
    assert check.metrics['relative_drift'] == pytest.approx(4e-16, rel=1e-15, abs=0)


def test_nonfinite_float_energy_intermediate_is_unknown():
    check = check_energy_conservation([1e308, 1e308], [1e308, 1e308])
    assert check.status == Status.UNKNOWN
    assert 'relative_drift' not in check.metrics


def test_unrepresentable_mixed_energy_addition_is_unknown_not_infinity():
    check = check_energy_conservation([LARGE, LARGE], [0.0, 0.0])
    assert check.status == Status.UNKNOWN
    assert 'relative_drift' not in check.metrics


@pytest.mark.parametrize('values', [[0, 0], [0, 1]], ids=['zero-constant', 'zero-to-nonzero'])
def test_zero_reference_energy_remains_unresolved(values):
    assert check_energy_conservation(values, [0, 0]).status == Status.UNKNOWN


@pytest.mark.parametrize('value', [inf, nan], ids=['infinity', 'nan'])
def test_nonfinite_conservation_observations_remain_unknown(value):
    assert check_conservation([1.0, value], 'energy').status == Status.UNKNOWN


def test_nonzero_large_integer_drift_underflow_cannot_be_zero_measurement():
    check = check_conservation([LARGE, LARGE + 1], 'energy', 0.0)
    assert check.status == Status.UNKNOWN
    assert 'relative_drift' not in check.metrics


def test_conservation_out_of_budget_integer_is_unknown_without_conversion():
    check = check_energy_conservation([1 << 20000, 1 << 20000], [0, 0])
    assert check.status == Status.UNKNOWN
    assert check.reason


@pytest.mark.parametrize('tolerance', [nan, inf], ids=['nan', 'infinite'])
def test_nonfinite_conservation_tolerance_cannot_establish_a_verdict(tolerance):
    assert check_conservation([1.0, 1.1], 'energy', tolerance).status == Status.UNKNOWN


def test_conservation_rounding_to_tolerance_cannot_establish_pass():
    tolerance = Fraction.from_float(0.01)
    reference = tolerance.denominator * 10**30
    delta = tolerance.numerator * 10**30 + 1
    exact_drift = Fraction(delta, reference)
    assert exact_drift > tolerance
    assert float(exact_drift) == 0.01
    check = check_conservation([reference, reference + delta], 'energy', 0.01)
    assert check.status == Status.UNKNOWN
    assert 'relative_drift' not in check.metrics


def test_convergence_ratio_display_overflow_remains_unknown():
    check = check_convergence(STEPS, [0, 1, 1 << 2000])
    assert check.status == Status.UNKNOWN
    assert 'ratio' not in check.metrics


@pytest.mark.parametrize('kind', ['conservation', 'convergence'])
def test_sample_budget_exhaustion_cannot_establish_a_verdict(kind):
    if kind == 'conservation':
        check = check_conservation([1] * 4097, 'energy')
    else:
        check = check_convergence(list(range(4097, 0, -1)), list(range(4097)))
    assert check.status == Status.UNKNOWN
    assert not check.metrics


def test_original_convergence_overflow_is_corrected_through_pipeline(tmp_path):
    from epsilonmu.pipeline import verify_file

    data = dict(timesteps=STEPS, observables=[-9.5e307, 9.5e307, -7.5e307])
    path = tmp_path / 'convergence.py'
    path.write_text('print(' + repr('EPSILONMU_JSON:' + json.dumps(data)) + ')\n')
    report = verify_file(path)
    check = next(c for c in report.checks if c.name == 'convergence')
    assert report.run.exit_code == 0
    assert check.status == Status.FAIL
    assert check.metrics['ratio'] == pytest.approx(0.8947368421052632)
    assert report.outcome.value == 'FAILED'


def test_large_integer_energy_pipeline_and_report_preserve_passing_evidence(tmp_path):
    from epsilonmu.pipeline import verify_file
    from epsilonmu.reporting import scientific_report

    path = tmp_path / 'energy.py'
    path.write_text('import json\nhuge = 10**400\nprint("EPSILONMU_JSON:" + '
                    'json.dumps({"kinetic": [huge, huge], "potential": [0, 0]}))\n')
    report = verify_file(path)
    energy = next(c for c in report.checks if c.name == 'energy')
    assert report.run.exit_code == 0
    assert energy.status == Status.PASS
    assert energy.metrics['relative_drift'] == 0.0
    findings = [dict(id=f'B{i + 1}', check=c.name, status=c.status.value,
                     reason=c.reason, metrics=c.metrics, identity=asdict(c.identity))
                for i, c in enumerate(report.checks)]
    energy_id = next(f['id'] for f in findings if f['check'] == 'energy')
    state = dict(run_id=report.run_id, overall=report.outcome.value,
                 findings=findings, hypotheses=[], calls=[])
    claim = dict(predicate='energy_exceeds_tolerance', scope=energy.identity.scope,
                 evidence_ids=[energy_id], supporting_ids=[energy_id], contradicting_ids=[])
    rendered = scientific_report(state, dict(defects=[claim]))
    assessment = rendered['assertion_assessments'][0]
    assert rendered['energy_drift'][0]['dimensionless_ratio'] == 0.0
    assert rendered['energy_drift'][0]['verification_status'] == 'PASS'
    assert rendered['confirmed_failures'] == []
    assert assessment['classification'] == 'unsupported_suspected_defect'
    assert assessment['supporting_ids'] == []
    assert assessment['contradicting_ids'] == [energy_id]
