from dataclasses import asdict
from textwrap import indent

import pytest

from epsilonmu.analysis import inspect_source
from epsilonmu.physics_rules import verify_relationships
from epsilonmu.pipeline import verify_file
from epsilonmu.reporting import scientific_report


def oscillator(body, extra=''):
    return ('"""Harmonic oscillator"""\nstep=.05\nq,rate=1.,0.\n'+extra+
            '\nfor i in range(8):\n'+indent(body,'    ')+'\n')


def signs(source):
    return [c for c in verify_relationships(inspect_source(source))
            if c.name=='restoring acceleration sign']


@pytest.mark.parametrize('updates,expected', [
    ('rate += q*step\nrate -= 2*q*step','PASS'),
    ('rate -= q*step\nrate += 2*q*step','FAIL'),
    ('rate += q*step\nrate -= 4*q*step\nrate += 2*q*step','PASS'),
    ('old = rate\nforce = -(q+q)/2\ntmp = old + step*force\nrate = tmp','PASS'),
    ('a = q\nrate -= a*step\na = -2*q\nrate -= a*step','FAIL'),
])
def test_completed_transition(tmp_path,updates,expected):
    path=tmp_path/'simulation.py'
    path.write_text(oscillator(updates+'\nq += rate*step'))
    report=verify_file(path)
    check,= [c for c in report.checks if c.name=='restoring acceleration sign']
    assert check.status.value==expected
    state=dict(run_id=report.run_id,overall=report.outcome.value,hypotheses=[],calls=[],
               findings=[dict(id='B1',check=check.name,identity=asdict(check.identity),
                              metrics=check.metrics,status=check.status.value,reason=check.reason)])
    claim=dict(predicate='incorrect_restoring_direction',scope=check.identity.scope,
               evidence_ids=['B1'],supporting_ids=['B1'],contradicting_ids=[])
    result=scientific_report(state,dict(defects=[claim]))
    assert (result['assertion_assessments'][0]['classification']=='confirmed_deterministic_failure')==(expected=='FAIL')


@pytest.mark.parametrize('body,extra',[
    ('rate -= k*q*step\nq += rate*step',''),
    ('rate -= q*step\nif q>0:\n    rate += 3*q*step\nq += rate*step',''),
    ('rate -= q*step\nif q>0: continue\nq += rate*step',''),
    ('rate -= q*step\nmutate()\nq += rate*step',''),
    ('rate -= q*step\nrate = unknown(rate)\nq += rate*step',''),
    ('rate -= q*step\nstep *= 2\nq += rate*step',''),
])
def test_incomplete_transition_never_supplies_a_sign(body,extra):
    results=signs(oscillator(body,extra))
    assert results and all(c.status.value=='UNKNOWN' and c.reason for c in results)


def test_simultaneous_assignment_reads_old_values():
    # q changes before the second statement, but both RHSs of the tuple read old q.
    results=signs(oscillator('q, rate = q + rate*step, rate - q*step'))
    assert [c.status.value for c in results]==['PASS']


def test_aliases_in_position_update():
    results=signs(oscillator('rate -= q*step\nspeed=rate\ndelta=speed*step\nq+=delta'))
    assert [c.status.value for c in results]==['PASS']


@pytest.mark.parametrize('prefix,header',[
    ('k=2','for k in range(5)'),
    ('k=-1\nfrom math import pi as k','for i in range(5)'),
    ('k=-1','for i in range((k:=1))'),
])
def test_rebound_coefficient_cannot_prove_a_sign(prefix,header):
    source=oscillator('rate -= k*q*step\nq += rate*step',prefix).replace('for i in range(8)',header)
    assert all(c.status.value=='UNKNOWN' for c in signs(source))


def test_nested_else_loop_is_not_a_complete_step():
    source=oscillator('if i<0:\n    pass\nelse:\n    for j in range(1):\n'
                      '        rate-=q*step\n        q+=rate*step\nrate+=3*q*step')
    assert signs(source) and all(c.status.value=='UNKNOWN' for c in signs(source))


def test_old_partial_evidence_cannot_confirm_new_claim():
    f=dict(id='B1',check='restoring acceleration sign',reason='First write has positive sign',
           status='FAIL',identity=dict(check_type='relationship',quantity='restoring_acceleration',
           source='source_graph',method='displacement_slope',scope='component:q:rate',
           execution='static_analysis',measurement_available=False,run_id='run'))
    state=dict(run_id='run',overall='FAILED',findings=[f],calls=[],hypotheses=[])
    claim=dict(predicate='incorrect_restoring_direction',scope='component:q:rate',
               evidence_ids=['B1'],supporting_ids=['B1'],contradicting_ids=[])
    assert scientific_report(state,dict(defects=[claim]))['assertion_assessments'][0][
        'classification']=='unsupported_suspected_defect'


def test_local_conditional_mutation_preserves_independent_component():
    source=oscillator('rate-=q*step\nq+=rate*step\nw-=z*step\n'
                      'if z>0:\n    w+=3*z*step\nz+=w*step','z,w=2.,0.')
    results={c.identity.scope.rsplit('/',1)[-1]:c.status.value for c in signs(source)}
    assert results['component:q:rate']=='PASS'
    assert results['component:z:w']=='UNKNOWN'


@pytest.mark.parametrize('source',[
    oscillator('marker: set_gain() = 0\nrate-=k*q*step\nq+=rate*step',
               'def set_gain():\n    global k\n    k=-1\nk=1'),
    oscillator('rate-=k*q*step\nq+=rate*step',
               'def range(n):\n    global k\n    k=-1\n    return [0]\nk=1'),
    oscillator('rate: float\nrate-=q*step\nq+=rate*step'),
])
def test_opaque_bindings_or_annotations_are_unverified(source):
    assert signs(source) and all(c.status.value=='UNKNOWN' for c in signs(source))
