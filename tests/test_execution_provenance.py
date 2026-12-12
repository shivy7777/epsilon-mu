from textwrap import indent

import pytest

from epsilonmu.pipeline import verify_file

GOOD = 'q,r=1.,0.\nh=.125\nfor i in range(2):\n    r-=q*h\n    q+=r*h\n'
BAD = 'def other():\n' + indent(GOOD.replace('r-=', 'r+='), '    ')


@pytest.mark.parametrize('tail,expected', [
    ('', 'VERIFIED'), ('if False: other()', 'VERIFIED'),
    ('if True: other()', 'FAILED'), ('other()', 'FAILED')])
def test_invoked_trajectory(tmp_path, tail, expected):
    path = tmp_path / 'traj.py'
    path.write_text('"""harmonic oscillator"""\n'+BAD+GOOD+tail+'\n')
    report = verify_file(path)
    assert report.outcome.value == expected
    bad = next(c for c in report.checks if c.identity.scope.startswith('block:5/'))
    classification = assess(report, bad)
    assert (classification == 'confirmed_deterministic_failure') == (expected == 'FAILED')
    assert bad.identity.block_execution == ('EXECUTED' if expected == 'FAILED' else 'NOT_EXECUTED')
    assert bad.identity.execution_coverage == 'source_schedule'

def assess(report, check, override=None):
    from dataclasses import asdict
    from epsilonmu.reporting import scientific_report
    identity = dict(asdict(check.identity), **(override or {}))
    finding = dict(id='B1', check=check.name, identity=identity, status=check.status.value,
                   reason=check.reason, metrics=check.metrics)
    claim = dict(predicate='incorrect_restoring_direction', scope=check.identity.scope,
                 evidence_ids=['B1'], supporting_ids=['B1'], contradicting_ids=[])
    state = dict(run_id=report.run_id, overall=report.outcome.value, findings=[finding],
                 calls=[], hypotheses=[])
    output = scientific_report(state, dict(defects=[claim]))
    assert output['verdict'] == report.outcome.value
    return output['assertion_assessments'][0]['classification']


def test_repeated_nested_calls_and_report(tmp_path):
    path = tmp_path / 'calls.py'
    path.write_text('"harmonic oscillator"\n'+BAD+'def wrapper():\n    other()\nwrapper()\nwrapper()\n')
    report = verify_file(path)
    bad = [c for c in report.checks if c.name == 'restoring acceleration sign' and c.status.value=='FAIL']
    assert len(bad) == len({c.identity.invocation for c in bad}) == 2
    for c in bad:
        assert c.identity.execution_coverage == 'source_schedule'
        assert assess(report,c) == 'confirmed_deterministic_failure'
        for change in ({'block_execution':'UNKNOWN'}, {'block_execution':'NOT_EXECUTED'},
                       {'invocation':None}, {'run_id':'another run'},
                       {'execution_coverage':'UNKNOWN'}):
            assert assess(report,c,change) == 'unsupported_suspected_defect'


def test_missing_trace_cannot_certify(tmp_path, monkeypatch):
    from dataclasses import replace
    from epsilonmu import pipeline
    observe = pipeline.observe_file
    def missing(*args, **kwargs):
        data = observe(*args, **kwargs)
        return replace(data, run=replace(data.run, trace=None))
    monkeypatch.setattr(pipeline,'observe_file',missing)
    path = tmp_path/'missing.py'
    path.write_text('"harmonic oscillator"\n'+BAD+'other()')
    report = verify_file(path)
    c = next(c for c in report.checks if c.name=='restoring acceleration sign')
    assert c.identity.block_execution == c.status.value == 'UNKNOWN'
    assert report.outcome.value == 'INCONCLUSIVE'
    assert assess(report,c) == 'unsupported_suspected_defect'


def test_empty_loop_and_ambiguous_absence(tmp_path):
    path = tmp_path/'skipped.py'
    for prefix,state in [('', 'NOT_EXECUTED'),('import math\n','UNKNOWN')]:
        path.write_text('"harmonic oscillator"\n'+prefix+GOOD.replace('range(2)','range(0)'))
        report = verify_file(path)
        c = next(c for c in report.checks if c.name=='restoring acceleration sign')
        assert c.identity.block_execution == state
        assert report.outcome.value == 'INCONCLUSIVE'


@pytest.mark.parametrize('sign,status,outcome', [('-=', 'PASS', 'VERIFIED'), ('+=', 'FAIL', 'FAILED')])
def test_valid_repeated_invocations_keep_scoped_conclusions(tmp_path, sign, status, outcome):
    path = tmp_path / 'repeated.py'
    path.write_text('"harmonic oscillator"\ndef advance():\n' +
                    indent(GOOD.replace('r-=', 'r' + sign), '    ') +
                    'advance()\nadvance()\n')
    report = verify_file(path)
    checks = [c for c in report.checks if c.name == 'restoring acceleration sign']
    assert len(checks) == 2
    assert {c.identity.invocation for c in checks} == {2, 3}
    assert all(c.status.value == status and c.identity.block_execution == 'EXECUTED' and
               c.identity.execution_coverage == 'source_schedule' for c in checks)
    assert report.outcome.value == outcome


@pytest.mark.parametrize('sign', ['-=', '+='])
@pytest.mark.parametrize('exit_kind', ['break', 'return', 'exit_zero', 'exception'])
def test_early_termination_cannot_certify_trajectory(tmp_path, sign, exit_kind):
    body = GOOD.replace('r-=', 'r' + sign).replace('    q+=r*h\n',
             '    q+=r*h\n    if i == 1:\n        ' +
             {'break': 'break', 'return': 'return', 'exit_zero': 'raise SystemExit(0)',
              'exception': 'raise RuntimeError("stopped")'}[exit_kind] + '\n')
    # One complete step precedes the interrupted step; neither may be mistaken
    # for coverage of the whole invocation.
    source = '"harmonic oscillator"\n'
    if exit_kind == 'return':
        source += 'def advance():\n' + indent(body, '    ') + 'advance()\n'
    else:
        source += body
    path = tmp_path / 'early.py'
    path.write_text(source)
    report = verify_file(path)
    assert report.run.trace is None
    signs = [c for c in report.checks if c.name == 'restoring acceleration sign']
    assert all(c.status.value == c.identity.block_execution == 'UNKNOWN' for c in signs)
    if exit_kind == 'exception':
        assert report.run.exit_code != 0
        assert report.outcome.value == 'FAILED'
        assert all(c.category == 'runtime' for c in report.checks)
    else:
        assert report.run.exit_code == 0
        assert signs
        assert report.outcome.value == 'INCONCLUSIVE'


@pytest.mark.parametrize('interruption', ['disable_trace', 'event_limit'])
def test_incomplete_instrumentation_cannot_certify(tmp_path, interruption):
    if interruption == 'disable_trace':
        source = 'import sys\n' + GOOD.replace('    q+=r*h\n',
                    '    q+=r*h\n    sys.settrace(None)\n')
    else:
        source = GOOD.replace('range(2)', 'range(40000)')
    path = tmp_path / 'interrupted.py'
    path.write_text('"harmonic oscillator"\n' + source)
    report = verify_file(path)
    assert report.run.exit_code == 0
    assert report.run.trace is None
    check = next(c for c in report.checks if c.name == 'restoring acceleration sign')
    assert check.status.value == check.identity.block_execution == 'UNKNOWN'
    assert report.outcome.value == 'INCONCLUSIVE'


@pytest.mark.parametrize('sample', ['10**400', '[0, 10**400]', '(0, 10**400)'])
@pytest.mark.parametrize('sign,status,outcome', [('-=', 'PASS', 'VERIFIED'), ('+=', 'FAIL', 'FAILED')])
def test_unrepresentable_samples_do_not_create_runtime_failures(tmp_path, sample, sign, status, outcome):
    from epsilonmu.execution import run_script

    path = tmp_path / 'large_sample.py'
    path.write_text('"harmonic oscillator"\n' + GOOD.replace('r-=', 'r' + sign) +
                    f'unrelated={sample}\npass\n')
    assert run_script(path).exit_code == 0
    report = verify_file(path)
    assert report.run.exit_code == 0
    assert report.outcome.value == outcome
    check = next(c for c in report.checks if c.name == 'restoring acceleration sign')
    assert check.status.value == status
    assert check.identity.execution_coverage == 'source_schedule'
    assert all(item.name != 'unrelated' for item in report.observations)


def test_unrepresentable_sample_does_not_mask_script_exception(tmp_path):
    path = tmp_path / 'large_then_error.py'
    path.write_text('"harmonic oscillator"\n' + GOOD +
                    'unrelated=10**400\nraise RuntimeError("script failure")\n')
    report = verify_file(path)
    assert report.run.exit_code != 0
    assert 'RuntimeError: script failure' in report.run.stderr
    assert 'OverflowError' not in report.run.stderr
    assert report.outcome.value == 'FAILED'
    assert all(c.category == 'runtime' for c in report.checks)
