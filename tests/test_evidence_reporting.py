import json
from dataclasses import asdict
from pathlib import Path

import pytest

from epsilonmu.ai.configuration import AIError
from epsilonmu.reporting import decode_diagnosis, scientific_report
from epsilonmu.verification import EvidenceIdentity, check_conservation
from evaluation.run import trial


def defect(predicate, ref, description):
    return dict(description=description, predicate=predicate, scope='system',evidence_ids=[ref],
                inconsistency='Claimed discrepancy', reasoning='Interpretation of the cited record',
                supporting_ids=[ref], contradicting_ids=[], uncertainty='Alternative explanations remain.')


def diagnosis(*claims):
    return dict(intended_model='oscillator',root_cause='undetermined',defect_established=bool(claims),
                supporting_evidence=[],contradicting_evidence=[],
                disposition='defect_proposed' if claims else 'no_defect_established_in_scope',
                defects=list(claims), uncertainty='Only supplied observations were checked.',
                confidence=0.8, abstain=not claims)


@pytest.mark.parametrize('name,description,expected',[
    ('correct','Energy is not conserved; the oscillator may be non-conservative.',
     'unsupported_suspected_defect'),
    ('unstable','Energy drift is 20,750.64%.','confirmed_deterministic_failure'),
])
def test_oscillator_final_answer(name,description,expected):
    raw=diagnosis(defect('energy_exceeds_tolerance','B2',description))
    content=json.dumps(raw,indent=3)
    def transport(url,headers,body,timeout):
        if 'disposition' in body['format'].get('properties',{}):
            answer=content
        elif 'oneOf' in body['format']:
            answer='{"stop":true}'
        else:
            answer='{"highlights":["T1.cause"]}'
        return dict(message=dict(content=answer,thinking='excluded trace'))
    source=Path('examples/oscillator',name+'.py').read_text()
    row=trial('C',source,lambda _:True,transport)
    report=row['scientific_report']
    assert row['raw_diagnostic_content']==content and row['response']==raw
    assert 'excluded trace' not in json.dumps(row)
    assert report['assertion_assessments'][0]['classification']==expected
    assert description not in json.dumps(report)
    quantity=report['energy_drift'][0]
    assert quantity['tolerance_ratio']==0.01 and quantity['tolerance_percent']==1
    if name=='correct':
        assert report['verdict']=='VERIFIED' and report['confirmed_failures']==[]
        assert report['assertion_assessments'][0]['contradicting_ids']==['B2']
        assert quantity['percent']==pytest.approx(0.5025,abs=0.0001)
    else:
        assert report['verdict']=='FAILED' and quantity['percent']==pytest.approx(2075063.925,abs=.01)
        assert quantity['dimensionless_ratio']==pytest.approx(20750.639,abs=.001)
        assert quantity['verification_status']=='FAIL'


@pytest.mark.parametrize('predicate,check,status,expected_against',[
    ('nonfinite_samples','finite states','PASS',['B1']),
    ('incorrect_restoring_direction','restoring acceleration sign','PASS',['B1']),
    ('incorrect_restoring_direction','restoring acceleration sign','UNKNOWN',[]),
    ('incorrect_restoring_direction','finite states','PASS',[]),
    ('other','finite states','PASS',[]),
])
def test_only_performed_checks_constrain_model(predicate,check,status,expected_against):
    scope='block:3/component:x:v/invocation:1' if check=='restoring acceleration sign' else 'system'
    identity=(EvidenceIdentity('relationship','restoring_acceleration','source_graph','python_scalar_replay_direction',
                              scope,'observed_scalar_loop',True,'run','EXECUTED',1,
                              execution_coverage='source_schedule') if scope!='system' else
              EvidenceIdentity('stability','state','declared_series','finite_samples','system','simulation',True,'run'))
    state=dict(overall='INCONCLUSIVE',run_id='run',findings=[dict(id='B1',check=check,status=status,
               reason='test',identity=asdict(identity))],
               hypotheses=[],calls=[],coverage=dict(unverified=['spring force']))
    claim=defect(predicate,'B1','The alternative model violates a spring law')
    claim['scope']=scope
    result=scientific_report(state,decode_diagnosis(diagnosis(claim)))
    assessment=result['assertion_assessments'][0]
    assert assessment['classification']=='unsupported_suspected_defect'
    assert assessment['contradicting_ids']==expected_against
    assert result['unresolved_governing_relationships']==['spring force']
    assert result['verdict']=='INCONCLUSIVE'


def test_refinement_support_is_narrow_and_reference_checked():
    def identity(run):
        return asdict(EvidenceIdentity('conservation','mechanical_energy','declared_series',
                      'maximum_relative_drift','system','simulation',True,run))
    state=dict(overall='FAILED',run_id='baseline',findings=[dict(id='B1',reason='drift',
        check='energy',status='FAIL',metrics=dict(relative_drift=10,tolerance_ratio=.01),
        identity=identity('baseline'))],hypotheses=[],calls=[dict(
        id='T1',tool='refinement',new_evidence=True,output=dict(
            baseline_drift=10,baseline_run_id='baseline',experiments=[dict(relative_drift=1,
            identity=identity('refined'),energy_status='FAIL',tolerance_ratio=.01)]))])
    claims=[defect('refinement_reduces_drift',ref,'Therefore the force law is correct.')
            for ref in ('T1','T99')]
    a,b=scientific_report(state,diagnosis(*claims))['assertion_assessments']
    assert a['classification']=='experimentally_supported_hypothesis' and 'cause remains unresolved' in a['reason']
    assert b['classification']=='unsupported_suspected_defect' and b['unknown_ids']==['T99']


def test_abstention_and_required_fields():
    for choice in ('no_defect_established_in_scope','insufficient_evidence','suspected_issue_unverified',
                   'further_experiments_required'):
        value=dict(diagnosis(),disposition=choice)
        assert decode_diagnosis(value)==value
    claim=defect('energy_exceeds_tolerance','B2','unsupported')
    for key in claim:
        with pytest.raises(AIError):
            decode_diagnosis(diagnosis({k:v for k,v in claim.items() if k!=key}))
    assert check_conservation([1,1.05],'energy',.08).metrics['tolerance_ratio']==.08


@pytest.mark.parametrize('status', ['PASS', 'FAIL'])
@pytest.mark.parametrize('coverage', [None, 'UNKNOWN', 'observer_complete', True])
@pytest.mark.parametrize('label', ['restoring acceleration sign', 'direction observation'])
def test_legacy_or_child_only_coverage_cannot_confirm_or_contradict(status, coverage, label):
    # This was the full pre-correction identity: observation and a matching run
    # alone did not establish that all steps/invocations had been observed.
    scope = 'block:4/component:q:r/invocation:1'
    identity = asdict(EvidenceIdentity('relationship', 'restoring_acceleration', 'source_graph',
                      'python_scalar_replay_direction', scope, 'observed_scalar_loop',
                      True, 'run', 'EXECUTED', 1))
    identity.pop('execution_coverage', None)
    if coverage is not None:
        identity['execution_coverage'] = coverage
    state = dict(run_id='run', overall='INCONCLUSIVE', calls=[], hypotheses=[], findings=[dict(
        id='B1', check=label, status=status,
        identity=identity, metrics={}, reason='A partial observation')])
    claim = dict(defect('incorrect_restoring_direction', 'B1', 'Claimed direction defect'), scope=scope)
    report = scientific_report(state, diagnosis(claim))
    assessment = report['assertion_assessments'][0]
    assert assessment['classification'] == 'unsupported_suspected_defect'
    assert assessment['supporting_ids'] == assessment['contradicting_ids'] == []
    assert report['confirmed_failures'] == []
    assert report['unverified_sign_finding_ids'] == ['B1']
