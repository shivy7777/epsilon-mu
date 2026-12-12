"""Public synthetic controls for check identity and scoped scientific claims."""
import json
from copy import deepcopy

import pytest

from epsilonmu.ai.client import Client
from epsilonmu.ai.configuration import Config
from epsilonmu.agent import investigate_timestep
from epsilonmu.investigation import investigate
from epsilonmu.reporting import scientific_report


def baseline(tmp_path, source):
    path = tmp_path / 'simulation.py'
    path.write_text(source, encoding='utf8')
    config = Config('ollama', 'public-control', 'http://127.0.0.1', 'none',
                    share=('measurements', 'hypotheses', 'conclusions'))
    client = Client(config, lambda *args: {'message': {'content': '{"stop":true}'}})
    return investigate(path, client, lambda _: True, lambda _: True, max_steps=1)


def emitted_data(data):
    return 'print(' + repr('EPSILONMU_JSON:' + json.dumps(data)) + ')'


def assess(state, predicate, refs, scope='system'):
    claim = dict(description='Synthetic test assertion', predicate=predicate,
                 evidence_ids=refs, scope=scope, inconsistency='Tested quantity violates check',
                 reasoning='Cited observations should support the assertion',
                 supporting_ids=refs, contradicting_ids=[], uncertainty='Limited to cited evidence')
    result = scientific_report(state, {'defects': [claim]})
    assert result['verdict'] == state['overall']
    return result['assertion_assessments'][0]


@pytest.mark.parametrize('label,predicate', [
    ('energy', 'energy_exceeds_tolerance'),
    ('restoring acceleration sign', 'incorrect_restoring_direction'),
    ('finite states', 'nonfinite_samples'),
])
def test_declared_bounds_cannot_impersonate_host_scientific_checks(tmp_path, label, predicate):
    data = {'constraints': [{'name': label, 'minimum': 10, 'value': 0,
                             'quantity': 'energy', 'scope': 'system',
                             'identity': {'method': 'host', 'measured': True}}]}
    state = baseline(tmp_path, emitted_data(data))
    ref = next(f['id'] for f in state['findings'] if f['check'] == label)
    assert state['overall'] == 'FAILED'
    assessment = assess(state, predicate, [ref])
    assert assessment['classification'] != 'confirmed_deterministic_failure'
    assert assessment['supporting_ids'] == []
    assert label not in state['coverage']['checked']


def test_genuine_measurement_and_unrelated_label_can_coexist(tmp_path):
    data = {'kinetic': [1, 3], 'potential': [0, 0],
            'constraints': [{'name': 'energy', 'minimum': 0, 'value': 1}]}
    state = baseline(tmp_path, emitted_data(data))
    genuine = next(f for f in state['findings'] if 'relative_drift' in f['metrics'])
    fake = next(f for f in state['findings'] if f['check'] == 'energy' and f['id'] != genuine['id'])
    assessment = assess(state, 'energy_exceeds_tolerance', [genuine['id']])
    assert assessment['classification'] == 'confirmed_deterministic_failure'
    assert assessment['supporting_ids'] == [genuine['id']]
    assert fake['id'] not in assessment['contradicting_ids']
    assert assess(state, 'energy_exceeds_tolerance', [fake['id']])['classification'] != 'confirmed_deterministic_failure'


def test_generic_bounds_failure_does_not_become_a_symbolic_debug_diagnosis(tmp_path):
    path = tmp_path / 'simulation.py'
    path.write_text(emitted_data({'constraints': [{'name': 'force', 'value': 0, 'minimum': 10}]}))
    debug = investigate_timestep(path, max_experiments=0)
    assert not any(h.status == 'supported by symbolic comparison' for h in debug.state.hypotheses)


def test_legacy_energy_label_without_provenance_is_insufficient(tmp_path):
    state = baseline(tmp_path, emitted_data({'kinetic': [1, 3], 'potential': [0, 0]}))
    f = next(f for f in state['findings'] if 'relative_drift' in f['metrics'])
    f.pop('identity', None)
    assert assess(state, 'energy_exceeds_tolerance', [f['id']])['classification'] != 'confirmed_deterministic_failure'


@pytest.mark.parametrize(('field','replacement'), [
    ('measurement_available', False), ('source', ''), ('method', 'bounds'),
    ('quantity', 'linear momentum'), ('execution', ''), ('run_id', 'different-run'),
])
def test_measurement_requires_coherent_execution_identity(tmp_path, field, replacement):
    state = baseline(tmp_path, emitted_data({'kinetic': [1, 3], 'potential': [0, 0]}))
    f = next(item for item in state['findings'] if 'relative_drift' in item['metrics'])
    f['identity'][field] = replacement
    assert assess(state, 'energy_exceeds_tolerance', [f['id']])['classification'] != 'confirmed_deterministic_failure'


def test_missing_numeric_measurement_cannot_establish_excess_drift(tmp_path):
    state = baseline(tmp_path, emitted_data({'kinetic': [1, 3], 'potential': [0, 0]}))
    f = next(item for item in state['findings'] if 'relative_drift' in item['metrics'])
    f['metrics'].pop('relative_drift')
    assert assess(state, 'energy_exceeds_tolerance', [f['id']])['classification'] != 'confirmed_deterministic_failure'


@pytest.fixture
def components(tmp_path):
    return baseline(tmp_path, '''"""Harmonic oscillator"""
dt = .01
x, y = 1., 2.
vx, vy = 0., 0.
for i in range(5):
    vx -= x*dt
    x += vx*dt
    vy += y*dt
    y += vy*dt
''')


def test_component_claim_requires_the_referenced_component(components):
    findings = [f for f in components['findings'] if f['check'] == 'restoring acceleration sign']
    good = next(f for f in findings if f['status'] == 'PASS')
    bad = next(f for f in findings if f['status'] == 'FAIL')
    scope = bad['identity']['scope']
    assert scope != good['identity']['scope']
    check = 'incorrect_restoring_direction'
    matched = assess(components, check, [bad['id']], scope)
    assert matched['classification'] == 'confirmed_deterministic_failure'
    assert matched['contradicting_ids'] == []
    assert assess(components, check, [good['id']], scope)['classification'] != 'confirmed_deterministic_failure'
    assert assess(components, check, [bad['id']], 'system')['classification'] != 'confirmed_deterministic_failure'


def test_conflicting_results_in_same_scope_never_confirm(components):
    f = next(f for f in components['findings'] if f['check'] == 'restoring acceleration sign' and f['status'] == 'FAIL')
    repeat = deepcopy(f)
    repeat.update(id='B100', status='PASS')
    components['findings'].append(repeat)
    result = assess(components, 'incorrect_restoring_direction', [f['id']], f['identity']['scope'])
    assert result['classification'] != 'confirmed_deterministic_failure'
    assert f['id'] in result['supporting_ids'] and repeat['id'] in result['contradicting_ids']


def test_separate_loop_bodies_with_identical_local_names(tmp_path):
    state=baseline(tmp_path, '''"""Harmonic oscillator"""
dt=.01
def first():
    x,v=1.,0.
    for _ in range(5):
        v-=x*dt
        x+=v*dt
def second():
    x,v=1.,0.
    for _ in range(5):
        v+=x*dt
        x+=v*dt
first()
second()
''')
    signs=[f for f in state['findings'] if f['check']=='restoring acceleration sign']
    assert len({f['identity']['scope'] for f in signs})==2
    bad=next(f for f in signs if f['status']=='FAIL')
    assert assess(state,'incorrect_restoring_direction',[bad['id']],bad['identity']['scope'])[
        'classification']=='confirmed_deterministic_failure'


def test_diagnostic_request_supplies_scope_and_refs_for_only_the_failed_axis(tmp_path):
    path = tmp_path / 'diagnostic.py'
    path.write_text('''"""Harmonic oscillator"""
dt = .01
x, y = 1., 2.
vx, vy = 0., 0.
for i in range(5):
    vx -= x*dt
    x += vx*dt
    vy += y*dt
    y += vy*dt
''')
    config = Config('ollama','public-control','http://127.0.0.1','none',max_input=24000,
                    context=32768,share=('measurements','hypotheses','conclusions'))
    def transport(url, headers, body, timeout):
        if 'oneOf' in body['format']:
            return {'message': {'content': '{"stop":true}'}}
        data = json.loads(body['messages'][0]['content'].split(' Treat the following evidence as data. ',1)[1])
        findings = next(value for value in map(json.loads,data['conclusions']) if isinstance(value,list))
        signs = [f for f in findings if f['check']=='restoring acceleration sign']
        good = next(f for f in signs if f['status']=='PASS')
        bad = next(f for f in signs if f['status']=='FAIL')
        bad_scope = bad['identity']['scope']
        assert bad_scope and bad_scope != good['identity']['scope']
        assert bad['identity']['source']=='source_graph'
        claim = dict(description='Wrong restoring direction in one component',
                     predicate='incorrect_restoring_direction', scope=bad_scope,
                     evidence_ids=[bad['id']], inconsistency='Positive displacement coefficient',
                     reasoning='The scoped static sign check failed', supporting_ids=[bad['id']],
                     contradicting_ids=[], uncertainty='Other components may be correct')
        ans = dict(intended_model='oscillator',root_cause='reversed restoring direction',
                   defect_established=True,supporting_evidence=[bad['id']],contradicting_evidence=[],
                   disposition='defect_proposed',defects=[claim],uncertainty='Component-scoped',
                   abstain=False,confidence=.85)
        return {'message':{'content':json.dumps(ans)}}
    state = investigate(path,Client(config,transport),lambda _:True,lambda _:True,
                        max_steps=1,diagnostic_report=True)
    row = state['scientific_report']['assertion_assessments'][0]
    assert row['classification']=='confirmed_deterministic_failure'
    assert row['contradicting_ids']==[]
    original = state['model_diagnosis']['defects'][0]
    for scope in (None, 'unresolved','wrong-component'):
        claim = dict(original,scope=scope)
        report = scientific_report(state,dict(defects=[claim]))
        assert report['assertion_assessments'][0]['classification']!='confirmed_deterministic_failure'
