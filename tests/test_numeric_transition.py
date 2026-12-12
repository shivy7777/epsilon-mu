"""Independent Python arithmetic oracles for scalar transition certification."""
import pytest

from epsilonmu.analysis import inspect_source
from epsilonmu.physics_rules import verify_relationships


def direction(prefix, update, initial='a,r=1.,0.'):
    source = ('"""harmonic oscillator"""\n' + initial + '\nh=.125\n' + prefix +
              '\nfor i in range(1):\n    ' + update.replace('\n', '\n    ') +
              '\n    a+=r*h\n')
    checks = verify_relationships(inspect_source(source))
    return next(c for c in checks if c.name == 'restoring acceleration sign')


@pytest.mark.parametrize('subtract, expected', [(False, 'PASS'), (True, 'FAIL')])
def test_runtime_cancellation(subtract, expected):
    gain = (1e16 + 1) - 1e16 - 0.5
    r = 0.
    if subtract:
        r -= gain * 1. * .125
    else:
        r += gain * 1. * .125
    assert r == (.0625 if subtract else -.0625)
    check = direction('gain=(1e16+1)-1e16-0.5',
                      'r-=gain*a*h' if subtract else 'r+=gain*a*h')
    assert check.status.value == expected

@pytest.mark.parametrize('prefix, update, initial, expected', [
    ('gain=(1e16-1e16)+(1-.5)', 'r+=gain*a*h', 'a,r=1.,0.', 'FAIL'),
    ('base=10**4\nlarge=1e16\npartial=large+1\ngain=partial-large-.5',
     'r+=gain*a*h', 'a,r=1.,0.', 'PASS'),
    ('', 't=1e16+1\ngain=-(t-1e16-.5)\nr-=gain*a*h', 'a,r=1.,0.', 'PASS'),
    ('gain=(10000000000000000+1)-10000000000000000-.5',
     'r+=gain*a*h', 'a,r=1.,0.', 'FAIL'),
    ('gain=-1e300', 'r+=gain*a*h', 'a,r=1.,0.', 'PASS'),
    ('gain=-1e-300', 'r+=gain*a*h', 'a,r=1.,0.', 'PASS'),
    ('gain=-1e308', 'r+=gain*a*h', 'a,r=2.,0.', 'UNKNOWN'),
    ('gain=-1e308*2', 'r+=gain*a*h', 'a,r=1.,0.', 'UNKNOWN'),
    ('gain=-1e-300*1e-300', 'r+=gain*a*h', 'a,r=1.,0.', 'UNKNOWN'),
    ('gain=-5e-324', 'r+=gain*a*h', 'a,r=1.,0.', 'UNKNOWN'),
    ('gain=-1', 'r+=gain*a*h', 'a,r=1.,1e25', 'UNKNOWN'),
    ('', 'r+=1e16*a*h\nr+=a*h\nr-=1e16*a*h', 'a,r=1.,0.', 'UNKNOWN'),
    ('', 'r+=1e16*a*h\nr-=1e16*a*h\nr+=a*h', 'a,r=1.,0.', 'FAIL'),
    ('gain=3//2', 'r-=gain*a*h', 'a,r=1.,0.', 'UNKNOWN'),
])
def test_python_numeric_boundaries(prefix, update, initial, expected):
    check = direction(prefix, update, initial)
    assert check.status.value == expected
    assert check.reason


def test_legacy_exact_arithmetic_cannot_confirm_a_defect(tmp_path):
    from dataclasses import asdict
    from epsilonmu.reporting import scientific_report

    from epsilonmu.pipeline import verify_file
    path = tmp_path / 'trajectory.py'
    path.write_text('"harmonic oscillator"\na,r=1.,0.\nh=.125\nfor i in range(1):\n    r+=.5*a*h\n    a+=r*h\n')
    check = next(c for c in verify_file(path).checks if c.name == 'restoring acceleration sign')
    identity = dict(asdict(check.identity), run_id='audit')
    finding = dict(id='B1', check=check.name, status='FAIL', identity=identity,
                   reason=check.reason, metrics=check.metrics)
    state = dict(run_id='audit', overall='FAILED', hypotheses=[], calls=[], findings=[finding])
    claim = dict(predicate='incorrect_restoring_direction', scope=identity['scope'],
                 evidence_ids=['B1'], supporting_ids=['B1'], contradicting_ids=[])
    for method, expected in [('python_scalar_replay_direction', 'confirmed_deterministic_failure'),
                             ('complete_step_displacement_slope', 'unsupported_suspected_defect')]:
        identity['method'] = method
        report = scientific_report(state, dict(defects=[claim]))
        assert report['assertion_assessments'][0]['classification'] == expected
        assert report['verdict'] == 'FAILED'
