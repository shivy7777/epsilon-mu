"""Public, injected Q03 engineering controls; not blind independent validation.

Run ``python -m evaluation.quantum_benchmark``. JSON goes to stdout; redirect to
protected temporary storage if desired. No models, services or simulations run.
"""

from dataclasses import dataclass
import cmath
import json
import math
import platform
import time

from epsilonmu import quantum as q
from epsilonmu import quantum_dynamics as d
from epsilonmu.quantum_benchmarking import (
    compare_reference,
    execute_investigation,
    generate_reference,
    select_capabilities,
)


HX = ((0, 1), (1, 0))
TIMES = tuple(i / 64 for i in range(33))
TOLERANCE = q.Tolerance(1e-8, 1e-8)
SAMPLE_ERROR = 1e-8  # Explicit unverified Q02 premise, not measured solver error.


def analytic(times):
    return tuple((math.cos(t), -1j * math.sin(t)) for t in times)


def integrate(times, method):
    """Candidate-only Euler/RK4 code, separate from closed-form references."""
    state = (1, 0)
    states = [state]

    def rhs(value):
        return (-1j * value[1], -1j * value[0])

    def offset(value, slope, amount):
        return tuple(a + amount * b for a, b in zip(value, slope))

    for start, end in zip(times, times[1:]):
        h = end - start
        k1 = rhs(state)
        if method == "euler":
            state = offset(state, k1, h)
        elif method == "rk4":
            k2 = rhs(offset(state, k1, h / 2))
            k3 = rhs(offset(state, k2, h / 2))
            k4 = rhs(offset(state, k3, h))
            state = tuple(
                a + h * (b + 2 * c + 2 * e + f) / 6
                for a, b, c, e, f in zip(state, k1, k2, k3, k4)
            )
        else:
            raise ValueError("unsupported public candidate method")
        states.append(state)
    return tuple(states)


@dataclass(frozen=True)
class Case:
    name: str
    injected: str
    states: tuple
    expected: tuple  # normalization, energy, residual, reference statuses
    times: tuple = TIMES
    hamiltonian: tuple = HX
    model: str = "rabi"
    parameters: tuple = (2,)
    initial: tuple = (1, 0)
    candidate_solver: str = "public analytical/injected fixture"


def cases():
    correct = analytic(TIMES)
    reverse = tuple((a, -b) for a, b in correct)
    stationary = tuple((1, 0) for _ in TIMES)
    sparse = (0, 2 * math.pi, 4 * math.pi)
    return (
        Case("analytical", "none", correct, ("PASS",) * 4),
        Case(
            "diagonal_analytical",
            "none: separate component exponentials",
            tuple((0.6 * cmath.exp(-2j * t), 0.8j * cmath.exp(3j * t)) for t in TIMES),
            ("PASS",) * 4,
            hamiltonian=((2, 0), (0, -3)),
            model="diagonal",
            parameters=(2, -3),
            initial=(0.6, 0.8j),
        ),
        Case(
            "mixed_analytical",
            "none: H^2=25I closed-form expectation",
            tuple(
                (math.cos(5 * t) - 0.8j * math.sin(5 * t), -0.6j * math.sin(5 * t))
                for t in TIMES
            ),
            ("PASS",) * 4,
            hamiltonian=((4, 3), (3, -4)),
            model="mixed_pauli",
            parameters=(3, 4),
        ),
        Case(
            "rk4",
            "none: independent candidate integrator",
            integrate(TIMES, "rk4"),
            ("PASS",) * 4,
            candidate_solver="public fixed-step RK4",
        ),
        Case(
            "coarse_euler",
            "nonunitary Euler steps",
            integrate(TIMES, "euler"),
            ("FAIL", "UNKNOWN", "UNKNOWN", "UNKNOWN"),
            candidate_solver="public explicit Euler",
        ),
        Case(
            "large_step",
            "Euler h=2",
            integrate((0, 2, 4), "euler"),
            ("FAIL", "UNKNOWN", "UNKNOWN", "UNKNOWN"),
            times=(0, 2, 4),
            candidate_solver="public explicit Euler h=2",
        ),
        Case(
            "reversed_sign",
            "candidate evolves with -H",
            reverse,
            ("PASS", "PASS", "FAIL", "FAIL"),
        ),
        Case(
            "relative_phase",
            "second component multiplied by i",
            tuple((a, 1j * b) for a, b in correct),
            ("PASS", "FAIL", "FAIL", "FAIL"),
        ),
        Case(
            "norm_drift",
            "amplitude grows with time",
            tuple(tuple((1 + t / 10) * z for z in s) for t, s in zip(TIMES, correct)),
            ("FAIL", "UNKNOWN", "UNKNOWN", "UNKNOWN"),
        ),
        Case(
            "norm_preserving_wrong",
            "stationary instead of Rabi",
            stationary,
            ("PASS", "PASS", "FAIL", "FAIL"),
        ),
        Case(
            "energy_preserving_wrong",
            "extra time-dependent global phase",
            tuple(
                tuple(cmath.exp(1j * t) * z for z in s) for t, s in zip(TIMES, correct)
            ),
            ("PASS", "PASS", "FAIL", "FAIL"),
        ),
        Case(
            "sparse_alias",
            "stationary between unresolved full periods",
            tuple((1, 0) for _ in sparse),
            ("PASS", "PASS", "UNKNOWN", "PASS"),
            times=sparse,
        ),
        Case(
            "identical_wrong_refinements",
            "both grids stationary",
            stationary,
            ("PASS", "PASS", "FAIL", "FAIL"),
        ),
        Case(
            "hamiltonian_mismatch",
            "reference declares different H",
            correct,
            ("PASS", "PASS", "PASS", "UNKNOWN"),
            model="diagonal",
            parameters=(1, -1),
        ),
    )


def investigation_demo():
    states = tuple((a, -b) for a, b in analytic(TIMES))
    evidence = {
        "quantum.normalization": dict(state=states[-1]),
        "quantum.energy": dict(
            hamiltonian=HX, states=states, closed_system=True, time_independent=True
        ),
        "quantum.schrodinger_residual": dict(
            hamiltonian=HX,
            times=TIMES,
            states=states,
            closed_system=True,
            time_independent=True,
            sample_error=SAMPLE_ERROR,
            tolerance=TOLERANCE,
        ),
        "quantum.reference_comparison": dict(
            H=HX,
            times=TIMES,
            states=states,
            reference=generate_reference("rabi", TIMES, parameters=(2,)),
            tolerance=TOLERANCE,
        ),
    }
    approved = []

    def authorize(name):
        approved.append(name)
        return True  # Explicit policy for these public, deterministic inputs only.

    results = execute_investigation("wrong_dynamics", evidence, authorize=authorize)
    return dict(
        goal="wrong_dynamics",
        selected=list(select_capabilities("wrong_dynamics", evidence)),
        approved=approved,
        results={name: result.as_record() for name, result in results.items()},
        llm_used=False,
    )


def _score(rows):
    """Expectations concern each check's stated claim, never general dynamics."""
    return dict(
        checks=len(rows),
        correctly_detected_errors=sum(
            expected == "FAIL" and actual == "FAIL" for expected, actual in rows
        ),
        false_pass=sum(
            expected == "FAIL" and actual == "PASS" for expected, actual in rows
        ),
        false_fail=sum(
            expected == "PASS" and actual == "FAIL" for expected, actual in rows
        ),
        unknown=sum(actual == "UNKNOWN" for _, actual in rows),
        expectation_mismatches=sum(expected != actual for expected, actual in rows),
    )


def run_benchmarks():
    start = time.perf_counter()
    records = []
    groups = {
        name: []
        for name in ("invariants", "residual", "reference", "refinement", "selection")
    }
    for case in cases():
        reference = generate_reference(
            case.model, case.times, parameters=case.parameters, initial=case.initial
        )
        worst = max(case.states, key=lambda s: abs(sum(abs(z) ** 2 for z in s) - 1))
        results = {
            "normalization": q.check_normalization(worst),
            "energy": q.check_energy_conservation(
                case.hamiltonian, case.states, time_independent=True, closed_system=True
            ),
            "residual": d.check_schrodinger_residual(
                case.hamiltonian,
                case.times,
                case.states,
                time_independent=True,
                closed_system=True,
                sample_error=SAMPLE_ERROR,
                tolerance=TOLERANCE,
            ),
            "reference": compare_reference(
                case.hamiltonian,
                case.times,
                case.states,
                reference,
                tolerance=TOLERANCE,
                sample_error=SAMPLE_ERROR,
            ),
        }
        for (name, result), expected in zip(results.items(), case.expected):
            group = "invariants" if name in ("normalization", "energy") else name
            groups[group].append((expected, result.status.value))
        records.append(
            dict(
                case=case.name,
                injected=case.injected,
                candidate_solver=case.candidate_solver,
                expected=dict(zip(results, case.expected)),
                results={name: result.as_record() for name, result in results.items()},
            )
        )
    # Agreement of two wrong grids is a legitimate scoped PASS, not accuracy.
    coarse_times = tuple(i / 32 for i in range(17))
    wrong = d.compare_refinement(
        HX,
        coarse_times,
        ((1, 0),) * 17,
        HX,
        TIMES,
        ((1, 0),) * 33,
        tolerance=TOLERANCE,
        sample_error=SAMPLE_ERROR,
        closed_system=True,
        time_independent=True,
    )
    groups["refinement"].append(("PASS", wrong.status.value))
    demo = investigation_demo()
    expected_names = (
        "quantum.normalization",
        "quantum.energy",
        "quantum.schrodinger_residual",
        "quantum.reference_comparison",
    )
    groups["selection"].append(
        (
            "PASS",
            "PASS"
            if tuple(demo["selected"]) == expected_names
            and demo["approved"] == demo["selected"]
            else "FAIL",
        )
    )
    return dict(
        protocol="q03-public-engineering-controls-v1",
        python=platform.python_version(),
        cases=records,
        metrics={name: _score(rows) for name, rows in groups.items()},
        wrong_refinement=wrong.as_record(),
        investigation=demo,
        backend="analytical:q03-formula-v1",
        qutip_available=False,
        runtime_seconds=time.perf_counter() - start,
        limitations=[
            "public injected cases, not blind validation",
            "binary64 analytical reference, not interval proof",
            "Q02 sample_error=1e-8 is an unverified premise",
            "supplied samples only; aliasing unresolved",
            "no aggregate scientific correctness score",
        ],
    )


if __name__ == "__main__":
    print(json.dumps(run_benchmarks(), indent=2, allow_nan=False))
