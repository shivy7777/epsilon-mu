"""Public controls for role-backed, equal-duration timestep experiments."""

import ast
import json

import pytest

from epsilonmu.agent import _modified_source, investigate_timestep
from epsilonmu.ai.client import Client
from epsilonmu.ai.configuration import Config
from epsilonmu.investigation import investigate
from epsilonmu.pipeline import verify_file
from epsilonmu.transition import range_is_unshadowed
from epsilonmu.verification import Status


def test_unused_function_role_cannot_admit_an_unrelated_parameter():
    source = oscillator().replace("q = q + u*h", "q = q + u*0.125")
    source = source.replace("u = u + a*h", "u = u + a*0.125")
    source = source.replace(
        "h = 0.125",
        "h = 0.125\ndef unused(q, u, a):\n    q = q + u*h\n    u = u + a*h\n",
    )
    source = source.replace(
        "for index in range(32):",
        "elapsed = 0.0\nfor index in range(32):\n    incidental = h",
    )
    source = source.replace(
        "    potential.append(q*q/2)",
        "    potential.append(q*q/2)\n    elapsed += 0.125",
    )
    namespace = {}
    exec(source, namespace)

    assert namespace["elapsed"] == 4.0
    assert _modified_source(source, 2) is None


def test_unused_function_role_does_not_obscure_the_actual_loop_step():
    source = oscillator().replace(
        "h = 0.125",
        "h = 0.125\ntau = 0.25\ndef unused(q, u, a):\n    q = q + u*tau\n    u = u + a*tau\n",
    )
    modified = _modified_source(source, 2)
    assert modified is not None
    namespace = {}
    exec(modified[0], namespace)

    assert namespace["h"] == 0.0625
    assert namespace["tau"] == 0.25
    assert len(namespace["kinetic"]) == 64


def test_match_capture_cannot_establish_builtin_range():
    source = oscillator().replace(
        "import json",
        "import json\nfrom builtins import range as real_range\n"
        "def replacement(count):\n    return real_range(2)\n"
        "match replacement:\n    case range:\n        pass\n",
    )
    namespace = {}
    exec(source, namespace)

    assert len(namespace["kinetic"]) == 2
    assert len(namespace["kinetic"]) * namespace["h"] == 0.25
    assert _modified_source(source, 2) is None


@pytest.mark.parametrize(
    "source",
    [
        "match [1, 2]:\n    case [*range]:\n        pass\n",
        "match {'a': 1}:\n    case {'a': value, **range}:\n        pass\n",
    ],
    ids=["star-capture", "mapping-rest-capture"],
)
def test_range_capture_forms_reject_static_rebinding(source):
    assert not range_is_unshadowed(ast.parse(source))


def oscillator_with_loop_else(step_name="h"):
    source = oscillator(step_name).replace(
        "for index in range(32):", "elapsed = 0.0\nfor index in range(32):"
    )
    source = source.replace(
        "    potential.append(q*q/2)",
        f"    potential.append(q*q/2)\n    elapsed += {step_name}",
    )
    extra_step = f"""else:
    a = -q
    q = q + u*{step_name}
    u = u + a*{step_name}
    kinetic.append(u*u/2)
    potential.append(q*q/2)
    elapsed += {step_name}
"""
    return source.replace(
        "print('EPSILONMU_JSON:'", extra_step + "print('EPSILONMU_JSON:'"
    )


@pytest.mark.parametrize("step_name", ["h", "dt"])
def test_loop_else_step_cannot_establish_equal_duration(step_name):
    source = oscillator_with_loop_else(step_name)
    namespace = {}
    exec(source, namespace)

    assert len(namespace["kinetic"]) == 33
    assert namespace["elapsed"] == 4.125
    assert _modified_source(source, 2) is None


def test_loop_else_drift_reduction_is_not_an_equal_duration_experiment(tmp_path):
    source = oscillator_with_loop_else()
    path = tmp_path / "oscillator.py"
    path.write_text(source, encoding="utf-8")
    result = investigate_timestep(path, max_experiments=1)

    assert result.baseline_drift > 0.01
    assert result.status == Status.UNKNOWN
    assert result.experiments == ()
    assert path.read_text(encoding="utf-8") == source


@pytest.mark.parametrize("step_name", ["h", "dt"])
def test_shadowed_range_cannot_establish_equal_duration(step_name):
    source = oscillator(step_name).replace(
        "import json", "import json\ndef range(count):\n    return (0, 1)\n"
    )
    namespace = {}
    exec(source, namespace)
    # This function ignores range(32): both transformed bounds still give two steps.
    assert len(namespace["kinetic"]) == 2
    assert len(namespace["kinetic"]) * namespace[step_name] == 0.25
    assert _modified_source(source, 2) is None


def test_shadowed_range_drift_reduction_is_not_an_equal_duration_experiment(tmp_path):
    source = oscillator().replace(
        "import json", "import json\ndef range(count):\n    return (0, 1)\n"
    )
    path = tmp_path / "oscillator.py"
    path.write_text(source, encoding="utf-8")
    result = investigate_timestep(path, max_experiments=1)

    assert result.baseline_drift == 0.015625
    assert result.status == Status.UNKNOWN
    assert result.experiments == ()
    assert path.read_text(encoding="utf-8") == source


def oscillator(step_name="h"):
    return f'''"""Closed conservative harmonic oscillator."""
import json

{step_name} = 0.125
q = 1.0
u = 0.0
kinetic = []
potential = []
for index in range(32):
    a = -q
    q = q + u*{step_name}
    u = u + a*{step_name}
    kinetic.append(u*u/2)
    potential.append(q*q/2)
print('EPSILONMU_JSON:' + json.dumps({{'kinetic': kinetic, 'potential': potential}}))
'''


@pytest.mark.parametrize("step_name", ["h", "delta"])
@pytest.mark.parametrize("factor", [2, 4])
def test_structural_timestep_refines_equal_duration(step_name, factor):
    source = oscillator(step_name)
    modified = _modified_source(source, factor)
    assert modified is not None
    code, timestep = modified
    baseline = {}
    refined = {}
    exec(source, baseline)
    exec(code, refined)

    assert baseline[step_name] == 0.125
    assert len(baseline["kinetic"]) == 32
    assert timestep == 0.125 / factor
    assert refined[step_name] == timestep
    assert len(refined["kinetic"]) == 32 * factor
    assert len(refined["kinetic"]) * refined[step_name] == 4.0


def test_unrelated_dt_does_not_override_the_integration_step():
    source = oscillator().replace("h = 0.125", "dt = 99.0\nh = 0.125")
    modified = _modified_source(source, 2)
    assert modified is not None
    namespace = {}
    exec(modified[0], namespace)

    assert namespace["dt"] == 99.0
    assert namespace["h"] == 0.0625
    assert len(namespace["kinetic"]) == 64


def test_multiple_integration_steps_do_not_choose_a_name_based_guess():
    source = oscillator("dt").replace(
        "q = 1.0", "tau = 0.25\nz = 1.0\nw = 0.0\nq = 1.0"
    )
    source = source.replace(
        "    a = -q", "    b = -z\n    z = z + w*tau\n    w = w + b*tau\n    a = -q"
    )
    assert _modified_source(source, 2) is None


@pytest.mark.parametrize(
    "assignment,extra_update",
    [
        ("h = 0.125", "    h = h\n"),
        ("h = 1/8", ""),
        ("h = 0", ""),
        ("h = -0.125", ""),
        ("h = 1e309", ""),
        ("h = 5e-324", ""),
    ],
    ids=["mutated", "nonliteral", "zero", "negative", "nonfinite", "underflow"],
)
def test_unsupported_step_does_not_create_an_experiment(assignment, extra_update):
    source = oscillator().replace("h = 0.125", assignment)
    source = source.replace("    a = -q", extra_update + "    a = -q")
    assert _modified_source(source, 2) is None


def test_an_unrecognized_parameter_is_not_assumed_to_be_time():
    source = "h = 0.125\nresult = 0\nfor index in range(32):\n    result += h\n"
    assert _modified_source(source, 2) is None


def test_real_refinement_preserves_source_and_run_scoped_measurements(tmp_path):
    path = tmp_path / "oscillator.py"
    path.write_text(oscillator(), encoding="utf-8")
    original = path.read_bytes()
    baseline = verify_file(path)
    energy = next(check for check in baseline.checks if check.name == "energy")
    result = investigate_timestep(path, max_experiments=2, baseline=baseline)

    assert path.read_bytes() == original
    assert energy.status == Status.FAIL
    assert result.status == Status.PASS
    assert len(result.experiments) == 2
    first, second = result.experiments
    assert [first.timestep, second.timestep] == [0.0625, 0.03125]
    assert (
        second.relative_drift < first.relative_drift < energy.metrics["relative_drift"]
    )
    assert first.energy_status == second.energy_status == Status.FAIL
    identities = [energy.identity, first.identity, second.identity]
    assert len({identity.run_id for identity in identities}) == 3
    for identity in identities:
        assert identity.run_id
        assert identity.check_type == "conservation"
        assert identity.quantity == "mechanical_energy"
        assert identity.source == "declared_series"
        assert identity.scope == "system"
        assert identity.execution == "simulation"
        assert identity.measurement_available


def test_agent_records_the_renamed_baseline_timestep_and_run_identity(tmp_path):
    path = tmp_path / "oscillator.py"
    path.write_text(oscillator(), encoding="utf-8")
    original = path.read_bytes()
    response = {"tool": "refinement", "arguments": {}, "prediction": "pass"}
    client = Client(
        Config(
            "ollama",
            "synthetic",
            "http://127.0.0.1",
            "none",
            share=("measurements", "hypotheses", "conclusions"),
        ),
        lambda *args: {"message": {"content": json.dumps(response)}},
    )

    state = investigate(path, client, lambda _: True, lambda _: True, max_steps=1)

    assert path.read_bytes() == original
    assert state["plan"]["availability"] == "completed"
    assert state["plan"]["decisions"][0]["selected"] == "refinement"
    assert len(state["calls"]) == 1
    call = state["calls"][0]
    assert call["tool"] == "refinement"
    assert call["new_evidence"]
    assert call["output"]["baseline_dt"] == 0.125
    assert call["output"]["baseline_run_id"] == state["run_id"]
    assert call["output"]["experiments"][0]["timestep"] == 0.0625
    assert state["overall"] == "FAILED"
