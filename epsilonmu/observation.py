"""Structured observations from static source, stdout and runtime tracing."""

import ast
import json
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .execution import RunResult, run_script

EXPLICIT_PREFIX = 'EPSILONMU_JSON:'
PROBE_PREFIX = 'EPSILONMU_INSTRUMENTED:'
COVERAGE_PREFIX = 'EPSILONMU_OBSERVATION_COVERAGE:'
STDOUT_NUMBER = re.compile(r'^\s*([A-Za-z_][\w ]{0,50})\s*[:=]\s*([-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?)\s*$')


class Provenance(str, Enum):
    STATIC = 'static'
    STDOUT = 'stdout'
    INSTRUMENTED = 'instrumented'
    EXPLICIT = 'explicit'


@dataclass(frozen=True)
class Observation:
    name: str
    values: tuple[float, ...]
    provenance: Provenance
    line: int | None = None
    scope: str | None = None
    unit: str | None = None
    role: str = 'unknown'

    @property
    def kind(self) -> str:
        return 'series' if len(self.values) > 1 else 'scalar'


@dataclass(frozen=True)
class ObservationRun:
    run: RunResult
    observations: tuple[Observation, ...]
    explicit_data: dict | None
    numeric_coverage: dict | None = None


def validated_numeric_coverage(value):
    """Validate local loss diagnostics; these do not prove trajectory coverage."""
    if (not isinstance(value, dict) or set(value) != {'schema', 'sampled', 'nonfinite', 'skipped'} or
            type(value['schema']) is not int or value['schema'] != 1 or
            any(type(value[k]) is not int or value[k] < 0 for k in ('sampled', 'nonfinite')) or
            value['nonfinite'] > value['sampled'] or not isinstance(value['skipped'], dict) or
            any(not isinstance(k, str) or not k or type(v) is not int or v < 1
                for k, v in value['skipped'].items())):
        return None
    return value


def static_observations(source: str) -> tuple[Observation, ...]:
    observations = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            if isinstance(value, ast.Constant) and isinstance(value.value, (int, float)) and not isinstance(value.value, bool):
                for target in targets:
                    if isinstance(target, ast.Name):
                        try:
                            sample = float(value.value)
                        except OverflowError:
                            continue
                        observations.append(Observation(target.id, (sample,), Provenance.STATIC,
                                                        node.lineno, role=infer_role(target.id)))
    return tuple(observations)


def infer_role(name: str) -> str:
    lowered = name.lower()
    if lowered in {'dt', 'timestep', 'time_step'}:
        return 'timestep'
    if lowered in {'t', 'time', 'times'}:
        return 'time'
    for role, keys in (
        ('position', ('position', 'positions', 'displacement', 'trajectory')),
        ('velocity', ('velocity', 'velocities', 'speed')),
        ('acceleration', ('acceleration', 'accelerations')),
        ('force', ('force', 'forces')),
        ('energy', ('energy', 'kinetic', 'potential')),
        ('momentum', ('momentum', 'momenta')),
        ('parameter', ('mass', 'gravity', 'radius', 'stiffness')),
    ):
        if any(key in lowered for key in keys):
            return role
    return 'unknown'


def observe_file(path: str | Path, timeout: float = 10, *, forward_env=(), trace_plan=None) -> ObservationRun:
    path = Path(path)
    observations = list(static_observations(path.read_text(encoding='utf-8')))
    raw = run_script(path, timeout, instrument=True, forward_env=forward_env, trace_plan=trace_plan)
    visible_lines = []
    explicit = None
    coverage_reports = []
    rejected_records = 0
    for line in raw.stdout.splitlines():
        if line.startswith(COVERAGE_PREFIX):
            try:
                coverage_reports.append(validated_numeric_coverage(json.loads(line[len(COVERAGE_PREFIX):])))
            except (ValueError, TypeError):
                coverage_reports.append(None)
        elif line.startswith(PROBE_PREFIX):
            try:
                for record in json.loads(line[len(PROBE_PREFIX):]):
                    values = record['values']
                    if (not isinstance(values, list) or len(values) > 4096 or
                            any(type(v) not in (int, float) for v in values)):
                        rejected_records += 1
                        continue
                    if values:
                        observations.append(Observation(record['name'], tuple(values), Provenance.INSTRUMENTED,
                                                        record.get('line'), record.get('scope'),
                                                        role=infer_role(record['name'])))
            except (ValueError, TypeError, KeyError):
                rejected_records += 1
        else:
            visible_lines.append(line)
            if line.startswith(EXPLICIT_PREFIX):
                try:
                    data = json.loads(line[len(EXPLICIT_PREFIX):])
                    if isinstance(data, dict):
                        explicit = data
                        units = data.get('units', {})
                        if not isinstance(units, dict):
                            units = {}
                        for name, value in data.items():
                            if isinstance(value, (int, float)) and not isinstance(value, bool):
                                observations.append(Observation(name, (float(value),), Provenance.EXPLICIT,
                                                                unit=units.get(name), role=infer_role(name)))
                            elif isinstance(value, list) and value and all(isinstance(x, (int, float)) for x in value):
                                observations.append(Observation(name, tuple(float(x) for x in value), Provenance.EXPLICIT,
                                                                unit=units.get(name), role=infer_role(name)))
                except (ValueError, TypeError, OverflowError):
                    pass
            match = STDOUT_NUMBER.match(line)
            if match:
                name = match.group(1).strip()
                observations.append(Observation(name, (float(match.group(2)),), Provenance.STDOUT,
                                                role=infer_role(name)))
    run = RunResult('\n'.join(visible_lines), raw.stderr, raw.exit_code, raw.runtime, raw.timed_out, raw.trace)
    coverage = coverage_reports[0] if len(coverage_reports) == 1 else None
    if coverage is not None and rejected_records:
        coverage['skipped']['parent_rejected_record'] = rejected_records
    return ObservationRun(run, tuple(observations), explicit, coverage)
