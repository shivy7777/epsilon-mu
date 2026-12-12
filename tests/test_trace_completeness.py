from dataclasses import replace
import pytest
from epsilonmu import pipeline
from epsilonmu.pipeline import verify_file

SRC='"harmonic oscillator"\nq,r=1.,0.\nh=.125\nfor i in range(2):\n    r+=q*h\n    q+=r*h\n'

@pytest.mark.parametrize('mutation', [
    lambda t: dict(t, rows=[]),
    lambda t: dict(t, rows=[dict(t['rows'][0], entered=2, outward=1)]),
])
def test_bad_trace_unknown(tmp_path,monkeypatch,mutation):
    path=tmp_path/'sim.py';path.write_text(SRC)
    original=pipeline.observe_file
    def altered(*args,**kwargs):
        observed=original(*args,**kwargs)
        return replace(observed,run=replace(observed.run,trace=mutation(observed.run.trace)))
    monkeypatch.setattr(pipeline,'observe_file',altered)
    report=verify_file(path)
    check=next(c for c in report.checks if c.name=='restoring acceleration sign')
    assert check.status.value=='UNKNOWN'
    assert report.outcome.value=='INCONCLUSIVE'

@pytest.mark.parametrize('mutation', [
    lambda t: dict(t, schema=2),
    lambda t: dict(t, complete=False),
    lambda t: dict(t, source_digest='wrong'),
    lambda t: dict(t, run_id='wrong'),
    lambda t: dict(t, rows=t['rows']*2),
    lambda t: dict(t, rows=[dict(t['rows'][0], invocation=0)]),
    lambda t: dict(t, rows=[dict(t['rows'][0], scope='wrong component')]),
    lambda t: dict(t, rows=[dict(t['rows'][0], scope=[])]),
    lambda t: dict(t, coverage={}),
    lambda t: dict(t, coverage={k:dict(v, outcomes=0) for k,v in t['coverage'].items()}),
    lambda t: dict(t, rows=[dict(t['rows'][0], unknown=1)]),
])
def test_invalid_trace_never_confirms(tmp_path,monkeypatch,mutation):
    from dataclasses import asdict
    from epsilonmu.reporting import scientific_report
    path=tmp_path/'sim.py';path.write_text(SRC)
    original=pipeline.observe_file
    def altered(*args,**kwargs):
        observed=original(*args,**kwargs)
        return replace(observed,run=replace(observed.run,trace=mutation(observed.run.trace)))
    monkeypatch.setattr(pipeline,'observe_file',altered)
    report=verify_file(path)
    check=next(c for c in report.checks if c.name=='restoring acceleration sign')
    assert check.status.value=='UNKNOWN'
    assert report.outcome.value=='INCONCLUSIVE'
    finding=dict(id='B1',check=check.name,status=check.status.value,reason=check.reason,
                 metrics=check.metrics,identity=asdict(check.identity))
    state=dict(run_id=report.run_id,overall=report.outcome.value,findings=[finding],calls=[],hypotheses=[])
    claim=dict(predicate='incorrect_restoring_direction',scope=check.identity.scope,
               evidence_ids=['B1'],supporting_ids=['B1'],contradicting_ids=[])
    assessment=scientific_report(state,dict(defects=[claim]))['assertion_assessments'][0]
    assert assessment['classification']!='confirmed_deterministic_failure'


def coherent_subset(trace, rows):
    """Simulate an observer losing events and all corresponding counters."""
    coverage = {}
    for scope in trace['coverage']:
        selected = [r for r in rows if r['scope'] == scope]
        entries = sum(r['entered'] for r in selected)
        coverage[scope] = dict(headers=entries + len(selected), entries=entries, outcomes=entries)
    return dict(trace, rows=rows, coverage=coverage)


@pytest.mark.parametrize('sign', ['-=', '+='])
@pytest.mark.parametrize('loss', ['all', 'steps', 'invocation', 'component'])
def test_coherent_omissions_do_not_establish_trajectory(tmp_path, monkeypatch, sign, loss):
    from dataclasses import asdict
    from textwrap import indent
    from epsilonmu.physics_rules import verify_relationships
    from epsilonmu.reporting import scientific_report
    from epsilonmu.trace_validation import validated_trace

    body = SRC.split('\n', 1)[1].replace('r+=', 'r' + sign)
    if loss == 'invocation':
        # Exactly two executed steps in two invocation rows. Delete one row and
        # adjust every counter: the remaining one-step failure is not complete.
        body = body.replace('range(2)', 'range(1)')
        source = '"harmonic oscillator"\ndef advance():\n' + indent(body, '    ') + 'advance()\nadvance()\n'
    elif loss == 'component':
        import re
        source = SRC.replace('r+=', 'r' + sign) + re.sub(r'\br\b', 'v', body.replace('q', 'z'))
    else:
        source = SRC.replace('r+=', 'r' + sign)
    path = tmp_path / 'omitted.py'
    path.write_text(source)
    original = pipeline.observe_file

    def altered(*args, **kwargs):
        observed = original(*args, **kwargs)
        trace = observed.run.trace
        if loss == 'all':
            rows = []
        elif loss == 'steps':
            row = trace['rows'][0]
            rows = [dict(row, entered=1, inward=int(sign == '-='), outward=int(sign == '+='))]
        else:
            if loss == 'invocation':
                assert len(trace['rows']) == 2
                assert [r['entered'] for r in trace['rows']] == [1, 1]
            rows = trace['rows'][:1]
        forged = coherent_subset(trace, rows)
        # The old coherence validator accepts these: the host must not treat
        # that acceptance as a completeness guarantee.
        assert validated_trace(kwargs['trace_plan'], forged) is not None
        return replace(observed, run=replace(observed.run, trace=forged))

    monkeypatch.setattr(pipeline, 'observe_file', altered)
    report = verify_file(path)
    checks = [c for c in report.checks if c.name == 'restoring acceleration sign']
    assert checks
    assert all(c.status.value == c.identity.block_execution == 'UNKNOWN' for c in checks)
    assert all(not c.identity.measurement_available for c in checks)
    assert all(c.identity.execution_coverage == 'UNKNOWN' for c in checks)
    assert report.outcome.value == 'INCONCLUSIVE'
    # A source-code concern remains available as a static assessment, but cannot
    # be promoted to an execution-backed defect by the reporting layer.
    static = [c for c in verify_relationships(report.analysis) if c.name == checks[0].name]
    assert all(c.status.value == ('PASS' if sign == '-=' else 'FAIL') for c in static)
    findings = [dict(id=f'B{i}', check=c.name, status=c.status.value, reason=c.reason,
                     metrics=c.metrics, identity=asdict(c.identity)) for i, c in enumerate(checks)]
    claims = [dict(predicate='incorrect_restoring_direction', scope=f['identity']['scope'],
                   evidence_ids=[f['id']], supporting_ids=[f['id']], contradicting_ids=[])
              for f in findings]
    state = dict(run_id=report.run_id, overall=report.outcome.value, findings=findings, calls=[], hypotheses=[])
    result = scientific_report(state, dict(defects=claims))
    assert result['confirmed_failures'] == []
    assert all(a['classification'] == 'unsupported_suspected_defect' and
               a['supporting_ids'] == a['contradicting_ids'] == [] for a in result['assertion_assessments'])


@pytest.mark.parametrize('change', [
    lambda s: s.replace('range(2)', 'range(n)').replace('h=.125', 'h=.125\nn=2'),
    lambda s: s.replace('for i in range(2):', 'while q < 2:'),
    lambda s: 'import math\n' + s,
    lambda s: s + '\nprint((lambda: 1)())\n',
])
def test_observed_events_without_independent_coverage_are_unknown(tmp_path, change):
    path = tmp_path / 'dynamic.py'
    path.write_text(change(SRC))
    report = verify_file(path)
    assert report.run.exit_code == 0
    assert report.run.trace and report.run.trace['rows']
    check = next(c for c in report.checks if c.name == 'restoring acceleration sign')
    assert check.status.value == check.identity.block_execution == 'UNKNOWN'
    assert 'observed steps' in check.reason
    assert report.outcome.value == 'INCONCLUSIVE'


@pytest.mark.parametrize('field', ['expected', 'execution_coverage'])
def test_child_cannot_supply_host_coverage(tmp_path, monkeypatch, field):
    original = pipeline.observe_file
    def altered(*args, **kwargs):
        observed = original(*args, **kwargs)
        # No host proof is transmitted in the child plan or accepted from it.
        assert field not in kwargs['trace_plan']
        trace = dict(observed.run.trace, **{field: 'source_schedule'})
        return replace(observed, run=replace(observed.run, trace=trace))
    monkeypatch.setattr(pipeline, 'observe_file', altered)
    path = tmp_path / 'claim.py'
    path.write_text(SRC)
    report = verify_file(path)
    check = next(c for c in report.checks if c.name == 'restoring acceleration sign')
    assert check.status.value == check.identity.block_execution == 'UNKNOWN'


@pytest.mark.parametrize('source', [
    'for i in range(10001):\n    pass',
    'def f():\n    f()\nf()',
    'range = print\nfor i in range(2):\n    pass',
    '@print\ndef f():\n    pass',
    'def f(x=print(1)):\n    pass',
    'def f():\n    pass\ndef f():\n    pass',
    'flag=True\nif flag:\n    pass',
    'for i in range(2):\n    break',
    'for i in range(2):\n    continue',
    'try:\n    pass\nfinally:\n    pass',
])
def test_host_schedule_fails_closed(source):
    import ast
    from epsilonmu.trace_coverage import expected_coverage
    assert expected_coverage(ast.parse(source), []) is None
