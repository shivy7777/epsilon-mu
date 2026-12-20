"""Bounded checks of supplied two-level inputs; no runtime or dynamics certification.

Algebraic residuals concern the exact represented numbers. The Rabi oracle is a
separate binary64 evaluation of an analytical formula, not an interval proof.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import math
from types import MappingProxyType

from .verification import Status


@dataclass(frozen=True)
class Tolerance:
    atol: float = 1e-10
    rtol: float = 1e-10


@dataclass(frozen=True)
class QuantumResult:
    name: str
    status: Status
    reason: str
    input_digest: str | None
    assumptions: tuple[str, ...]
    tolerance: Tolerance | None
    metrics: Mapping[str, float]
    scope: str
    provenance: str = "host_deterministic_supplied_inputs:q01"
    reference_digest: str | None = None
    normalization_tolerance: Tolerance | None = None

    def as_record(self):
        """Plain reporting data; deliberately not a classical evidence identity."""
        return dict(
            name=self.name,
            status=self.status.value,
            reason=self.reason,
            input_digest=self.input_digest,
            assumptions=list(self.assumptions),
            tolerance=None
            if self.tolerance is None
            else dict(atol=self.tolerance.atol, rtol=self.tolerance.rtol),
            metrics=dict(self.metrics),
            scope=self.scope,
            provenance=self.provenance,
            reference_digest=self.reference_digest,
            normalization_tolerance=None
            if self.normalization_tolerance is None
            else dict(
                atol=self.normalization_tolerance.atol,
                rtol=self.normalization_tolerance.rtol,
            ),
        )


_DEFAULT = Tolerance()
_NO_NORMALIZATION = object()
_MAX_SAMPLES = 256
_MAX_INPUT_BITS = 4096
_MAX_DERIVED_BITS = 32768
_MAX_PHASE = 1024


class _InputError(ValueError):
    pass


class _Unavailable(ValueError):
    def __init__(self, reason, metrics=None):
        super().__init__(reason)
        self.metrics = metrics or {}


def _freeze(value, budget=None, depth=0):
    """Copy bounded native inputs once; the digest and calculation share this view."""
    if budget is None:
        budget = [4096]
    budget[0] -= 1
    if budget[0] < 0 or depth > 6:
        raise _InputError("input snapshot budget exceeded")
    if type(value) in (tuple, list):
        if len(value) > _MAX_SAMPLES:
            raise _InputError("container exceeds 256 supplied entries")
        return tuple(_freeze(v, budget, depth + 1) for v in value)
    if type(value) is int and value.bit_length() > _MAX_INPUT_BITS:
        raise _InputError("integer exceeds the input bit budget")
    if type(value) is str and len(value) > 256:
        raise _InputError("text input exceeds the snapshot budget")
    if value is None or type(value) in (bool, int, float, complex, str):
        return value
    raise _InputError("only native scalars and list/tuple containers are supported")


def _canonical(value):
    if type(value) is tuple:
        return ["sequence", *(_canonical(v) for v in value)]
    if type(value) is int:
        return ["int", hex(value)]
    if type(value) is float:
        return ["float", value.hex()]
    if type(value) is complex:
        return ["complex", value.real.hex(), value.imag.hex()]
    return [type(value).__name__, value]


def _digest(value):
    return sha256(
        json.dumps(_canonical(value), separators=(",", ":")).encode()
    ).hexdigest()


def _bounded(value):
    if (
        max(value.numerator.bit_length(), value.denominator.bit_length())
        > _MAX_DERIVED_BITS
    ):
        raise _Unavailable("derived rational arithmetic exceeds the bit budget")
    return value


def _real(value):
    if type(value) not in (int, float):
        raise _InputError(
            "expected a native real number; Boolean values are unsupported"
        )
    if type(value) is float and not math.isfinite(value):
        raise _InputError("nonfinite numerical input")
    return _bounded(Fraction(value))


def _number(value):
    if type(value) is complex:
        return _real(value.real), _real(value.imag)
    return _real(value), Fraction(0)


def _sequence(value, count):
    if type(value) is not tuple or len(value) != count:
        raise _InputError(f"expected exactly {count} entries")
    return value


def _vector(value):
    return tuple(_number(v) for v in _sequence(value, 2))


def _matrix(value):
    return tuple(_vector(row) for row in _sequence(value, 2))


def _add(a, b):
    return _bounded(a[0] + b[0]), _bounded(a[1] + b[1])


def _sub(a, b):
    return _bounded(a[0] - b[0]), _bounded(a[1] - b[1])


def _mul(a, b):
    return (
        _bounded(_bounded(a[0] * b[0]) - _bounded(a[1] * b[1])),
        _bounded(_bounded(a[0] * b[1]) + _bounded(a[1] * b[0])),
    )


def _conj(a):
    return a[0], -a[1]


def _abs2(a):
    return _bounded(_bounded(a[0] ** 2) + _bounded(a[1] ** 2))


def _abs1(a):
    return _bounded(abs(a[0]) + abs(a[1]))


def _inner(a, b):
    return _add(_mul(_conj(a[0]), b[0]), _mul(_conj(a[1]), b[1]))


def _norm2(a):
    return _bounded(_abs2(a[0]) + _abs2(a[1]))


def _matvec(matrix, vector):
    return tuple(
        _add(_mul(row[0], vector[0]), _mul(row[1], vector[1])) for row in matrix
    )


def _matrix_scale(matrix):
    return _bounded(sum((_abs1(v) for row in matrix for v in row), Fraction(0)))


def _hermitian_residual(matrix):
    return max(
        _abs1(_sub(matrix[i][j], _conj(matrix[j][i])))
        for i in range(2)
        for j in range(2)
    )


def _metric(value):
    result = float(value)
    if not math.isfinite(result) or (value != 0 and result == 0):
        raise _Unavailable(
            "nonzero metric underflows or cannot be represented as finite binary64"
        )
    return result


def _sqrt_metric(value):
    if value < 0:
        raise _Unavailable("negative squared discrepancy")
    if value == 0:
        return 0.0
    # Scale BEFORE conversion: e.g. sqrt(1e-400) is representable although1e-400 is not.
    exponent = (value.numerator.bit_length() - value.denominator.bit_length()) // 2
    scaled = (
        value / (1 << (2 * exponent))
        if exponent >= 0
        else value * (1 << (-2 * exponent))
    )
    result = math.ldexp(math.sqrt(float(scaled)), exponent)
    if not math.isfinite(result) or result == 0:
        raise _Unavailable(
            "nonzero square-root metric underflows or is unrepresentable"
        )
    return result


def _compare(value, limit, *, squared=False):
    observed = _sqrt_metric(value) if squared else _metric(value)
    exact = value <= (_bounded(limit**2) if squared else limit)
    # Zero is exact here, not an arithmetic/conversion fallback.
    if value and (observed <= _metric(limit)) != exact:
        raise _Unavailable("metric rounding is ambiguous at the tolerance boundary")
    return Status.PASS if exact else Status.FAIL


def _normalized(states, atol, rtol):
    norms = tuple(_norm2(s) for s in states)
    if not all(norms):
        raise _InputError("zero vector is not a pure quantum state")
    error = max(abs(norm - 1) for norm in norms)
    if error > atol + rtol:
        raise _Unavailable(
            "normalized supplied states are required; no renormalization performed",
            {"max_normalization_residual": _metric(error)},
        )
    return _metric(error)


def _trajectory(value):
    if type(value) is not tuple or not 2 <= len(value) <= _MAX_SAMPLES:
        raise _Unavailable("need 2 to256 supplied state samples")
    return tuple(_vector(v) for v in value)


def _tolerances(tolerance):
    if type(tolerance) is not Tolerance:
        raise _InputError("expected a Tolerance declaration")
    atol, rtol = _real(tolerance.atol), _real(tolerance.rtol)
    if atol < 0 or rtol < 0:
        raise _InputError("tolerances must be finite and nonnegative")
    return atol, rtol


def _run(
    name,
    scope,
    inputs,
    tolerance,
    assumptions,
    calculate,
    *,
    normalization_tolerance=_NO_NORMALIZATION,
):
    digest = None
    valid_tolerance = None
    valid_normalization = None
    reference_digest = None
    metrics = {}
    try:
        frozen = _freeze(inputs)
        declared = (
            (tolerance.atol, tolerance.rtol) if type(tolerance) is Tolerance else None
        )
        norm_declared = (
            (normalization_tolerance.atol, normalization_tolerance.rtol)
            if type(normalization_tolerance) is Tolerance
            else None
        )
        digest = _digest(
            (
                "q01",
                name,
                frozen,
                _freeze(declared),
                _freeze(norm_declared),
                assumptions,
            )
        )
        atol, rtol = _tolerances(tolerance)
        valid_tolerance = tolerance
        norm_limits = ()
        if normalization_tolerance is not _NO_NORMALIZATION:
            norm_limits = _tolerances(normalization_tolerance)
            valid_normalization = normalization_tolerance
        status, reason, metrics, reference_digest = calculate(
            frozen, atol, rtol, *norm_limits
        )
    except _InputError as error:
        status, reason = Status.UNKNOWN, "Malformed or unsupported input: " + str(error)
    except _Unavailable as error:
        status, reason = (
            Status.UNKNOWN,
            "Insufficient numerical evidence: " + str(error),
        )
        metrics = error.metrics
    except (ArithmeticError, ValueError) as error:
        status, reason = (
            Status.UNKNOWN,
            "Arithmetic unavailable: " + type(error).__name__,
        )
    return QuantumResult(
        name,
        status,
        reason,
        digest,
        assumptions,
        valid_tolerance,
        MappingProxyType(dict(metrics)),
        scope,
        reference_digest=reference_digest,
        normalization_tolerance=valid_normalization,
    )


def check_normalization(state, *, tolerance=_DEFAULT):
    """Check |<psi|psi>-1| <= atol+rtol, without normalizing inputs."""

    def calculate(data, atol, rtol):
        norm = _norm2(_vector(data[0]))
        residual = abs(norm - 1)
        status = _compare(residual, atol + rtol)
        if not norm:
            status = Status.FAIL
        return (
            status,
            "Squared-norm residual compared with declared tolerance; no renormalization",
            dict(norm_squared=_metric(norm), normalization_residual=_metric(residual)),
            None,
        )

    return _run(
        "normalization",
        "supplied_two_component_state",
        (state,),
        tolerance,
        ("two-component pure state", "represented input values; no renormalization"),
        calculate,
    )


def check_hermiticity(hamiltonian, *, tolerance=_DEFAULT):
    """Max entry complex-L1 discrepancy from conjugate transpose."""

    def calculate(data, atol, rtol):
        matrix = _matrix(data[0])
        residual = _hermitian_residual(matrix)
        scale = max(_abs1(v) for row in matrix for v in row)
        status = _compare(residual, atol + rtol * scale)
        return (
            status,
            "Conjugate-transpose residual compared with declared tolerance",
            dict(hermiticity_residual=_metric(residual)),
            None,
        )

    return _run(
        "hermiticity",
        "supplied_2x2_hamiltonian",
        (hamiltonian,),
        tolerance,
        ("finite2x2 numerical matrix", "entrywise complex-L1 residual"),
        calculate,
    )


def check_unitarity(operator, *, tolerance=_DEFAULT):
    """Check U-dagger U against I, independently of any Hamiltonian."""

    def calculate(data, atol, rtol):
        matrix = _matrix(data[0])
        columns = tuple(tuple(matrix[i][j] for i in range(2)) for j in range(2))
        residual = max(
            _abs1(
                _sub(
                    _inner(columns[i], columns[j]), (Fraction(int(i == j)), Fraction(0))
                )
            )
            for i in range(2)
            for j in range(2)
        )
        status = _compare(residual, atol + rtol)
        return (
            status,
            "U-dagger U residual compared with identity; no Hamiltonian-evolution claim",
            dict(unitarity_residual=_metric(residual)),
            None,
        )

    return _run(
        "unitarity",
        "supplied_2x2_operator",
        (operator,),
        tolerance,
        ("finite2x2 operator", "no Hamiltonian or propagation law inferred"),
        calculate,
    )


def check_eigenpair(hamiltonian, energy, vector, *, tolerance=_DEFAULT):
    """Residual of a finite nonzero candidate, with amplitude-independent comparison."""

    def calculate(data, atol, rtol):
        matrix, e, phi = _matrix(data[0]), _real(data[1]), _vector(data[2])
        if _hermitian_residual(matrix):
            raise _Unavailable("exactly Hermitian represented Hamiltonian required")
        norm = _norm2(phi)
        if not norm:
            raise _InputError("candidate eigenvector must be nonzero")
        product = _matvec(matrix, phi)
        residual2 = _norm2(
            tuple(_sub(p, _mul((e, Fraction(0)), v)) for p, v in zip(product, phi))
        )
        scale = _bounded(_matrix_scale(matrix) + abs(e))
        unit_residual2 = _bounded(residual2 / norm)
        if not scale and residual2:
            raise _Unavailable("zero residual scale is indeterminate")
        status = _compare(unit_residual2, atol + rtol * scale, squared=True)
        metrics = dict(
            absolute_residual=_sqrt_metric(residual2),
            unit_vector_residual=_sqrt_metric(unit_residual2),
        )
        reason = "Approximate eigenpair residual only; no exact-equality claim"
        if scale:
            metrics["scaled_residual"] = _sqrt_metric(
                _bounded(unit_residual2 / _bounded(scale**2))
            )
        else:
            reason += "; operator-scaled residual undefined (0/0), omitted"
        return status, reason, metrics, None

    return _run(
        "eigenpair",
        "supplied_two_level_eigenpair",
        (hamiltonian, energy, vector),
        tolerance,
        (
            "exactly Hermitian represented H",
            "real E; finite nonzero vector",
            "scale=sum of entry complex-L1 magnitudes plus|E|",
        ),
        calculate,
    )


def check_energy_conservation(
    hamiltonian,
    states,
    *,
    time_independent=None,
    closed_system=None,
    tolerance=_DEFAULT,
    normalization_tolerance=_DEFAULT,
):
    """Compare supplied expectations only; require explicit supported model assumptions."""

    def calculate(data, atol, rtol, norm_atol, norm_rtol):
        if data[2] is not True or data[3] is not True:
            raise _Unavailable(
                "closed_system and time_independent must both be explicitly True"
            )
        matrix, samples = _matrix(data[0]), _trajectory(data[1])
        if _hermitian_residual(matrix):
            raise _Unavailable("exactly Hermitian represented Hamiltonian required")
        norm_error = _normalized(samples, norm_atol, norm_rtol)
        energies = tuple(_inner(s, _matvec(matrix, s)) for s in samples)
        if any(e[1] for e in energies):
            raise _Unavailable("expectation has a nonzero imaginary component")
        initial = energies[0][0]
        deviation = max(abs(e[0] - initial) for e in energies)
        status = _compare(deviation, atol + rtol * abs(initial))
        return (
            status,
            "Raw expectation deviations compared with tolerance; no correct-evolution or coverage claim",
            dict(
                initial_energy=_metric(initial),
                max_energy_deviation=_metric(deviation),
                max_imaginary_expectation=0.0,
                max_normalization_residual=norm_error,
            ),
            None,
        )

    return _run(
        "energy conservation",
        "supplied_two_level_samples",
        (hamiltonian, states, time_independent, closed_system),
        tolerance,
        (
            "closed system and time-independent H require explicit declarations",
            "exactly Hermitian represented H; normalized supplied states",
            "supplied samples only; no execution coverage",
        ),
        calculate,
        normalization_tolerance=normalization_tolerance,
    )


def check_rabi_trajectory(
    omega, times, states, *, tolerance=_DEFAULT, normalization_tolerance=_DEFAULT
):
    """Phase-invariant comparison against a separately computed analytical benchmark."""

    def calculate(data, atol, rtol, norm_atol, norm_rtol):
        frequency, samples = _real(data[0]), _trajectory(data[2])
        raw_times = _sequence(data[1], len(samples))
        points = tuple(_real(t) for t in raw_times)
        if points[0] != 0 or any(b <= a for a, b in zip(points, points[1:])):
            raise _InputError("times must start at zero and increase strictly")
        norm_error = _normalized(samples, norm_atol, norm_rtol)
        references, discrepancies = [], []
        for t, sample in zip(points, samples):
            angle = _bounded(_bounded(frequency * t) / 2)
            if abs(angle) > _MAX_PHASE:
                raise _Unavailable("analytical benchmark phase exceeds1024 radians")
            phase = _metric(angle)
            # This oracle uses only declared frequency/time, never candidate samples.
            reference = (complex(math.cos(phase), 0), complex(0, -math.sin(phase)))
            references.append(reference)
            ref = _vector(reference)
            norm_product = _bounded(_norm2(ref) * _norm2(sample))
            if not norm_product:
                raise _Unavailable(
                    "nonzero normalized states required for ray comparison"
                )
            infidelity = _bounded(
                1 - _bounded(_abs2(_inner(ref, sample)) / norm_product)
            )
            if infidelity < 0:
                raise _Unavailable("negative infidelity in represented arithmetic")
            discrepancies.append(infidelity)
        discrepancy2 = max(discrepancies)
        status = _compare(discrepancy2, atol + rtol, squared=True)
        return (
            status,
            "Ray discrepancies from computed binary64 analytical reference compared with tolerance; no exact-dynamics proof",
            dict(
                max_reference_discrepancy=_sqrt_metric(discrepancy2),
                max_normalization_residual=norm_error,
            ),
            _digest(tuple(references)),
        )

    return _run(
        "Rabi analytical comparison",
        "supplied_rabi_reference_samples",
        (omega, times, states),
        tolerance,
        (
            "hbar=1; H=(omega/2)*sigma_x; psi(0)=(1,0)",
            "closed time-independent two-level model; no supplied Hamiltonian inferred",
            "global phase immaterial; numerical trigonometric oracle, not certified intervals",
            "supplied time/state pairs only; no runtime coverage",
        ),
        calculate,
        normalization_tolerance=normalization_tolerance,
    )
