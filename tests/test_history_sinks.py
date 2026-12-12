"""Execution-backed scalar history coverage, independent of child counts."""

from dataclasses import asdict, replace

import pytest

from epsilonmu.pipeline import verify_file
from epsilonmu.reporting import scientific_report


SOURCE = """history = []
x = 0.0
v = 0.5
dt = 0.125
for i in range(4):
    x = x + v * dt
    history.append(x)
"""


def run(tmp_path, source=SOURCE):
    path = tmp_path / "history.py"
    path.write_text(source)
    return verify_file(path)


def history_check(report):
    return next(c for c in report.checks if c.name.startswith("finite history:"))


def test_plain_history_binds_original_source_values_and_steps(tmp_path):
    report = run(tmp_path)
    check = history_check(report)
    assert check.status.value == "PASS"
    assert len(report.histories) == 1
    history = report.histories[0]
    assert history.values == (0.0625, 0.125, 0.1875, 0.25)
    assert history.steps == (1, 2, 3, 4)
    assert history.indices == (0, 1, 2, 3)
    assert history.identity.run_id == report.run_id
    assert history.identity == check.identity
    assert history.identity.invocation == 1
    assert history.identity.execution_coverage == "source_schedule_and_values"
    assert "/component:x/" in history.identity.scope
    assert history.append_line == 7
    assert report.outcome.value == "INCONCLUSIVE"


def test_repeated_equal_values_and_integer_type_are_not_deduplicated(tmp_path):
    report = run(
        tmp_path,
        SOURCE.replace("x = 0.0", "x = 2").replace("x = x + v * dt", "x = x + 0"),
    )
    assert history_check(report).status.value == "PASS"
    assert report.histories[0].values == (2, 2, 2, 2)
    assert all(type(v) is int for v in report.histories[0].values)


def test_actual_range_indices_and_append_after_state_update(tmp_path):
    report = run(tmp_path, SOURCE.replace("range(4)", "range(3, 11, 2)"))
    assert report.histories[0].indices == (3, 5, 7, 9)
    assert report.histories[0].values[-1] == 0.25


def test_helper_expansion_never_replaces_actual_append_events(tmp_path):
    source = """"harmonic oscillator"
def step(q, u, h):
    u = u - q*h
    q = q + u*h
    return q, u
history = []
q, u = 1., 0.
h = .125
for i in range(4):
    q, u = step(q, u, h)
    history.append(q)
"""
    report = run(tmp_path, source)
    q, u = 1.0, 0.0
    expected = []
    for _ in range(4):
        u = u - q * 0.125
        q = q + u * 0.125
        expected.append(q)
    assert history_check(report).status.value == "PASS"
    assert report.histories[0].values == tuple(expected)
    assert report.histories[0].identity.invocation == 1
    assert len(report.run.trace["history_events"]) == 4
    # The existing direction schedule remains separately constrained.
    assert all(
        c.status.value == "UNKNOWN"
        for c in report.checks
        if c.name == "restoring acceleration sign"
    )


@pytest.mark.parametrize(
    "source",
    [
        SOURCE.replace(
            "    history.append(x)", "    if i > 0:\n        history.append(x)"
        ),
        SOURCE.replace(
            "    history.append(x)", "    if False:\n        history.append(x)"
        ),
        SOURCE.replace("history = []", "history = []\nother = []").replace(
            "    history.append(x)", "    history.append(x)\n    other.append(x)"
        ),
        SOURCE.replace("history = []", "history = []\nalias = history"),
        SOURCE.replace("history = []", "history = []\nappend = history.append").replace(
            "history.append(x)", "append(x)"
        ),
        SOURCE.replace(
            "    history.append(x)", "    history = []\n    history.append(x)"
        ),
        SOURCE.replace(
            "    history.append(x)", "    history.clear()\n    history.append(x)"
        ),
        SOURCE.replace(
            "    history.append(x)", "    history.append(x)\n    history[0] = x"
        ),
        SOURCE.replace(
            "    history.append(x)", "    for j in range(1):\n        history.append(x)"
        ),
        SOURCE.replace("range(4)", "range(int(4))"),
        SOURCE.replace("history.append(x)", "history.extend([x])"),
        SOURCE.replace("history.append(x)", "history.append(x + 1)"),
        SOURCE.replace("    history.append(x)", "    history.append(x); x += 1"),
        SOURCE.replace(
            "    x = x + v * dt\n    history.append(x)",
            "    history.append(x)\n    x = x + v * dt",
        ),
        SOURCE.replace(
            "    history.append(x)", "    if i == 2: break\n    history.append(x)"
        ),
        "import math\n" + SOURCE,
    ],
    ids=[
        "conditional",
        "skipped",
        "multiple-sinks",
        "container-alias",
        "method-alias",
        "rebound",
        "clear",
        "subscript-write",
        "nested-loop",
        "unknown-range",
        "extend",
        "expression",
        "same-line",
        "pre-update",
        "early-break",
        "unknown-module",
    ],
)
def test_unsupported_history_does_not_certify(tmp_path, source):
    report = run(tmp_path, source)
    assert history_check(report).status.value == "UNKNOWN"
    assert not report.histories


@pytest.mark.parametrize(
    "loss",
    [
        "missing",
        "empty",
        "partial",
        "wrong-run",
        "wrong-source",
        "wrong-component",
        "wrong-invocation",
        "wrong-step",
        "wrong-value",
        "wrong-type",
    ],
)
def test_coherent_or_misassociated_trace_cannot_prove_history(
    tmp_path, monkeypatch, loss
):
    from epsilonmu import pipeline

    observe = pipeline.observe_file

    def altered(*args, **kwargs):
        data = observe(*args, **kwargs)
        trace = data.run.trace
        if loss == "missing":
            return replace(data, run=replace(data.run, trace=None))
        events = [dict(e) for e in trace["history_events"]]
        if loss == "empty":
            events = []
        elif loss == "partial":
            events = events[:2]
        elif loss in ("wrong-run", "wrong-source"):
            trace = dict(
                trace,
                **{"run_id" if loss == "wrong-run" else "source_digest": "another"},
            )
        else:
            key, value = {
                "wrong-component": ("component", "other"),
                "wrong-invocation": ("invocation", 2),
                "wrong-step": ("step", 2),
                "wrong-value": ("value", 9.0),
                "wrong-type": ("value", 0),
            }[loss]
            events[0][key] = value
        return replace(
            data, run=replace(data.run, trace=dict(trace, history_events=events))
        )

    monkeypatch.setattr(pipeline, "observe_file", altered)
    report = run(tmp_path)
    check = history_check(report)
    assert check.status.value == "UNKNOWN"
    assert not check.identity.measurement_available
    assert not report.histories
    finding = dict(
        id="H1",
        check=check.name,
        status="PASS",
        reason=check.reason,
        metrics=check.metrics,
        identity=asdict(check.identity),
    )
    claim = dict(
        predicate="nonfinite_samples",
        scope=check.identity.scope,
        evidence_ids=["H1"],
        supporting_ids=["H1"],
        contradicting_ids=[],
    )
    state = dict(
        run_id=report.run_id,
        overall=report.outcome.value,
        findings=[finding],
        calls=[],
        hypotheses=[],
    )
    result = scientific_report(state, dict(defects=[claim]))
    assert (
        result["assertion_assessments"][0]["classification"]
        == "unsupported_suspected_defect"
    )


@pytest.mark.parametrize(
    "source",
    [
        SOURCE.replace("range(4)", "range(0)"),
        SOURCE.replace("range(4)", "range(257)"),
        SOURCE.replace("x = x + v * dt", "x = 10**400"),
    ],
)
def test_empty_over_budget_or_unrepresentable_histories_abstain(tmp_path, source):
    report = run(tmp_path, source)
    assert report.run.exit_code == 0
    assert history_check(report).status.value == "UNKNOWN"
    assert not report.histories


def test_actual_nonfinite_observation_remains_fail(tmp_path):
    report = run(tmp_path, SOURCE.replace("x = x + v * dt", "x = 1e309"))
    assert (
        next(c for c in report.checks if c.name == "finite states").status.value
        == "FAIL"
    )
    assert history_check(report).status.value == "UNKNOWN"


@pytest.mark.parametrize("mutation", ["boolean-schema", "failed-run"])
def test_history_requires_valid_envelope_and_successful_run(
    tmp_path, monkeypatch, mutation
):
    from epsilonmu import pipeline

    observe = pipeline.observe_file

    def altered(*args, **kwargs):
        data = observe(*args, **kwargs)
        changed = (
            replace(data.run, trace=dict(data.run.trace, schema=True))
            if mutation == "boolean-schema"
            else replace(data.run, exit_code=1)
        )
        return replace(data, run=changed)

    monkeypatch.setattr(pipeline, "observe_file", altered)
    report = run(tmp_path)
    assert history_check(report).status.value == "UNKNOWN"
    assert not report.histories


@pytest.mark.parametrize("integer", [False, True])
def test_history_native_arithmetic_and_exact_integers(tmp_path, integer):
    # Binary-float cancellation yields 0.0; exact integers yield 1.
    literal = "10000000000000000" if integer else "1e16"
    source = SOURCE.replace("x = x + v * dt", f"x = ({literal} + 1) - {literal}")
    history = run(tmp_path, source).histories[0]
    assert history.values == ((1,) * 4 if integer else (0.0,) * 4)
    assert all(type(v) is (int if integer else float) for v in history.values)


@pytest.mark.parametrize(
    "mutation", ["integer-type", "signed-zero", "order", "line", "index", "scope"]
)
def test_equal_values_do_not_hide_event_representation_or_identity_loss(
    tmp_path, monkeypatch, mutation
):
    from epsilonmu import pipeline

    observe = pipeline.observe_file
    source = SOURCE.replace(
        "x = 0.0", "x = -0.0" if mutation == "signed-zero" else "x = 2"
    )
    source = source.replace("x = x + v * dt", "x = x * 1")

    def altered(*args, **kwargs):
        data = observe(*args, **kwargs)
        events = [dict(e) for e in data.run.trace["history_events"]]
        if mutation == "integer-type":
            events[0]["value"] = 2.0
        elif mutation == "signed-zero":
            events[0]["value"] = 0.0
        elif mutation == "order":
            events.reverse()
        else:
            key, value = {
                "line": ("line", 99),
                "index": ("index", 1),
                "scope": ("scope", "other"),
            }[mutation]
            events[0][key] = value
        return replace(
            data,
            run=replace(data.run, trace=dict(data.run.trace, history_events=events)),
        )

    original = run(tmp_path, source).histories[0]
    if mutation == "signed-zero":
        assert all(v.hex() == "-0x0.0p+0" for v in original.values)
    monkeypatch.setattr(pipeline, "observe_file", altered)
    report = run(tmp_path, source)
    assert history_check(report).status.value == "UNKNOWN"
    assert not report.histories
