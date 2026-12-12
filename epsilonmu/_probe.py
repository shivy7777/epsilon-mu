"""Child-process tracer for a copied standalone script. Internal entry point."""

from _looptrace import LoopTrace
import json
import runpy
import sys
import threading
from math import isfinite
from pathlib import Path
from types import BuiltinFunctionType, FunctionType, ModuleType

PREFIX = 'EPSILONMU_INSTRUMENTED:'
COVERAGE_PREFIX = 'EPSILONMU_OBSERVATION_COVERAGE:'
target = str(Path(sys.argv[1]).resolve())
plan = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv) > 2 else None
trace_output = Path(sys.argv[3]) if plan else None
del sys.argv[2:]
loops = LoopTrace(plan['specs'], plan.get('histories', ())) if plan else None
records: dict[tuple[str, str], dict] = {}
events = 0
# Observer-local sampling diagnostics, not independent execution coverage.
coverage = dict(schema=1, sampled=0, nonfinite=0, skipped={})


def skipped(reason):
    counts = coverage['skipped']
    counts[reason] = counts.get(reason, 0) + 1


def numbers(value, *, final=False):
    if value is None or isinstance(value, (bool, str, bytes, range, ModuleType,
                                          FunctionType, BuiltinFunctionType, type)):
        return None
    # Bound repeated container inspection without suppressing the pre-existing
    # bounded final snapshots used by recovered-series checks. Reaching this
    # budget invalidates any positive finiteness conclusion for the observations.
    if not final and coverage['sampled'] >= 100000:
        skipped('inspection_limit')
        return None
    if type(value) in (int, float):
        try:
            converted = float(value)
        except (OverflowError, ValueError, TypeError):
            # An unrepresentable finite integer is not an observed infinity.
            skipped('conversion_error')
            return None
        coverage['sampled'] += 1
        coverage['nonfinite'] += int(not isfinite(converted))
        return [converted]
    if type(value).__module__.startswith('numpy') and hasattr(value, 'tolist'):
        try:
            if getattr(value, 'size', 0) > 4096:
                skipped('sequence_limit')
                return None
            converted = value.tolist()
        except (ValueError, TypeError, OverflowError):
            skipped('conversion_error')
            return None
        if type(converted) in (int, float, bool, list, tuple):
            return numbers(converted, final=final)
    if isinstance(value, (list, tuple)):
        if len(value) > 4096:
            skipped('sequence_limit')
            return None
        result = []
        complete = True
        for item in value:
            if type(item) not in (int, float):
                skipped('unsupported_type')
                complete = False
                continue
            sample = numbers(item, final=final)
            if sample is None:
                complete = False
            else:
                result.extend(sample)
        # Still examine later elements after a conversion failure: an actual
        # nonfinite witness must survive an unrelated unrepresentable integer.
        return result if complete else None
    skipped('unsupported_type')
    return None


def capture(mapping, scope, line, final=False):
    for name, value in list(mapping.items()):
        if name.startswith('__'):
            continue
        # Inspect supported containers at line boundaries too, so an overwritten
        # or mutated nonfinite value is not hidden by the final snapshot.
        sequence = numbers(value, final=final)
        if sequence is None or not sequence:
            continue
        key = (scope, name)
        if key not in records and len(records) >= 128:
            skipped('record_limit')
            continue
        record = records.setdefault(key, {'name': name, 'scope': scope, 'line': line, 'values': []})
        current = record['values']
        if len(sequence) == 1:
            if not current or current[-1] != sequence[0]:
                if len(current) < 512:
                    current.append(sequence[0])
                else:
                    skipped('sample_limit')
        elif final:
            record['values'] = sequence


def trace(frame, event, arg):
    global events
    if frame.f_code.co_filename != target:
        return None
    events += 1
    if loops:
        if events > 100000:
            loops.complete = False
        loops.observe(frame, event)
    if events > 100000:
        coverage['skipped']['event_limit'] = 1
        return None
    if event == 'line':
        capture(frame.f_locals, frame.f_code.co_name, frame.f_lineno)
    elif event == 'return':
        capture(frame.f_locals, frame.f_code.co_name, frame.f_lineno, final=True)
    return trace


def worker_trace(frame, event, arg):
    if frame.f_code.co_filename == target:
        skipped('thread_execution')
        if loops:
            loops.complete = False
    return None


threading.settrace(worker_trace)
sys.settrace(trace)
try:
    namespace = runpy.run_path(target, run_name='__main__')
    capture(namespace, '<module>', 0, final=True)
finally:
    if sys.gettrace() is not trace:
        skipped('tracer_changed')
    # This is observer-local completeness only. The host must independently
    # justify execution coverage before drawing complete-trajectory conclusions.
    if loops and loops.complete and not loops.frames and sys.gettrace() is trace:
        payload = dict(schema=1, complete=True, run_id=plan['run_id'],
            source_digest=plan['digest'], coverage=loops.coverage, rows=list(loops.rows.values()))
        if plan.get('histories'):
            payload['history_events'] = loops.history_events
        trace_output.write_text(json.dumps(payload))
    sys.settrace(None)
    print(PREFIX + json.dumps(list(records.values())))
    print(COVERAGE_PREFIX + json.dumps(coverage))
