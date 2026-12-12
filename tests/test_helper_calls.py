"""Bounded direct helper calls preserve arithmetic, duration and evidence scope."""

import ast
from dataclasses import replace

import pytest

from epsilonmu.agent import _modified_source, investigate_timestep
from epsilonmu.analysis import inspect_source
from epsilonmu.pipeline import verify_file
from epsilonmu.trace_coverage import expected_coverage
from epsilonmu.pipeline import transition_plan


def simulation(sign="-"):
    return f""""harmonic oscillator"
def advance(position, speed, step):
    speed = speed {sign} position * step
    position = position + speed * step
    return position, speed
q, u = 1.0, 0.0
h = 0.125
for i in range(4):
    q, u = advance(q, u, h)
"""


def restoring(report):
    return [
        c
        for c in report.checks
        if c.name == "restoring acceleration sign"
        and c.identity.scope.startswith("block:")
    ]


@pytest.mark.parametrize("sign,status", [("-", "PASS"), ("+", "FAIL")])
def test_resolved_helper_has_execution_backed_complete_transition(
    tmp_path, sign, status
):
    path = tmp_path / "helper.py"
    path.write_text(simulation(sign))
    report = verify_file(path)
    checks = restoring(report)
    assert len(checks) == 1
    assert checks[0].status.value == status
    assert checks[0].identity.execution_coverage == "source_schedule"
    assert checks[0].identity.run_id == report.run_id
    assert checks[0].identity.invocation == 1
    assert checks[0].identity.block_execution == "EXECUTED"
    assert "4 observed steps" in checks[0].reason


def test_helper_parameters_and_temporaries_do_not_leak(tmp_path):
    source = simulation().replace("    speed =", "    local = position\n    speed =", 1)
    source = source.replace("speed - position", "speed - local")
    source = source.replace("q, u = 1.0, 0.0", "local = 123.0\nq, u = 1.0, 0.0")
    path = tmp_path / "locals.py"
    path.write_text(source)
    assert restoring(verify_file(path))[0].status.value == "PASS"
    namespace = {}
    exec(source, namespace)
    assert namespace["local"] == 123.0


def test_refinement_executes_original_helper_at_fixed_duration():
    source = simulation()
    original = {}
    exec(source, original)
    for factor in (2, 4):
        changed = _modified_source(source, factor)
        assert changed is not None
        text, step = changed
        namespace = {}
        exec(text, namespace)
        loop = next(n for n in ast.parse(text).body if isinstance(n, ast.For))
        assert loop.iter.args[0].value * step == 4 * 0.125
        assert "advance(q, u, h)" in text
        # Independent semi-implicit Euler calculation, Python statement order.
        q, u = 1.0, 0.0
        for _ in range(4 * factor):
            u = u - q * step
            q = q + u * step
        assert (namespace["q"], namespace["u"]) == (q, u)


def test_projectile_helper_infers_caller_timestep():
    source = simulation().replace('"harmonic oscillator"', '"projectile"')
    source = source.replace("speed - position * step", "speed - 9.8 * step")
    analysis = inspect_source(source)
    assert ("h", "timestep") in {(r.variable, r.role) for r in analysis.roles}
    assert _modified_source(source, 2) is not None


@pytest.mark.parametrize(
    "edit",
    [
        lambda s: s.replace("q, u = 1.0", "advance = other\nq, u = 1.0"),
        lambda s: s.replace("advance(q, u, h)", "alias(q, u, h)"),
        lambda s: s.replace("advance(q, u, h)", "advance(q, u, step=h)"),
        lambda s: s.replace("advance(q, u, h)", "advance(q, q, h)"),
        lambda s: s.replace("q, u = advance", "u, q = advance"),
        lambda s: s.replace(
            "    speed =", "    advance(position, speed, step)\n    speed =", 1
        ),
        lambda s: s.replace("    speed =", "    global q\n    speed =", 1),
        lambda s: s.replace("    speed =", "    position.append(1)\n    speed =", 1),
        lambda s: s.replace(
            "    return position, speed",
            "    if speed > 0:\n        return position, speed",
        ),
        lambda s: s.replace("    return position, speed", "    return position"),
        lambda s: s.replace("    return position, speed", "    return position, step"),
        lambda s: s.replace("    speed =", "    step = step * 2\n    speed =", 1),
        lambda s: s.replace(
            "    speed =", "    for j in range(1):\n        pass\n    speed =", 1
        ),
        lambda s: s.replace("def advance", "@decorate\ndef advance"),
        lambda s: s.replace(
            "speed - position * step", "speed - gain * position * step"
        ),
        lambda s: s.replace(
            "def advance(position, speed, step):",
            "def advance(position, speed, step=0.125):",
        ),
    ],
    ids=[
        "rebound",
        "alias",
        "keyword",
        "aliased-arguments",
        "swapped-return",
        "recursion",
        "global",
        "mutation",
        "partial-return",
        "scalar-return",
        "wrong-state-return",
        "mutated-step",
        "nested-loop",
        "decorator",
        "free-global",
        "default",
    ],
)
def test_unsupported_helper_cannot_admit_refinement(edit):
    assert _modified_source(edit(simulation()), 2) is None


def test_missing_trace_cannot_certify_helper(tmp_path, monkeypatch):
    from epsilonmu import pipeline

    original = pipeline.observe_file

    def omit(*args, **kwargs):
        observed = original(*args, **kwargs)
        return replace(observed, run=replace(observed.run, trace=None))

    monkeypatch.setattr(pipeline, "observe_file", omit)
    path = tmp_path / "missing.py"
    path.write_text(simulation())
    checks = restoring(verify_file(path))
    assert checks and all(c.status.value == "UNKNOWN" for c in checks)


def test_host_schedule_proves_original_helper_loop():
    source = simulation()
    plan = transition_plan(inspect_source(source), source.encode(), "run")
    expected = expected_coverage(ast.parse(source), plan["specs"])
    assert len(plan["specs"]) == 1
    scope = plan["specs"][0][0]
    assert expected == {"rows": {(scope, 1): 4}, "headers": {scope: 5}}


@pytest.mark.parametrize("inside", [False, True])
def test_helper_global_dictionary_mutation_cannot_preserve_duration(inside):
    source = simulation()
    mutation = 'advance.__globals__["h"] = 0.25'
    source = (
        source.replace("    q, u = advance", f"    {mutation}\n    q, u = advance")
        if inside
        else source.replace("h = 0.125", f"h = 0.125\n{mutation}")
    )
    namespace = {}
    exec(source, namespace)
    assert namespace["h"] * 4 == 1.0
    assert _modified_source(source, 2) is None


def test_parallel_return_update_and_parameter_permutation(tmp_path):
    source = simulation().replace(
        "advance(position, speed, step)", "advance(speed, step, position)"
    )
    source = source.replace("advance(q, u, h)", "advance(u, h, q)")
    source = source.replace(
        "speed = speed - position * step\n    position = position + speed * step",
        "position, speed = position + speed * step, speed - position * step",
    )
    path = tmp_path / "parallel.py"
    path.write_text(source)
    assert restoring(verify_file(path))[0].status.value == "PASS"
    assert _modified_source(source, 2) is not None


@pytest.mark.parametrize("integer,status", [(False, "PASS"), (True, "FAIL")])
def test_helper_cancellation_preserves_python_numeric_types(tmp_path, integer, status):
    # Float: (1e16 + 1) - 1e16 - .5 == -.5; exact integer version == +.5.
    large = "10000000000000000" if integer else "1e16"
    source = simulation().replace(
        "speed = speed - position * step",
        f"gain = ({large} + 1) - {large} - 0.5\n    speed += gain * position * step",
    )
    path = tmp_path / "numeric.py"
    path.write_text(source)
    assert restoring(verify_file(path))[0].status.value == status


def test_helper_rounded_zero_cannot_establish_direction(tmp_path):
    source = (
        simulation("+")
        .replace(
            "speed = speed + position * step",
            "speed += 1e16 * position * step\n"
            "    speed += position * step\n    speed -= 1e16 * position * step",
        )
        .replace("range(4)", "range(1)")
    )
    path = tmp_path / "rounded.py"
    path.write_text(source)
    namespace = {}
    exec(source, namespace)
    assert namespace["u"] == 0.0
    checks = restoring(verify_file(path))
    assert checks and all(c.status.value == "UNKNOWN" for c in checks)


def test_unexecuted_helper_loop_is_scoped_absence(tmp_path):
    path = tmp_path / "unused.py"
    path.write_text(simulation().replace("range(4)", "range(0)"))
    checks = restoring(verify_file(path))
    assert len(checks) == 1
    assert checks[0].identity.block_execution == "NOT_EXECUTED"
    assert checks[0].status.value == "NOT_APPLICABLE"


@pytest.mark.parametrize("loss", ["all", "partial"])
def test_coherent_helper_trace_loss_cannot_confirm_defect(tmp_path, monkeypatch, loss):
    from dataclasses import asdict
    from epsilonmu import pipeline
    from epsilonmu.reporting import scientific_report

    observe = pipeline.observe_file

    def altered(*args, **kwargs):
        observed = observe(*args, **kwargs)
        trace = observed.run.trace
        rows = [] if loss == "all" else [dict(trace["rows"][0], entered=2, outward=2)]
        counters = {
            scope: dict(
                headers=0 if not rows else 3,
                entries=0 if not rows else 2,
                outcomes=0 if not rows else 2,
            )
            for scope in trace["coverage"]
        }
        return replace(
            observed,
            run=replace(observed.run, trace=dict(trace, rows=rows, coverage=counters)),
        )

    monkeypatch.setattr(pipeline, "observe_file", altered)
    path = tmp_path / "loss.py"
    path.write_text(simulation("+"))
    report = verify_file(path)
    check = restoring(report)[0]
    assert check.status.value == "UNKNOWN"
    finding = dict(
        id="B1",
        check=check.name,
        identity=asdict(check.identity),
        status=check.status.value,
        reason=check.reason,
        metrics=check.metrics,
    )
    claim = dict(
        predicate="incorrect_restoring_direction",
        scope=check.identity.scope,
        evidence_ids=["B1"],
        supporting_ids=["B1"],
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


def test_helper_observation_gap_never_proves_global_finiteness(tmp_path):
    # The simulation succeeds, but a finite integer sample exceeds binary64 storage.
    source = simulation().replace(
        "    speed =", "    enormous = 10 ** 400\n    speed =", 1
    )
    path = tmp_path / "gap.py"
    path.write_text(source)
    report = verify_file(path)
    assert report.run.exit_code == 0
    finite = next(c for c in report.checks if c.name == "finite states")
    assert finite.status.value == "UNKNOWN"


@pytest.mark.parametrize(
    "insertion",
    [
        "    local = missing\n",
        "    local = local + 1\n",
        "    speed += step * other\n",
    ],
)
def test_unresolved_helper_locals_abstain(insertion):
    source = simulation().replace("    speed =", insertion + "    speed =", 1)
    assert _modified_source(source, 2) is None


def test_helper_refinement_uses_measured_energy_and_preserves_baseline(tmp_path):
    source = simulation().replace("h = 0.125", "h = 0.5\nkinetic = []\npotential = []")
    source = source.replace("range(4)", "range(16)").replace(
        "    q, u = advance",
        "    kinetic.append(0.5*u*u)\n    potential.append(0.5*q*q)\n    q, u = advance",
    )
    path = tmp_path / "energy.py"
    path.write_text(source)
    before = path.read_bytes()
    baseline = verify_file(path)
    result = investigate_timestep(path, max_experiments=2, baseline=baseline)
    assert result.status.value == "PASS"
    assert result.experiments[-1].relative_drift < result.baseline_drift
    assert [e.timestep for e in result.experiments] == [0.25, 0.125]
    assert baseline.outcome.value == "FAILED"
    assert path.read_bytes() == before
    # Existing schedule proof does not cover history calls. Energy evidence and
    # sensitivity cannot upgrade this separate complete-trajectory conclusion.
    assert restoring(baseline)[0].status.value == "UNKNOWN"


def test_helper_actual_nonfinite_witness_remains_failure(tmp_path):
    source = simulation().replace("    speed =", "    enormous = 1e309\n    speed =", 1)
    path = tmp_path / "nonfinite.py"
    path.write_text(source)
    report = verify_file(path)
    finite = next(c for c in report.checks if c.name == "finite states")
    assert finite.status.value == "FAIL"
    assert report.outcome.value == "FAILED"


@pytest.mark.parametrize("other_component", [False, True])
def test_unresolved_helper_step_cannot_borrow_another_timestep_role(other_component):
    source = simulation().replace("h = 0.125", "dt = 0.125\ntau = 0.0625")
    source = source.replace("speed, step):", "speed, step, other_step):")
    source = source.replace("position + speed * step", "position + speed * other_step")
    source = source.replace("advance(q, u, h)", "advance(q, u, dt, tau)")
    if other_component:
        source = source.replace("for i in", "z, w = 1., 0.\nfor i in")
        source += "    w -= z * dt\n    z += w * dt\n"
    original = {}
    exec(source, original)
    assert 4 * original["tau"] == 0.25
    assert _modified_source(source, 2) is None
