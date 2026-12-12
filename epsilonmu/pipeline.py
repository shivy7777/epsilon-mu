"""Inspect, observe and verify a script's explicit or recovered evidence."""

import ast
from hashlib import sha256
import json
from uuid import uuid4
from dataclasses import dataclass
from dataclasses import replace
from enum import Enum
from pathlib import Path

from .analysis import Analysis, inspect_file, inspect_source
from .execution import RunResult
from .observation import Observation, Provenance, observe_file
from .knowledge import evaluate_rules
from .physics_rules import verify_relationships
from .trace_validation import validated_trace
from .trace_coverage import expected_coverage, coverage_matches
from .history_coverage import HistoryAlignment, HistoryObservation, history_plans, verified_histories
from .verification import (CheckResult, Status, check_angular_momentum,
                           check_convergence, check_energy_conservation,
                           check_linear_momentum, check_stability)

PREFIX = 'EPSILONMU_JSON:'


class OverallOutcome(str, Enum):
    VERIFIED = 'VERIFIED'
    FAILED = 'FAILED'
    INCONCLUSIVE = 'INCONCLUSIVE'


@dataclass(frozen=True)
class VerificationReport:
    analysis: Analysis
    run: RunResult
    checks: tuple[CheckResult, ...]
    status: Status
    observations: tuple[Observation, ...] = ()
    outcome: OverallOutcome = OverallOutcome.INCONCLUSIVE
    run_id: str = ''
    histories: tuple[HistoryObservation, ...] = ()
    history_alignment: HistoryAlignment | None = None


def transition_plan(analysis, source, run_id):
    tree = ast.parse(source)
    loops = {node.lineno: node for node in ast.walk(tree) if isinstance(node, (ast.For, ast.While))}
    specs = []
    for check in analysis.oscillator_checks:
        loop = loops.get(check.block_line)
        if loop and loop.body[0].lineno > loop.lineno:
            scope = f'block:{loop.lineno}/component:{check.position}:{check.velocity}'
            specs.append((scope, loop.lineno, loop.body[0].lineno, check.position,
                          check.velocity, check.timestep))
    return dict(run_id=run_id, digest=sha256(source).hexdigest(), specs=specs)


def executed_relationships(analysis, plan, trace, expected=None):
    trace = validated_trace(plan, trace)
    complete = coverage_matches(expected, trace)
    scopes = {spec[0] for spec in plan['specs']}
    for check in verify_relationships(analysis):
        if check.identity.quantity != 'restoring_acceleration':
            yield check
            continue
        scope = check.identity.scope
        covered = (isinstance(trace, dict) and trace.get('run_id') == plan['run_id']
                   and isinstance(trace.get('rows'), list) and scope in scopes)
        rows = [row for row in trace['rows'] if row['scope'] == scope] if covered else []
        if not complete:
            yield replace(check, status=Status.UNKNOWN,
                          reason=f'UNKNOWN: independent execution coverage was not established; '
                                 f'{sum(row["entered"] for row in rows)} observed steps. '
                                 f'Static assessment: {check.reason}',
                          identity=replace(check.identity, block_execution='UNKNOWN'))
            continue
        if not rows:
            state = 'NOT_EXECUTED' if covered else 'UNKNOWN'
            status = Status.NOT_APPLICABLE if state == 'NOT_EXECUTED' else Status.UNKNOWN
            yield replace(check, status=status, reason=f'{state}: no observed invocation. Static assessment: {check.reason}',
                          identity=replace(check.identity, block_execution=state,
                                           execution_coverage='source_schedule' if covered else 'UNKNOWN'))
        for row in rows:
            invocation = row['invocation']
            identity = replace(check.identity, execution='observed_scalar_loop', measurement_available=True,
                               block_execution='EXECUTED', invocation=invocation,
                               scope=f'{scope}/invocation:{invocation}', execution_coverage='source_schedule')
            count = row['inward'] if check.status == Status.PASS else row['outward']
            matches = (check.status in (Status.PASS, Status.FAIL) and count > 0 and not row['unknown']
                       and not (row['inward'] and row['outward']))
            yield replace(check, identity=identity, status=check.status if matches else Status.UNKNOWN,
                          reason=f"Invocation {invocation}, {row['entered']} observed steps: "
                                 f"{row['inward']} restoring, {row['outward']} anti-restoring, "
                                 f"{row['unknown']} unresolved. Static assessment: {check.reason}")


def verify_file(path: str | Path, timeout: float = 10, *, forward_env=()) -> VerificationReport:
    run_id = uuid4().hex
    source = Path(path).read_bytes()
    analysis = inspect_source(source.decode('utf-8'))
    plan = transition_plan(analysis, source, run_id)
    contracts = history_plans(ast.parse(source))
    if contracts and all(c['spec'] for c in contracts):
        plan['histories'] = [c['spec'] for c in contracts]
    # Keep the host proof out of the child protocol. A child completeness flag
    # and mutually consistent counters establish only observational coherence.
    expected = expected_coverage(ast.parse(source), plan['specs'])
    observed = observe_file(path, timeout, forward_env=forward_env,
                            trace_plan=plan if plan['specs'] or plan.get('histories') else None)
    run = observed.run
    checks: list[CheckResult] = []
    history_checks, histories, alignment = verified_histories(
        contracts, run.trace if run.exit_code == 0 and not run.timed_out else None, plan)
    def measured(check, kind, quantity, method, source='declared_series'):
        available = check.status in (Status.PASS,Status.FAIL,Status.WARNING)
        return check.identified(kind,quantity,source,method,'system','simulation',available)
    if run.timed_out:
        checks.append(CheckResult('execution', Status.FAIL, 'Execution timed out', category='runtime'))
    elif run.exit_code != 0:
        checks.append(CheckResult('execution', Status.FAIL, f'Process exited {run.exit_code}: {run.stderr[-500:]}', category='runtime'))
    else:
        lines = [line[len(PREFIX):] for line in run.stdout.splitlines() if line.startswith(PREFIX)]
        if lines:
            try:
                data = json.loads(lines[-1])
                if not isinstance(data, dict):
                    raise ValueError('Expected a JSON object')
                if 'states' in data:
                    checks.append(measured(check_stability(data['states']), 'stability','state','finite_samples'))
                if 'kinetic' in data and 'potential' in data:
                    checks.append(measured(check_energy_conservation(data['kinetic'], data['potential']),
                                           'conservation','mechanical_energy','maximum_relative_drift'))
                if 'linear_momentum' in data:
                    checks.append(measured(check_linear_momentum(data['linear_momentum']),
                                           'conservation','linear_momentum','maximum_relative_drift'))
                if 'angular_momentum' in data:
                    checks.append(measured(check_angular_momentum(data['angular_momentum']),
                                           'conservation','angular_momentum','maximum_relative_drift'))
                if 'timesteps' in data and 'observables' in data:
                    checks.append(measured(check_convergence(data['timesteps'], data['observables']),
                                           'convergence','observable','successive_differences'))
                for index,item in enumerate(data.get('constraints', [])):
                    value, lower, upper = item['value'], item.get('minimum'), item.get('maximum')
                    passed = (lower is None or value >= lower) and (upper is None or value <= upper)
                    checks.append(CheckResult(item.get('name', 'constraint'), Status.PASS if passed else Status.FAIL,
                                              f'Value {value}; bounds [{lower}, {upper}]',
                                              category='physical relationship').identified(
                        'constraint','user_scalar','declared_constraint','bounds',
                        f'constraint:{index+1}','simulation'))
                if not checks:
                    checks.append(CheckResult('evidence', Status.UNKNOWN, 'No recognized verification fields'))
            except (ValueError, TypeError, KeyError) as exc:
                checks.append(CheckResult('evidence', Status.FAIL, f'Invalid result data: {exc}'))
        else:
            from math import isfinite
            numeric = [item for item in observed.observations if item.provenance == Provenance.INSTRUMENTED]
            coverage = observed.numeric_coverage
            witnessed = sum(not isinstance(value, int) and not isfinite(value)
                            for item in numeric for value in item.values)
            nonfinite = witnessed or (coverage['nonfinite'] if coverage else 0)
            if numeric or coverage and (coverage['sampled'] or coverage['skipped']):
                complete = coverage is not None and not coverage['skipped']
                finite_status = Status.FAIL if nonfinite else Status.PASS if complete else Status.UNKNOWN
                gaps = ', '.join(sorted(coverage['skipped'])) if coverage else 'missing or invalid coverage metadata'
                reason = ('Actual nonfinite numeric values observed' if nonfinite else
                          'All numeric values examined at sampled boundaries are finite' if complete else
                          f'Finiteness is unknown: incomplete numerical observations ({gaps})')
                checks.append(measured(CheckResult('finite states', finite_status,
                    reason + '; this does not establish complete-trajectory finiteness',
                    dict(observed_nonfinite=nonfinite,
                         sampled=coverage['sampled'] if coverage else sum(len(o.values) for o in numeric),
                         coverage_complete=int(complete))),
                    'stability','sampled_values','finite_samples','instrumentation'))
                checks[-1] = replace(checks[-1], identity=replace(checks[-1].identity, scope='observed_numeric_bindings'))
            series = [item for item in observed.observations
                      if item.provenance == Provenance.INSTRUMENTED and len(item.values) >= 2]
            if series:
                by_name = {item.name.lower(): item for item in series}
                kinetic = by_name.get('kinetic') or by_name.get('kinetic_energy')
                potential = by_name.get('potential') or by_name.get('potential_energy')
                if kinetic and potential:
                    energy = check_energy_conservation(kinetic.values, potential.values)
                    energy = replace(energy, reason=energy.reason +
                                     '; recovered samples only, without complete-history certification')
                    if energy.status == Status.FAIL and analysis.domain not in {'harmonic oscillator', 'orbital mechanics'}:
                        energy = CheckResult(energy.name, Status.WARNING,
                                             energy.reason + '; conservation was not established for this model',
                                             energy.metrics)
                    checks.append(measured(energy,'conservation','candidate_energy','maximum_relative_drift',
                                           'instrumentation'))
                momentum = by_name.get('linear_momentum')
                if momentum:
                    checks.append(measured(check_linear_momentum(momentum.values),'conservation',
                                           'candidate_momentum','maximum_relative_drift','instrumentation'))
            if not checks:
                checks.append(CheckResult('evidence', Status.UNKNOWN, 'No checkable numeric series recovered'))
        physical_names = {'F = ma', 'g = GM/r^2', 'p = mv', 'K = 1/2 mv^2', 'F = -kx'}
        context = dict(observed.explicit_data or {})
        if 'earth_surface' in analysis.context.labels:
            context.setdefault('environment', 'earth_surface')
        if 'si_units' in analysis.context.labels:
            context['source_si_hint'] = True
        checks.extend(replace(item, category='physical relationship' if item.name in physical_names
                              else 'plausibility') for item in
                      evaluate_rules(observed.observations, context=context))
        checks.extend(executed_relationships(analysis, plan, run.trace, expected))
    # Preserve the existing evidence ordering/IDs before adding new scoped findings.
    checks.extend(history_checks)
    substantive_pass = any(item.status == Status.PASS and
                           (item.category == 'physical relationship' or
                            item.name in {'energy', 'linear momentum', 'angular momentum'})
                           for item in checks)
    status = (Status.FAIL if any(c.status == Status.FAIL for c in checks) else
              Status.WARNING if any(c.status == Status.WARNING for c in checks) else
              Status.PASS if substantive_pass else Status.UNKNOWN)
    model_supported = analysis.classification.confidence >= 0.75
    outcome = (OverallOutcome.FAILED if status == Status.FAIL else
               OverallOutcome.VERIFIED if status == Status.PASS and substantive_pass and model_supported else
               OverallOutcome.INCONCLUSIVE)
    identified = []
    for item in checks:
        if item.identity.check_type == 'unclassified':
            # Runtime diagnostics and absent/malformed observation data establish no invariant.
            item = item.identified('diagnostic','execution','host_runtime','execution_status',
                                   'system','simulation')
        identified.append(replace(item, identity=replace(item.identity,run_id=run_id)))
    return VerificationReport(analysis, run, tuple(identified), status, observed.observations, outcome,run_id,histories,alignment)
