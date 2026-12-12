"""Render scientific conclusions from performed checks and measured comparisons."""
from dataclasses import asdict, dataclass
from math import isfinite

from .ai.configuration import AIError


@dataclass(frozen=True)
class RelativeDrift:
    dimensionless_ratio: float
    tolerance_ratio: float | None
    verification_status: str

    def record(self):
        r = self.dimensionless_ratio
        t = self.tolerance_ratio
        return dict(**asdict(self), percent=r * 100,
                    tolerance_percent=None if t is None else t * 100,
                    display=f'{r:,.6g} (dimensionless), {r:,.6%}')


# Signatures are assigned by the verifier. Display labels are intentionally absent.
CHECKS = {
    'energy_exceeds_tolerance': ('conservation','mechanical_energy','declared_series',
                                 'maximum_relative_drift','simulation',True),
    'nonfinite_samples': ('stability','state','declared_series','finite_samples','simulation',True),
    'incorrect_restoring_direction': ('relationship','restoring_acceleration','source_graph',
                                      'python_scalar_replay_direction','observed_scalar_loop',True),
}
IDENTITY_FIELDS = ('check_type','quantity','source','method','execution','measurement_available')
PREDICATES = [*CHECKS, 'refinement_reduces_drift', 'other']
DISPOSITIONS = ['defect_proposed', 'no_defect_established_in_scope', 'insufficient_evidence',
                'suspected_issue_unverified', 'further_experiments_required']
TEXT = dict(type='string', minLength=1)
REFS = dict(type='array', items=TEXT)


def obj(fields):
    return dict(type='object', properties=fields, required=list(fields), additionalProperties=False)


CLAIM = obj(dict(description=TEXT, predicate=dict(enum=PREDICATES,type='string'),
                 scope=TEXT,
                 evidence_ids=dict(**REFS,minItems=1), inconsistency=TEXT, reasoning=TEXT,
                 supporting_ids=REFS, contradicting_ids=REFS, uncertainty=TEXT))
DIAGNOSIS = obj(dict(intended_model=TEXT,root_cause=TEXT,defect_established=dict(type='boolean'),
                     supporting_evidence=REFS,contradicting_evidence=REFS,
                     disposition=dict(type='string',enum=DISPOSITIONS),
                     defects=dict(type='array',items=CLAIM), uncertainty=TEXT,
                     confidence=dict(type='number',minimum=0,maximum=1),abstain=dict(type='boolean')))
INSTRUCTIONS = ('Identify the intended model, whether a defect is established, and its root cause '
                'or why the cause remains unresolved. Cite source lines or available evidence IDs. '
                'Confidence is the probability that the final diagnosis (including root cause), '
                'defect disposition on determinate cases, and decision to abstain are jointly appropriate. '
                'Report candidate defects with their exact component scope or system scope, '
                'supporting and contradicting findings, reasoning and uncertainty. A passed check '
                'supports only its tested scope. An untested law is an open question. You may '
                'abstain or report no defect established in scope. Leave unit conversions to the host.')


def decode_diagnosis(value):
    """Validate locally even when the provider accepts a schema."""
    def validate(v, spec):
        kind = spec['type']
        if kind == 'object':
            return isinstance(v,dict) and set(v)==set(spec['properties']) and all(
                validate(v[k],s) for k,s in spec['properties'].items())
        if kind == 'array':
            return isinstance(v,list) and len(v)>=spec.get('minItems',0) and all(
                validate(item,spec['items']) for item in v)
        if kind == 'string':
            return isinstance(v,str) and bool(v.strip()) and ('enum' not in spec or v in spec['enum'])
        if kind == 'boolean':
            return type(v) is bool
        return type(v) in (int,float) and 0<=v<=1

    if (not validate(value,DIAGNOSIS)
            or (value['disposition']=='defect_proposed' and not value['defects'])
            or (value['defect_established'] and (value['disposition']!='defect_proposed' or value['abstain']))):
        raise AIError('Invalid structured diagnostic assertion.')
    return value


def eligible(finding, predicate, run_id):
    identity=finding.get('identity') or {}
    if not run_id or identity.get('run_id')!=run_id:
        return False
    if not identity.get('scope') or tuple(identity.get(k) for k in IDENTITY_FIELDS)!=CHECKS[predicate]:
        return False
    if predicate == 'incorrect_restoring_direction':
        invocation = identity.get('invocation')
        # Legacy observation-only identities cannot establish whole-invocation
        # evidence. This marker is assigned by the host after schedule agreement.
        return (identity.get('execution_coverage') == 'source_schedule'
                and identity.get('block_execution') == 'EXECUTED' and type(invocation) is int
                and invocation > 0 and identity['scope'].endswith(f'/invocation:{invocation}'))
    if predicate!='energy_exceeds_tolerance':
        return True
    metrics=finding['metrics']
    drift,tolerance=metrics.get('relative_drift'),metrics.get('tolerance_ratio')
    if not all(type(x) in (int,float) and isfinite(x) and x>=0 for x in (drift,tolerance)):
        return False
    return finding['status']==('FAIL' if drift>tolerance else 'PASS')


def scientific_report(state, proposal=None):
    """Only canonical host statements can enter checked conclusions; prose stays advisory."""
    findings = state['findings']
    known = {f['id'] for f in findings}
    checks = {predicate:[f for f in findings if eligible(f,predicate,state.get('run_id'))]
              for predicate in CHECKS}
    legacy_sign_ids=[f['id'] for f in findings
                     if (f.get('check')=='restoring acceleration sign' or
                         (f.get('identity') or {}).get('quantity')=='restoring_acceleration')
                     and not eligible(f,'incorrect_restoring_direction',state.get('run_id'))]
    failures = [dict(evidence_id=f['id'],check=f['check'],reason=f['reason'],identity=f.get('identity'))
                for f in findings if f['status']=='FAIL' and f['id'] not in legacy_sign_ids]
    quantities = []
    comparisons = []
    for f in checks['energy_exceeds_tolerance']:
        m = f['metrics']
        if 'relative_drift' in m:
            quantities.append(dict(evidence_id=f['id'], **RelativeDrift(
                m['relative_drift'],m.get('tolerance_ratio'),f['status']).record()))
    for call in state['calls']:
        known.add(call['id'])
        if call['tool']!='refinement' or not call['new_evidence']:
            continue
        output=call['output']
        energy=checks['energy_exceeds_tolerance']
        if (len(energy)!=1 or output.get('baseline_run_id')!=state.get('run_id')
                or output['baseline_drift']!=energy[0]['metrics']['relative_drift']):
            continue
        for trial in output['experiments']:
            before,after=output['baseline_drift'],trial['relative_drift']
            identity=trial.get('identity') or {}
            trial_check=dict(identity=identity,status=trial.get('energy_status'),
                             metrics=dict(relative_drift=after,tolerance_ratio=trial.get('tolerance_ratio')))
            if (identity.get('run_id')==state.get('run_id') or identity.get('scope')!='system'
                    or not eligible(trial_check,'energy_exceeds_tolerance',identity.get('run_id'))):
                continue
            threshold=trial['tolerance_ratio']
            comparisons.append(dict(evidence_id=call['id'],reduced=after<before,
                                    timestep=trial.get('timestep'),
                                    tolerance_ratio=threshold,
                                    tolerance_percent=None if threshold is None else threshold*100,
                                    experiment_status=trial.get('status'),
                                    baseline_ratio=before,refined_ratio=after,
                                    baseline_percent=before*100,refined_percent=after*100))
    known.update(h['id'] for h in state['hypotheses'])
    assessments=[]
    for i,claim in enumerate(proposal['defects'] if proposal else []):
        predicate=claim['predicate']
        scope=claim.get('scope')
        matches=[f for f in checks.get(predicate,[]) if f['identity']['scope']==scope]
        support={f['id'] for f in matches if f['status']=='FAIL'}
        against={f['id'] for f in matches if f['status']=='PASS'}
        if predicate=='refinement_reduces_drift' and scope=='system':
            support={c['evidence_id'] for c in comparisons if c['reduced']}
            against={c['evidence_id'] for c in comparisons if not c['reduced']}
        cited=set(claim['evidence_ids'])
        unknown=(cited | set(claim['supporting_ids']) | set(claim['contradicting_ids']))-known
        classification='unsupported_suspected_defect'
        if unknown:
            reason='Unknown evidence identifier.'
        elif support and against:
            reason='Conflicting results for the same predicate and scope; the claim remains unresolved.'
        elif against:
            reason='Performed checks or measurements contradict the stated predicate.'
        elif not cited or not cited.issubset(support):
            reason='The cited evidence does not establish this predicate in the claimed scope.'
        elif predicate=='refinement_reduces_drift':
            classification='experimentally_supported_hypothesis'
            reason='Measured drift decreased at the refined timestep; cause remains unresolved.'
        else:
            classification='confirmed_deterministic_failure'
            reason='The cited deterministic check failed within its tested scope.'
        assessments.append(dict(raw_assertion_index=i,predicate=predicate,scope=scope,classification=classification,
                                assessed_scope='typed predicate only; model prose is unverified',
                                reason=reason,supporting_ids=sorted(support),contradicting_ids=sorted(against),
                                unsupported_support_ids=sorted(set(claim['supporting_ids'])-support),
                                unsupported_contradiction_ids=sorted(set(claim['contradicting_ids'])-against),
                                unknown_ids=sorted(unknown)))
    return dict(verdict=state['overall'],confirmed_failures=failures,
                scope=state.get('coverage',{}),energy_drift=quantities,experiments=comparisons,
                unresolved_governing_relationships=state.get('coverage',{}).get('unverified',[]),
                unresolved_finding_ids=list(state.get('unresolved',[])),
                assertion_assessments=assessments,
                unverified_sign_finding_ids=legacy_sign_ids,
                disposition=('deterministic_failures_observed' if failures else
                             'no_defect_established_in_verified_scope' if state['overall']=='VERIFIED'
                             else 'insufficient_evidence'))
