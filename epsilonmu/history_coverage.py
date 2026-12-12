"""Host proofs for bounded scalar append sinks; never execute simulation code."""

import ast
from dataclasses import dataclass, replace
from math import isfinite

from .helpers import expand_helpers, scalar_syntax
from .transition import Unsupported, apply_step, bindings, range_is_unshadowed, scalar
from .trace_validation import validated_trace
from .verification import CheckResult, EvidenceIdentity, Status, check_stability


@dataclass(frozen=True)
class HistoryObservation:
    values: tuple[int | float, ...]
    steps: tuple[int, ...]
    indices: tuple[int, ...]
    append_line: int
    identity: EvidenceIdentity


@dataclass(frozen=True)
class HistoryAlignment:
    """Correspondence between two verified histories, not a physical-law claim."""

    histories: tuple[HistoryObservation, HistoryObservation]


def same_number(a, b):
    return type(a) is type(b) and (a.hex() == b.hex() if type(a) is float else a == b)


def history_plans(tree):
    """Keep the independently derived values/schedule outside the child plan."""
    references = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Attribute)
        and n.attr in ("append", "extend")
        and isinstance(n.value, ast.Name)
    ]
    if not references:
        return ()
    names = tuple(dict.fromkeys(ref.value.id for ref in references))
    results = [
        dict(name=name, spec=None, events=[], reason="Unsupported history sink")
        for name in names
    ]
    try:
        loops = [
            n
            for n in ast.walk(tree)
            if isinstance(n, (ast.For, ast.While, ast.AsyncFor))
        ]
        if (
            len(loops) != 1
            or loops[0] not in tree.body
            or not isinstance(loops[0], ast.For)
        ):
            raise Unsupported("history requires one top-level range loop")
        loop = loops[0]
        count = len(references)
        appends = loop.body[-count:]
        if (
            not 1 <= count <= 2
            or len(names) != count
            or len(appends) != count
            or loop.orelse
            or any(
                not isinstance(append, ast.Expr)
                or not isinstance(append.value, ast.Call)
                or append.value.func is not ref
                or ref.attr != "append"
                or append.value.keywords
                or len(append.value.args) != 1
                or not isinstance(append.value.args[0], ast.Name)
                for append, ref in zip(appends, references)
            )
        ):
            raise Unsupported(
                "need one or two distinct unconditional final scalar appends"
            )
        components = tuple(append.value.args[0].id for append in appends)
        if len(set(components)) != count or set(components) & set(names):
            raise Unsupported("history components must be distinct scalar bindings")
        for result, component in zip(results, components):
            result["scope"] = (
                f"block:{loop.lineno}/history:{result['name']}/component:{component}"
            )
        if (
            not isinstance(loop.target, ast.Name)
            or loop.target.id in (*names, *components)
            or not range_is_unshadowed(tree)
            or not isinstance(loop.iter, ast.Call)
            or not isinstance(loop.iter.func, ast.Name)
            or loop.iter.func.id != "range"
            or loop.iter.keywords
            or not 1 <= len(loop.iter.args) <= 3
        ):
            raise Unsupported("history iterator binding is unresolved")
        previous = loop.lineno
        for stmt in loop.body:
            if stmt.lineno <= previous or stmt.end_lineno != stmt.lineno:
                raise Unsupported(
                    "history statements need distinct single-line trace boundaries"
                )
            previous = stmt.end_lineno
        # Sink references must consist only of its unique empty initialization
        # and this append receiver. No aliases or alternative mutation paths.
        for name, ref in zip(names, references):
            stores = [
                n
                for n in ast.walk(tree)
                if isinstance(n, ast.Name)
                and n.id == name
                and isinstance(n.ctx, (ast.Store, ast.Del))
            ]
            loads = [
                n
                for n in ast.walk(tree)
                if isinstance(n, ast.Name)
                and n.id == name
                and isinstance(n.ctx, ast.Load)
            ]
            if len(stores) != 1 or loads != [ref.value]:
                raise Unsupported("history is aliased, rebound or otherwise referenced")
        view = expand_helpers(tree)
        body = view.body[tree.body.index(loop)].body
        values, logs = {}, set()
        for stmt in view.body[: tree.body.index(loop)]:
            if isinstance(stmt, ast.FunctionDef) and getattr(
                stmt, "_resolved_helper", False
            ):
                continue
            if (
                isinstance(stmt, ast.Pass)
                or isinstance(stmt, ast.Expr)
                and isinstance(stmt.value, ast.Constant)
            ):
                continue
            if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
                raise Unsupported("history initializer has unresolved effects")
            if isinstance(stmt.value, ast.List) and not stmt.value.elts:
                if (
                    not isinstance(stmt.targets[0], ast.Name)
                    or stmt.targets[0].id not in names
                    or stmt.targets[0].id in logs
                ):
                    raise Unsupported("unresolved or ambiguous history containers")
                logs.add(stmt.targets[0].id)
                continue
            if not scalar_syntax(stmt.value):
                raise Unsupported("history initializer is not closed scalar arithmetic")
            old = values.copy()
            for target, rhs in bindings(stmt.targets[0], stmt.value):
                values[target] = scalar(rhs, old, concrete=True)
        if logs != set(names):
            raise Unsupported("history is not initialized as a built-in empty list")
        if any(
            not isinstance(s, ast.Pass)
            and not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
            for s in view.body[tree.body.index(loop) + 1 :]
        ):
            raise Unsupported("effects after the history loop are unsupported")
        if any(
            not isinstance(s, (ast.Assign, ast.AugAssign, ast.Pass))
            for s in body[:-count]
        ):
            raise Unsupported(
                "history step has conditional, skipped or unsupported effects"
            )
        for component in components:
            if not any(
                isinstance(n, ast.Name)
                and n.id == component
                and isinstance(n.ctx, ast.Store)
                for s in body[:-count]
                for n in ast.walk(s)
            ):
                raise Unsupported(
                    "append is not associated with an updated scalar state"
                )
        args = []
        for arg in loop.iter.args:
            if not (isinstance(arg, ast.Constant) and type(arg.value) is int):
                raise Unsupported("history range bounds must be literal integers")
            args.append(arg.value)
        indices = range(*args)
        if (
            not 1 <= len(indices) <= 256
            or len(indices) * sum(1 for _ in ast.walk(view)) > 250000
        ):
            raise Unsupported("empty history or bounded replay limit exceeded")
        schedules = [[] for _ in results]
        for step, index in enumerate(indices, 1):
            values[loop.target.id] = index
            apply_step(
                body[:-count], values, logs, components[0], "", "", concrete=True
            )
            for result, component, append, events in zip(
                results, components, appends, schedules
            ):
                value = values.get(component)
                if type(value) not in (int, float) or not isfinite(float(value)):
                    raise Unsupported("history value is nonfinite or unrepresentable")
                events.append(
                    dict(
                        scope=result["scope"],
                        component=component,
                        invocation=1,
                        step=step,
                        index=index,
                        line=append.lineno,
                        value=value,
                    )
                )
        for result, component, append, events in zip(
            results, components, appends, schedules
        ):
            result.update(
                spec=dict(
                    scope=result["scope"],
                    name=result["name"],
                    component=component,
                    header=loop.lineno,
                    line=append.lineno,
                    index=loop.target.id,
                ),
                events=events,
                reason="Independent scalar append schedule established",
            )
    except (
        Unsupported,
        ArithmeticError,
        ValueError,
        TypeError,
        RecursionError,
    ) as error:
        for result in results:
            result["reason"] = str(error)
    return tuple(results)


def events_match(events, expected):
    """Exact ordered agreement, including native numeric representation."""
    return (
        isinstance(events, list)
        and len(events) == len(expected)
        and all(
            isinstance(actual, dict)
            and set(actual) == set(wanted)
            and all(
                type(actual[k]) is type(v) and actual[k] == v
                for k, v in wanted.items()
                if k != "value"
            )
            and same_number(actual["value"], wanted["value"])
            for actual, wanted in zip(events, expected)
        )
    )


def verified_histories(contracts, trace, plan):
    """Check the complete interleaved stream before certifying individual sinks."""
    valid = validated_trace(plan, trace)
    if contracts and all(c["spec"] for c in contracts):
        # The sole host producer replays one shared range for every sink, so
        # schedules have equal length and are interleaved in append source order.
        expected = [
            event for step in zip(*(c["events"] for c in contracts)) for event in step
        ]
        if valid is None or not events_match(valid.get("history_events"), expected):
            valid = None
    else:
        valid = None
    checks, histories = [], []
    for contract in contracts:
        observed = None
        if valid is not None:
            # Extraction is safe only after full-stream identity and order agreement.
            observed = dict(
                valid,
                history_events=[
                    e
                    for e in valid["history_events"]
                    if e["scope"] == contract["scope"]
                ],
            )
        check, records = verified_history(contract, observed, plan)
        checks.append(check)
        histories.extend(records)
    alignment = None
    if len(histories) == 2:
        left, right = histories
        if (
            left.identity != right.identity
            and left.identity.run_id == right.identity.run_id == plan["run_id"]
            and left.identity.invocation == right.identity.invocation
            and contracts[0]["spec"]["header"] == contracts[1]["spec"]["header"]
            and left.steps == right.steps
            and left.indices == right.indices
        ):
            alignment = HistoryAlignment((left, right))
    return tuple(checks), tuple(histories), alignment


def verified_history(contract, trace, plan):
    """Certify original runtime append events, not counts or static predictions alone."""
    if contract is None:
        return None, ()
    scope = contract.get("scope", f"history:{contract['name']}/unresolved")
    identity = EvidenceIdentity(
        "stability",
        "history_samples",
        "history_trace",
        "finite_samples",
        scope,
        "unavailable",
    )
    unknown = CheckResult(
        f"finite history: {contract['name']}",
        Status.UNKNOWN,
        "Complete append history is unknown: " + contract["reason"],
        identity=identity,
    )
    if not contract["spec"] or validated_trace(plan, trace) is None:
        return unknown, ()
    events = trace.get("history_events")
    if (
        trace.get("schema") != 1
        or trace.get("complete") is not True
        or trace.get("run_id") != plan["run_id"]
        or trace.get("source_digest") != plan["digest"]
        or not events_match(events, contract["events"])
    ):
        return replace(
            unknown,
            reason="Complete append history is unknown: missing or mismatched execution trace",
        ), ()
    identity = replace(
        identity,
        execution="observed_history_sink",
        measurement_available=True,
        invocation=1,
        block_execution="EXECUTED",
        run_id=plan["run_id"],
        scope=scope + "/invocation:1",
        execution_coverage="source_schedule_and_values",
    )
    observation = HistoryObservation(
        tuple(e["value"] for e in events),
        tuple(e["step"] for e in events),
        tuple(e["index"] for e in events),
        contract["spec"]["line"],
        identity,
    )
    check = replace(
        check_stability(observation.values),
        name=unknown.name,
        identity=identity,
        reason="All samples in this execution-backed append history are finite; "
        "this does not establish whole-trajectory finiteness",
    )
    return check, (observation,)
