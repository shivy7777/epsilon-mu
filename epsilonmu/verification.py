"""Checks operate on declared numerical evidence, never inferred truth."""

from dataclasses import dataclass, field, replace
from enum import Enum
from fractions import Fraction
from math import isfinite
from typing import Sequence


class Status(str, Enum):
    PASS = 'PASS'
    FAIL = 'FAIL'
    WARNING = 'WARNING'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


@dataclass(frozen=True)
class EvidenceIdentity:
    check_type: str = 'unclassified'
    quantity: str = 'unspecified'
    source: str = 'unavailable'
    method: str = 'unspecified'
    scope: str = 'unresolved'
    execution: str = 'unavailable'
    measurement_available: bool = False
    run_id: str = ''
    block_execution: str = 'UNKNOWN'
    invocation: int | None = None
    # Assigned by the host only after independent schedule/trace agreement.
    # Observed events and observer-local completion do not establish coverage.
    execution_coverage: str = 'UNKNOWN'


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: Status
    reason: str
    metrics: dict[str, float] = field(default_factory=dict)
    category: str = 'numerical'
    identity: EvidenceIdentity = field(default_factory=EvidenceIdentity)

    def identified(self, check_type, quantity, source, method, scope, execution, measured=False):
        return replace(self, identity=EvidenceIdentity(check_type, quantity, source, method,
                                                       scope, execution, measured))


_MAX_SAMPLES = 4096
_MAX_INPUT_BITS = 4096
_MAX_DERIVED_BITS = 16384


class _UnsupportedNumeric(ValueError):
    pass


def _exact_numeric(value):
    """Represent declared Python values, without changing simulation arithmetic."""
    if type(value) is int:
        if value.bit_length() > _MAX_INPUT_BITS:
            raise _UnsupportedNumeric('Integer exceeds the 4096-bit arithmetic budget')
        return Fraction(value)
    if type(value) is float and isfinite(value):
        return Fraction.from_float(value)
    raise _UnsupportedNumeric('Need finite native Python integer or float values')


def _bounded_ratio(value):
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > _MAX_DERIVED_BITS:
        raise _UnsupportedNumeric('Derived value exceeds the bounded rational arithmetic budget')
    return value


def _finite_metric(value):
    try:
        result = float(value)
    except OverflowError as exc:
        raise _UnsupportedNumeric('Ratio cannot be represented as a finite float metric') from exc
    if not isfinite(result) or value != 0 and result == 0:
        raise _UnsupportedNumeric('Ratio metric would overflow or underflow; no value substituted')
    return result


def _ratio_decision(value, threshold, *, inclusive):
    """Require exact classification and the serialized float metric to agree."""
    metric = _finite_metric(_bounded_ratio(value))
    limit = _finite_metric(threshold)
    exact_pass = value <= threshold if inclusive else value < threshold
    rounded_pass = metric <= limit if inclusive else metric < limit
    if exact_pass != rounded_pass:
        raise _UnsupportedNumeric('Ratio rounding is ambiguous at the decision threshold')
    return metric, limit, Status.PASS if exact_pass else Status.FAIL


def check_conservation(values: Sequence[float], name: str, tolerance: float = 0.01) -> CheckResult:
    if not 2 <= len(values) <= _MAX_SAMPLES:
        return CheckResult(name, Status.UNKNOWN, 'Need 2 to 4096 finite samples')
    try:
        threshold = _exact_numeric(tolerance)
        if threshold < 0:
            raise _UnsupportedNumeric('Conservation tolerance must be nonnegative')
        samples = [_exact_numeric(value) for value in values]
        reference = abs(samples[0])
        if reference < _exact_numeric(1e-12):
            raise _UnsupportedNumeric('Initial value is too near zero for relative drift')
        delta = max(abs(value - samples[0]) for value in samples)
        drift, limit, status = _ratio_decision(delta / reference, threshold, inclusive=True)
    except _UnsupportedNumeric as exc:
        return CheckResult(name, Status.UNKNOWN, str(exc))
    return CheckResult(name, status,
                       f'Maximum relative drift {drift:.3%}; tolerance {limit:.3%}',
                       {'relative_drift': drift, 'tolerance_ratio': limit})


def check_energy_conservation(kinetic: Sequence[float], potential: Sequence[float], tolerance: float = 0.01) -> CheckResult:
    if len(kinetic) != len(potential):
        return CheckResult('energy', Status.UNKNOWN, 'Kinetic and potential series have different lengths')
    if not 2 <= len(kinetic) <= _MAX_SAMPLES:
        return CheckResult('energy', Status.UNKNOWN, 'Need 2 to 4096 paired energy samples')
    try:
        totals = []
        for k, p in zip(kinetic, potential):
            _exact_numeric(k)
            _exact_numeric(p)
            # Preserve Python rounding and mixed-type semantics for the physical
            # total. Exact arithmetic is only used to compare the resulting data.
            total = k + p
            _exact_numeric(total)
            totals.append(total)
    except (OverflowError, _UnsupportedNumeric) as exc:
        return CheckResult('energy', Status.UNKNOWN, f'Energy sum is unsupported: {exc}')
    return check_conservation(totals, 'energy', tolerance)


def check_linear_momentum(values: Sequence[float], tolerance: float = 0.01) -> CheckResult:
    return check_conservation(values, 'linear momentum', tolerance)


def check_angular_momentum(values: Sequence[float], tolerance: float = 0.01) -> CheckResult:
    return check_conservation(values, 'angular momentum', tolerance)


def check_stability(values: Sequence[float]) -> CheckResult:
    if not values:
        return CheckResult('finite states', Status.UNKNOWN, 'No state samples')
    # Python integers are finite even when they cannot be converted to float.
    if not all(isinstance(v, int) or isfinite(v) for v in values):
        return CheckResult('finite states', Status.FAIL, 'Nonfinite state detected')
    return CheckResult('finite states', Status.PASS, 'All supplied state samples are finite')


def check_convergence(steps: Sequence[float], observables: Sequence[float], tolerance: float = 0.05) -> CheckResult:
    if not 3 <= len(steps) <= _MAX_SAMPLES or len(steps) != len(observables):
        return CheckResult('convergence', Status.UNKNOWN, 'Need 3 to 4096 timestep and observable pairs')
    try:
        exact_steps = [_exact_numeric(value) for value in steps]
        values = [_exact_numeric(value) for value in observables]
        if any(a <= b or b <= 0 for a, b in zip(exact_steps, exact_steps[1:])):
            raise _UnsupportedNumeric('Timesteps must strictly decrease')
        # These are derived verification quantities, not a replay of the target's
        # state updates. Exact binary-input arithmetic avoids inf/inf and finite/inf.
        coarse = abs(values[1] - values[0])
        fine = abs(values[2] - values[1])
        if coarse < _exact_numeric(1e-12):
            raise _UnsupportedNumeric('Coarse difference too small to estimate convergence')
        ratio, _, status = _ratio_decision(fine / coarse, _exact_numeric(0.8), inclusive=False)
    except _UnsupportedNumeric as exc:
        return CheckResult('convergence', Status.UNKNOWN, str(exc))
    return CheckResult('convergence', status, f'Fine/coarse difference ratio {ratio:.3g}', {'ratio': ratio})
