"""Bounded analytical references and host-selected, separately scoped checks.

References are binary64 formula evaluations, not exact or independent numerical
solver proofs. No candidate samples participate in reference generation.
"""

from dataclasses import dataclass, fields, replace
from fractions import Fraction
import inspect
import json
import math
from types import MappingProxyType

from . import quantum as q
from . import quantum_dynamics as d


@dataclass(frozen=True)
class Reference:
    model: str
    times: tuple
    states: tuple
    hamiltonian: tuple
    initial: tuple
    parameters: tuple
    backend: str
    version: str
    solver: str
    configuration: tuple
    digest: str


def _payload(reference):
    return tuple(
        getattr(reference, f.name) for f in fields(Reference) if f.name != "digest"
    )


def generate_reference(
    model, times, *, parameters, initial=(1, 0), backend="analytical"
):
    """Generate 2..256 samples relative to the first timestamp; hbar=1.

    Unsupported requests raise ValueError; callers must not reinterpret failure
    to generate a reference as evidence about candidate dynamics.
    """
    times, parameters, initial = q._freeze((times, parameters, initial))
    if backend != "analytical" or model not in ("rabi", "diagonal", "mixed_pauli"):
        raise ValueError(
            "only the bounded analytical backend and three models are available"
        )
    if type(times) is not tuple or not 2 <= len(times) <= 256:
        raise ValueError("need 2..256 timestamps")
    points = tuple(q._real(t) for t in times)
    if any(b <= a for a, b in zip(points, points[1:])):
        raise ValueError("timestamps must strictly increase")
    q._sequence(parameters, 1 if model == "rabi" else 2)
    coefficients = tuple(q._real(p) for p in parameters)
    q._normalized((q._vector(initial),), *q._tolerances(q.Tolerance()))
    if model == "rabi" and q._vector(initial) != q._vector((1, 0)):
        raise ValueError("Rabi model fixes the initial vector to (1,0)")
    # Conversion must preserve a nonzero coefficient, rather than silently
    # underflowing the Hamiltonian to zero. Subsequent phases are bounded too.
    values = tuple(q._metric(p) for p in coefficients)
    if model == "rabi":
        half = coefficients[0] / 2
        stored_half = half.numerator if half.denominator == 1 else q._metric(half)
        if q._real(stored_half) != half:
            raise ValueError("half-frequency cannot be represented without changing H")
        hamiltonian = ((0, stored_half), (stored_half, 0))
        frequency = abs(half)
    elif model == "diagonal":
        hamiltonian = ((parameters[0], 0), (0, parameters[1]))
        frequency = max(abs(p) for p in coefficients)
    else:
        a, b = parameters
        hamiltonian = ((b, a), (a, -b))
        frequency = q._real(math.hypot(*values))
    # Native amplitudes must also survive binary64 conversion.
    amplitudes = tuple(
        complex(q._metric(z[0]), q._metric(z[1])) for z in q._vector(initial)
    )
    states = []
    for point in points:
        elapsed = q._bounded(point - points[0])
        phase = q._bounded(frequency * elapsed)
        if abs(phase) > 1024:
            raise ValueError("phase exceeds the bounded 1024-radian reference scope")
        if not elapsed:
            states.append(initial)
            continue
        if model == "diagonal":
            arguments = tuple(q._metric(c * elapsed) for c in coefficients)
            state = tuple(
                z * complex(math.cos(p), -math.sin(p))
                for z, p in zip(amplitudes, arguments)
            )
        else:
            theta = q._metric(phase)
            cosine, sine = math.cos(theta), math.sin(theta)
            if not frequency:
                state = initial
            else:
                # H/r has bounded entries; avoid sin(theta)/r overflow.
                matrix = q._matrix(hamiltonian)
                rotated = tuple(
                    sum(
                        complex(
                            q._metric(z[0] / frequency), q._metric(z[1] / frequency)
                        )
                        * v
                        for z, v in zip(row, amplitudes)
                    )
                    for row in matrix
                )
                state = tuple(
                    cosine * z - 1j * sine * hz for z, hz in zip(amplitudes, rotated)
                )
        states.append(state)
    reference = Reference(
        model,
        times,
        tuple(states),
        hamiltonian,
        initial,
        parameters,
        backend,
        "q03-formula-v1",
        "closed_form_binary64",
        ("hbar=1", "phase_bound=1024", "origin=first_timestamp"),
        "",
    )
    return replace(reference, digest=q._digest(q._freeze(_payload(reference))))


@dataclass(frozen=True)
class ReferenceComparison(q.QuantumResult):
    diagnostics: object = None
    reference_metadata: object = None

    def as_record(self):
        record = super().as_record()
        record["diagnostics"] = {
            name: value.as_record() for name, value in self.diagnostics.items()
        }
        record["reference_metadata"] = dict(self.reference_metadata)
        return record


def compare_reference(
    H,
    times,
    states,
    reference,
    *,
    tolerance=q.Tolerance(),
    normalization_tolerance=q.Tolerance(),
    sample_error=None,
):
    """Raw-vector agreement only; other diagnostics do not vote on its verdict."""
    diagnostics = {}
    metadata = {}
    payload = (
        _payload(reference) + (reference.digest,)
        if type(reference) is Reference
        else None
    )

    def calculate(data, atol, rtol, na, nr):
        raw_h, raw_times, raw_states, recorded, declared_error = data
        if recorded is None:
            raise q._Unavailable("a host-generated Reference is required")
        rebuilt = generate_reference(
            recorded[0],
            recorded[1],
            parameters=recorded[5],
            initial=recorded[4],
            backend=recorded[6],
        )
        if recorded != _payload(rebuilt) + (rebuilt.digest,):
            raise q._Unavailable(
                "reference metadata, samples or digest are inconsistent"
            )
        matrix = q._matrix(raw_h)
        samples = q._trajectory(raw_states)
        if (
            matrix != q._matrix(rebuilt.hamiltonian)
            or raw_times != rebuilt.times
            or len(samples) != len(rebuilt.states)
        ):
            raise q._Unavailable(
                "Hamiltonian, timestamp or sample correspondence mismatch"
            )
        worst = max(range(len(samples)), key=lambda i: abs(q._norm2(samples[i]) - 1))
        diagnostics["normalization"] = q.check_normalization(
            raw_states[worst], tolerance=normalization_tolerance
        )
        try:
            q._normalized(samples, na, nr)
        except q._Unavailable as error:
            raise q._Unavailable(
                str(error),
                {
                    "max_normalization_error": q._metric(
                        max(abs(q._norm2(s) - 1) for s in samples)
                    )
                },
            ) from error
        if samples[0] != q._vector(rebuilt.initial):
            raise q._Unavailable("initial vector must match exactly, including phase")
        expected = tuple(q._vector(s) for s in rebuilt.states)
        q._normalized(expected, na, nr)
        squared = tuple(
            sum(q._abs2(q._sub(a, b)) for a, b in zip(u, v))
            for u, v in zip(samples, expected)
        )
        ray = tuple(
            max(Fraction(0), 1 - q._abs2(q._inner(u, v)) / (q._norm2(u) * q._norm2(v)))
            for u, v in zip(samples, expected)
        )
        energy = tuple(q._inner(s, q._matvec(matrix, s))[0] for s in samples)
        metrics = dict(
            max_discrepancy=q._sqrt_metric(max(squared)),
            rms_discrepancy=q._sqrt_metric(sum(squared) / len(squared)),
            max_phase_invariant_discrepancy=q._sqrt_metric(max(ray)),
            max_normalization_error=q._metric(
                max(abs(q._norm2(s) - 1) for s in samples)
            ),
            max_energy_deviation=q._metric(max(abs(e - energy[0]) for e in energy)),
        )
        diagnostics["energy"] = q.check_energy_conservation(
            raw_h,
            raw_states,
            time_independent=True,
            closed_system=True,
            tolerance=tolerance,
            normalization_tolerance=normalization_tolerance,
        )
        diagnostics["schrodinger_residual"] = d.check_schrodinger_residual(
            raw_h,
            raw_times,
            raw_states,
            tolerance=tolerance,
            sample_error=declared_error,
            time_independent=True,
            closed_system=True,
            normalization_tolerance=normalization_tolerance,
        )
        metadata.update(
            model=rebuilt.model,
            backend=rebuilt.backend,
            version=rebuilt.version,
            solver=rebuilt.solver,
            configuration=rebuilt.configuration,
            digest=rebuilt.digest,
            canonical_inputs_json=json.dumps(
                q._canonical(
                    (
                        rebuilt.hamiltonian,
                        rebuilt.initial,
                        rebuilt.times,
                        rebuilt.parameters,
                    )
                )
            ),
        )
        # Unit-state comparison uses the declared absolute + relative tolerance;
        # _compare squares its limit exactly once when squared=True.
        status = q._compare(max(squared), atol + rtol, squared=True)
        return (
            status,
            "Raw supplied vectors compared against a bounded binary64 analytical reference; no continuous-time certification",
            metrics,
            rebuilt.digest,
        )

    result = q._run(
        "reference_comparison",
        "supplied_two_level_samples_only",
        (H, times, states, payload, sample_error),
        tolerance,
        (
            "hbar=1; closed constant declared model",
            "analytical binary64 oracle, not independent numerical proof",
            "no interpolation, normalization or phase fitting; between-sample evolution unresolved",
        ),
        calculate,
        normalization_tolerance=normalization_tolerance,
    )
    result = replace(result, provenance="host_deterministic_supplied_inputs:q03")
    return ReferenceComparison(
        **{f.name: getattr(result, f.name) for f in fields(q.QuantumResult)},
        diagnostics=MappingProxyType(diagnostics),
        reference_metadata=MappingProxyType(metadata),
    )


CAPABILITIES = MappingProxyType(
    {
        "quantum.normalization": q.check_normalization,
        "quantum.hermiticity": q.check_hermiticity,
        "quantum.unitarity": q.check_unitarity,
        "quantum.eigenpair": q.check_eigenpair,
        "quantum.energy": q.check_energy_conservation,
        "quantum.rabi_reference": q.check_rabi_trajectory,
        "quantum.schrodinger_residual": d.check_schrodinger_residual,
        "quantum.refinement": d.compare_refinement,
        "quantum.reference_comparison": compare_reference,
    }
)
_GOALS = {
    "normalization_drift": ("quantum.normalization", "quantum.schrodinger_residual"),
    "incorrect_hamiltonian": ("quantum.hermiticity", "quantum.reference_comparison"),
    "numerical_instability": (
        "quantum.normalization",
        "quantum.schrodinger_residual",
        "quantum.refinement",
    ),
    "wrong_dynamics": (
        "quantum.normalization",
        "quantum.energy",
        "quantum.schrodinger_residual",
        "quantum.reference_comparison",
    ),
}


def select_capabilities(goal, available):
    """Select only allowlisted actions with bindable explicit evidence arguments."""
    selected = []
    for name in _GOALS.get(goal, ()):
        arguments = available.get(name)
        if type(arguments) is not dict:
            continue
        try:
            inspect.signature(CAPABILITIES[name]).bind(**arguments)
        except TypeError:
            continue
        selected.append(name)
    return tuple(selected)


def execute_investigation(goal, evidence, *, authorize):
    """One bounded pass, explicit per-action host approval, no model authority."""
    results = {}
    for name in select_capabilities(goal, evidence):
        arguments = dict(evidence[name])
        if authorize(name) is True:
            results[name] = CAPABILITIES[name](**arguments)
    return results
