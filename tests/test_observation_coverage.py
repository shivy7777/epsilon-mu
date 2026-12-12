"""Public synthetic controls for bounded numerical observation coverage."""
from dataclasses import asdict, replace
from math import isfinite

import pytest

from epsilonmu import observation, pipeline
from epsilonmu.observation import Provenance, observe_file
from epsilonmu.pipeline import verify_file
from epsilonmu.reporting import scientific_report


RETAINED = 'positions = [0.0, 1.0]\nsample = 0.0\nsample = 1.0\n'


def finite_check(report):
    return next(c for c in report.checks if c.name == 'finite states')


@pytest.mark.parametrize('tail', [
    'huge = 10**400\n',
    'huge = [0, 10**400]\n',
    'huge = (0, 10**400)\n',
    'large = [0.0] * 4097\n',
    'unsupported = 1 + 2j\n',
    '\n'.join(f'value{i} = {i}.0' for i in range(129)) + '\n',
    'for i in range(600):\n    value = i * 1.0\n',
    'import sys\nsys.settrace(None)\n',
], ids=['scalar-conversion', 'list-conversion', 'tuple-conversion', 'sequence-limit',
        'unsupported-type', 'record-limit', 'sample-limit', 'tracer-disabled'])
def test_skipped_numeric_samples_cannot_pass_finiteness(tmp_path, tail):
    path = tmp_path / 'partial.py'
    path.write_text(RETAINED + tail)
    report = verify_file(path)
    assert report.run.exit_code == 0
    check = finite_check(report)
    assert check.status.value == 'UNKNOWN'
    assert not check.identity.measurement_available
    assert report.outcome.value == 'INCONCLUSIVE'
    assert all(isfinite(v) for item in report.observations
               if item.provenance == Provenance.INSTRUMENTED for v in item.values)


@pytest.mark.parametrize('tail', [
    'bad = float("inf")\n',
    'bad = [0.0, float("nan")]\n',
    'bad = [10**400, float("inf")]\n',
    'for i in range(600):\n    value = i * 1.0\nvalue = float("inf")\n',
    'bad = [float("inf")]\nbad = []\n',
])
def test_actual_nonfinite_observations_remain_failures(tmp_path, tail):
    path = tmp_path / 'nonfinite.py'
    path.write_text(RETAINED + tail)
    report = verify_file(path)
    assert report.run.exit_code == 0
    assert finite_check(report).status.value == 'FAIL'
    assert report.outcome.value == 'FAILED'


def test_numpy_adapter_overflow_does_not_crash_instrumentation(tmp_path):
    # Exercise the existing adapter without installing NumPy or invoking a model.
    path = tmp_path / 'adapter.py'
    path.write_text(RETAINED + 'class NumericArray:\n    __module__ = "numpy"\n'
                    '    def tolist(self):\n        raise OverflowError("cannot convert")\n'
                    'values = NumericArray()\n')
    report = verify_file(path)
    assert report.run.exit_code == 0
    assert 'OverflowError' not in report.run.stderr
    assert finite_check(report).status.value == 'UNKNOWN'
    assert report.outcome.value == 'INCONCLUSIVE'


def test_missing_numeric_coverage_never_passes(tmp_path, monkeypatch):
    original = observation.run_script
    def without_coverage(*args, **kwargs):
        run = original(*args, **kwargs)
        return replace(run, stdout='\n'.join(line for line in run.stdout.splitlines()
                       if not line.startswith('EPSILONMU_OBSERVATION_COVERAGE:')))
    monkeypatch.setattr(observation, 'run_script', without_coverage)
    path = tmp_path / 'legacy.py'
    path.write_text(RETAINED)
    report = verify_file(path)
    assert finite_check(report).status.value == 'UNKNOWN'


def test_partial_finiteness_cannot_be_promoted_by_reporter(tmp_path):
    path = tmp_path / 'partial.py'
    path.write_text(RETAINED + 'huge = 10**400\n')
    report = verify_file(path)
    check = finite_check(report)
    assert check.status.value == 'UNKNOWN'
    finding = dict(id='B1', check=check.name, status=check.status.value, reason=check.reason,
                   metrics=check.metrics, identity=asdict(check.identity))
    state = dict(overall=report.outcome.value, run_id=report.run_id, findings=[finding],
                 hypotheses=[], calls=[])
    claim = dict(predicate='nonfinite_samples', scope=check.identity.scope,
                 evidence_ids=['B1'], supporting_ids=['B1'], contradicting_ids=[])
    rendered = scientific_report(state, dict(defects=[claim]))
    assert rendered['verdict'] == 'INCONCLUSIVE'
    assert rendered['confirmed_failures'] == []
    assessment = rendered['assertion_assessments'][0]
    assert assessment['classification'] == 'unsupported_suspected_defect'
    assert assessment['supporting_ids'] == assessment['contradicting_ids'] == []


def test_large_integer_literal_does_not_crash_static_sampling(tmp_path):
    path = tmp_path / 'literal.py'
    path.write_text(RETAINED + 'huge = ' + '1' + '0' * 400 + '\n')
    report = verify_file(path)
    assert report.run.exit_code == 0
    assert finite_check(report).status.value == 'UNKNOWN'


def test_declared_integer_finiteness_does_not_require_float_conversion(tmp_path):
    path = tmp_path / 'declared.py'
    path.write_text('import json\nprint("EPSILONMU_JSON:" + '
                    'json.dumps({"states": [0, 10**400]}))\n')
    report = verify_file(path)
    assert report.run.exit_code == 0
    assert finite_check(report).status.value == 'PASS'


@pytest.mark.parametrize('value', ['10**400', '[0, 10**400]', '(0, 10**400)'])
def test_unrepresentable_finite_values_are_reported_as_gaps_not_infinity(tmp_path, value):
    path = tmp_path / 'finite_integer.py'
    path.write_text(RETAINED + f'huge = {value}\n')
    observed = observe_file(path)
    assert observed.run.exit_code == 0
    assert observed.numeric_coverage['skipped']['conversion_error'] > 0
    assert observed.numeric_coverage['nonfinite'] == 0
    assert all(isfinite(v) for item in observed.observations for v in item.values)
    assert 'EPSILONMU_OBSERVATION_COVERAGE:' not in observed.run.stdout


@pytest.mark.parametrize('source', [
    RETAINED,
    'values = list(range(4096))\n',
    '\n'.join(f'value{i} = {i}.0' for i in range(128)) + '\n',
    'sample = 0.0\nfor i in range(511):\n    sample = float(i + 1)\n',
], ids=['ordinary', 'sequence-boundary', 'record-boundary', 'sample-boundary'])
def test_sufficient_boundary_observations_keep_scoped_pass(tmp_path, source):
    path = tmp_path / 'complete.py'
    path.write_text(source)
    report = verify_file(path)
    check = finite_check(report)
    assert check.status.value == 'PASS'
    assert check.identity.scope == 'observed_numeric_bindings'
    assert check.metrics['coverage_complete'] == 1
    assert report.outcome.value == 'INCONCLUSIVE'  # Finiteness alone proves no governing law.


@pytest.mark.parametrize('interruption', ['event_limit', 'thread'])
def test_unobserved_execution_is_reported_as_a_sampling_gap(tmp_path, interruption):
    tail = ('for i in range(60000):\n    value = i * 1.0\n' if interruption == 'event_limit' else
            'import threading\ndef work():\n    value = float("inf")\n'
            'worker = threading.Thread(target=work)\nworker.start()\nworker.join()\n')
    path = tmp_path / 'gap.py'
    path.write_text(RETAINED + tail)
    observed = observe_file(path)
    assert observed.run.exit_code == 0
    reason = 'event_limit' if interruption == 'event_limit' else 'thread_execution'
    assert observed.numeric_coverage['skipped'][reason] > 0
    assert observed.numeric_coverage['nonfinite'] == 0


@pytest.mark.parametrize('metadata', [
    {},
    dict(schema=2, sampled=1, nonfinite=0, skipped={}),
    dict(schema=1, sampled=True, nonfinite=0, skipped={}),
    dict(schema=1, sampled=1, nonfinite=2, skipped={}),
    dict(schema=1, sampled=1, nonfinite=0, skipped={'lost': -1}),
])
def test_invalid_coverage_metadata_cannot_certify_finiteness(tmp_path, monkeypatch, metadata):
    import json
    original = observation.run_script
    def altered(*args, **kwargs):
        run = original(*args, **kwargs)
        lines = [line for line in run.stdout.splitlines()
                 if not line.startswith('EPSILONMU_OBSERVATION_COVERAGE:')]
        lines.append('EPSILONMU_OBSERVATION_COVERAGE:' + json.dumps(metadata))
        return replace(run, stdout='\n'.join(lines))
    monkeypatch.setattr(observation, 'run_script', altered)
    path = tmp_path / 'invalid.py'
    path.write_text(RETAINED)
    assert finite_check(verify_file(path)).status.value == 'UNKNOWN'


def test_parent_rejected_record_invalidates_sampling_coverage(tmp_path, monkeypatch):
    import json
    original = observation.run_script
    def altered(*args, **kwargs):
        run = original(*args, **kwargs)
        lines = []
        for line in run.stdout.splitlines():
            if line.startswith(observation.PROBE_PREFIX):
                records = json.loads(line[len(observation.PROBE_PREFIX):])
                records[0]['values'] = [0] * 4097
                line = observation.PROBE_PREFIX + json.dumps(records)
            lines.append(line)
        return replace(run, stdout='\n'.join(lines))
    monkeypatch.setattr(observation, 'run_script', altered)
    path = tmp_path / 'rejected.py'
    path.write_text(RETAINED)
    assert finite_check(verify_file(path)).status.value == 'UNKNOWN'


def test_container_inspection_budget_is_an_explicit_coverage_gap(tmp_path):
    path = tmp_path / 'inspection_limit.py'
    path.write_text('values = [0.0] * 4096\nfor i in range(40):\n    values[0] = i\n')
    observed = observe_file(path)
    assert observed.run.exit_code == 0
    assert observed.numeric_coverage['skipped']['inspection_limit'] > 0
