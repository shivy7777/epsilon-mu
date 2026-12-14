"""Two complete histories need an ordered, execution-backed pairing proof."""

from dataclasses import asdict, replace

import pytest

from epsilonmu.pipeline import verify_file
from epsilonmu.reporting import scientific_report


SOURCE = """positions = []
velocities = []
x = 0
v = 1.0
for i in range(3, 11, 2):
    x = x + 2
    v = v * 0.5
    positions.append(x)
    velocities.append(v)
"""


def run(tmp_path, source=SOURCE):
    path = tmp_path / "dual.py"
    path.write_text(source)
    return verify_file(path)


def checks(report):
    return [c for c in report.checks if c.name.startswith("finite history:")]


def test_two_exact_histories_have_separate_identities_and_alignment(tmp_path):
    report = run(tmp_path)
    assert len(report.histories) == 2
    left, right = report.histories
    assert left.values == (2, 4, 6, 8)
    assert right.values == (0.5, 0.25, 0.125, 0.0625)
    assert all(type(v) is int for v in left.values)
    assert all(type(v) is float for v in right.values)
    assert left.steps == right.steps == (1, 2, 3, 4)
    assert left.indices == right.indices == (3, 5, 7, 9)
    assert left.append_line == 8 and right.append_line == 9
    assert left.identity != right.identity
    assert "/history:positions/component:x/" in left.identity.scope
    assert "/history:velocities/component:v/" in right.identity.scope
    assert left.identity.run_id == right.identity.run_id == report.run_id
    assert left.identity.invocation == right.identity.invocation == 1
    assert all(c.status.value == "PASS" for c in checks(report))
    assert tuple(c.identity for c in checks(report)) == (left.identity, right.identity)
    assert report.history_alignment.histories == (left, right)
    events = report.run.trace["history_events"]
    assert [(e["component"], e["step"]) for e in events] == [
        (component, step) for step in range(1, 5) for component in ("x", "v")
    ]
    assert report.outcome.value == "INCONCLUSIVE"


@pytest.mark.parametrize("count", [1, 129, 256])
def test_each_sink_retains_its_full_iteration_budget(tmp_path, count):
    report = run(tmp_path, SOURCE.replace("range(3, 11, 2)", f"range({count})"))
    assert len(report.histories) == 2
    assert all(len(h.values) == count for h in report.histories)
    assert len(report.run.trace["history_events"]) == 2 * count
    assert report.history_alignment.histories == report.histories


def test_helpers_execute_original_calls_before_both_appends(tmp_path):
    source = """def step(x, v, h):
    v = v * 0.5
    x = x + v * h
    return x, v
positions = []
velocities = []
x = 0.0
v = 1.0
h = 0.5
for i in range(3):
    x, v = step(x, v, h)
    positions.append(x)
    velocities.append(v)
"""
    report = run(tmp_path, source)
    assert len(report.histories) == 2
    assert report.histories[0].values == (0.25, 0.375, 0.4375)
    assert report.histories[1].values == (0.5, 0.25, 0.125)
    assert report.history_alignment.histories == report.histories


@pytest.mark.parametrize(
    "mutation",
    [
        "missing-one",
        "empty-second",
        "component",
        "invocation",
        "scope",
        "line",
        "step",
        "index",
        "value",
        "type",
        "reorder-second",
        "cross-order",
        "duplicate",
        "unexpected",
        "run",
        "source",
        "boolean-schema",
        "failed-run",
    ],
)
def test_incomplete_or_misassociated_pair_abstains(tmp_path, monkeypatch, mutation):
    from epsilonmu import pipeline

    # Establish that the original execution is within the supported subset.
    assert len(run(tmp_path).histories) == 2
    observe = pipeline.observe_file

    def altered(*args, **kwargs):
        data = observe(*args, **kwargs)
        trace = dict(data.run.trace)
        events = [dict(e) for e in trace["history_events"]]
        if mutation == "missing-one":
            del events[3]
        elif mutation == "empty-second":
            events = events[::2]
        elif mutation == "reorder-second":
            events[1], events[3] = events[3], events[1]
        elif mutation == "cross-order":
            events[0], events[1] = events[1], events[0]
        elif mutation == "duplicate":
            events.insert(2, dict(events[1]))
        elif mutation == "unexpected":
            events.append(dict(events[-1], scope="other"))
        elif mutation in ("run", "source", "boolean-schema"):
            key, value = {
                "run": ("run_id", "other"),
                "source": ("source_digest", "other"),
                "boolean-schema": ("schema", True),
            }[mutation]
            trace[key] = value
        elif mutation != "failed-run":
            key, value = {
                "component": ("component", "x"),
                "invocation": ("invocation", 2),
                "scope": ("scope", events[0]["scope"]),
                "line": ("line", 8),
                "step": ("step", 2),
                "index": ("index", 5),
                "value": ("value", 123.0),
                "type": ("value", 0),
            }[mutation]
            events[1][key] = value
        trace["history_events"] = events
        changed = replace(data.run, trace=trace)
        if mutation == "failed-run":
            changed = replace(changed, exit_code=1)
        return replace(data, run=changed)

    monkeypatch.setattr(pipeline, "observe_file", altered)
    report = run(tmp_path)
    assert checks(report) and all(c.status.value == "UNKNOWN" for c in checks(report))
    assert not report.histories
    assert report.history_alignment is None
    assert report.outcome.value == (
        "FAILED" if mutation == "failed-run" else "INCONCLUSIVE"
    )


def test_equal_values_cannot_replace_sink_identity(tmp_path, monkeypatch):
    from epsilonmu import pipeline

    source = SOURCE.replace("v = 1.0", "v = 0").replace("v = v * 0.5", "v = v + 2")
    assert len(run(tmp_path, source).histories) == 2
    observe = pipeline.observe_file

    def altered(*args, **kwargs):
        data = observe(*args, **kwargs)
        events = [dict(e) for e in data.run.trace["history_events"]]
        for key in ("scope", "component"):
            events[0][key], events[1][key] = events[1][key], events[0][key]
        return replace(
            data,
            run=replace(data.run, trace=dict(data.run.trace, history_events=events)),
        )

    monkeypatch.setattr(pipeline, "observe_file", altered)
    report = run(tmp_path, source)
    assert not report.histories
    assert report.history_alignment is None


@pytest.mark.parametrize(
    "source",
    [
        SOURCE.replace(
            "    velocities.append(v)", "    if i > 3:\n        velocities.append(v)"
        ),
        SOURCE.replace("velocities = []", "velocities = []\nalias = velocities"),
        SOURCE.replace(
            "    velocities.append(v)", "    velocities = []\n    velocities.append(v)"
        ),
        SOURCE.replace("    velocities.append(v)", "    positions.append(v)"),
        SOURCE.replace("velocities = []", "velocities = []\nthird = []").replace(
            "    velocities.append(v)", "    velocities.append(v)\n    third.append(v)"
        ),
        SOURCE.replace(
            "    velocities.append(v)", "    v += 1\n    velocities.append(v)"
        ),
        SOURCE.replace(
            "    velocities.append(v)",
            "for j in range(3, 11, 2):\n    velocities.append(v)",
        ),
        SOURCE.replace("    velocities.append(v)", "    velocities.append(x)"),
        SOURCE.replace("    v = v * 0.5\n", ""),
        SOURCE.replace(
            "    positions.append(x)\n    velocities.append(v)",
            "    positions.append(x); velocities.append(v)",
        ),
    ],
    ids=[
        "conditional",
        "alias",
        "rebound",
        "same-container",
        "third-sink",
        "interleaved-update",
        "two-loops",
        "same-component",
        "unchanged-component",
        "same-line",
    ],
)
def test_unsupported_dual_sources_do_not_invent_alignment(tmp_path, source):
    report = run(tmp_path, source)
    assert not report.histories
    assert getattr(report, "history_alignment", None) is None
    assert all(c.status.value == "UNKNOWN" for c in checks(report))


def test_nonfinite_second_sink_preserves_witness_without_alignment(tmp_path):
    report = run(tmp_path, SOURCE.replace("v = v * 0.5", "v = 1e309"))
    assert not report.histories
    assert getattr(report, "history_alignment", None) is None
    assert (
        next(c for c in report.checks if c.name == "finite states").status.value
        == "FAIL"
    )


@pytest.mark.parametrize(
    "representation", ["float-for-int", "bool-for-int", "signed-zero"]
)
def test_equal_numeric_values_cannot_hide_representation_loss(
    tmp_path, monkeypatch, representation
):
    from epsilonmu import pipeline

    source = SOURCE
    if representation == "bool-for-int":
        source = source.replace("x = x + 2", "x = x + 1")
    if representation == "signed-zero":
        source = source.replace("v = 1.0", "v = -0.0").replace(
            "v = v * 0.5", "v = v * 1"
        )
    original = run(tmp_path, source)
    assert len(original.histories) == 2
    if representation == "signed-zero":
        assert all(v.hex() == "-0x0.0p+0" for v in original.histories[1].values)
    observe = pipeline.observe_file

    def altered(*args, **kwargs):
        data = observe(*args, **kwargs)
        events = [dict(e) for e in data.run.trace["history_events"]]
        if representation == "signed-zero":
            events[1]["value"] = 0.0
        else:
            events[0]["value"] = True if representation == "bool-for-int" else 2.0
        return replace(
            data,
            run=replace(data.run, trace=dict(data.run.trace, history_events=events)),
        )

    monkeypatch.setattr(pipeline, "observe_file", altered)
    report = run(tmp_path, source)
    assert not report.histories
    assert report.history_alignment is None
    assert all(c.status.value == "UNKNOWN" for c in checks(report))


def test_unrepresentable_finite_integer_is_not_a_nonfinite_witness(tmp_path):
    report = run(tmp_path, SOURCE.replace("v = v * 0.5", "v = 10**400"))
    assert report.run.exit_code == 0
    assert not report.histories and report.history_alignment is None
    assert all(c.status.value == "UNKNOWN" for c in checks(report))
    assert (
        next(c for c in report.checks if c.name == "finite states").status.value
        == "UNKNOWN"
    )


def test_native_float_cancellation_differs_from_exact_integer_history(tmp_path):
    source = SOURCE.replace(
        "x = x + 2", "x = (10000000000000000 + 1) - 10000000000000000"
    )
    source = source.replace("v = v * 0.5", "v = (1e16 + 1) - 1e16")
    report = run(tmp_path, source)
    assert len(report.histories) == 2
    assert report.histories[0].values == (1,) * 4
    assert report.histories[1].values == (0.0,) * 4
    assert all(type(v) is int for v in report.histories[0].values)
    assert all(type(v) is float for v in report.histories[1].values)
    assert report.history_alignment.histories == report.histories


@pytest.mark.parametrize("events", [None, {}, [None]])
def test_malformed_event_stream_abstains(tmp_path, monkeypatch, events):
    from epsilonmu import pipeline

    observe = pipeline.observe_file

    def altered(*args, **kwargs):
        data = observe(*args, **kwargs)
        return replace(
            data,
            run=replace(data.run, trace=dict(data.run.trace, history_events=events)),
        )

    monkeypatch.setattr(pipeline, "observe_file", altered)
    report = run(tmp_path)
    assert not report.histories and report.history_alignment is None
    assert all(c.status.value == "UNKNOWN" for c in checks(report))


@pytest.mark.parametrize("complete", [False, True])
def test_reporting_cannot_turn_history_alignment_into_law_verification(
    tmp_path, monkeypatch, complete
):
    from epsilonmu import pipeline

    if not complete:
        observe = pipeline.observe_file

        def altered(*args, **kwargs):
            data = observe(*args, **kwargs)
            return replace(
                data,
                run=replace(
                    data.run,
                    trace=dict(
                        data.run.trace,
                        history_events=data.run.trace["history_events"][::2],
                    ),
                ),
            )

        monkeypatch.setattr(pipeline, "observe_file", altered)
    report = run(tmp_path)
    finding = checks(report)[0]
    state = dict(
        run_id=report.run_id,
        overall=report.outcome.value,
        calls=[],
        hypotheses=[],
        findings=[
            dict(
                id="H1",
                check=finding.name,
                status="PASS",
                reason=finding.reason,
                metrics=finding.metrics,
                identity=asdict(finding.identity),
            )
        ],
    )
    proposal = dict(
        defects=[
            dict(
                predicate="energy_exceeds_tolerance",
                scope=finding.identity.scope,
                evidence_ids=["H1"],
                supporting_ids=["H1"],
                contradicting_ids=[],
            )
        ]
    )
    result = scientific_report(state, proposal)
    assert (
        result["assertion_assessments"][0]["classification"]
        == "unsupported_suspected_defect"
    )
    assert result["verdict"] == "INCONCLUSIVE"
    assert not result["confirmed_failures"]


def test_append_source_order_is_preserved_when_sinks_are_reversed(tmp_path):
    source = SOURCE.replace(
        "    positions.append(x)\n    velocities.append(v)",
        "    velocities.append(v)\n    positions.append(x)",
    )
    report = run(tmp_path, source)
    assert len(report.histories) == 2
    assert report.histories[0].values == (0.5, 0.25, 0.125, 0.0625)
    assert report.histories[1].values == (2, 4, 6, 8)
    assert report.history_alignment.histories == report.histories
