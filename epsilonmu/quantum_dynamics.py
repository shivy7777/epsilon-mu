"""Supplied-grid observations: central-stencil consistency is not exact dynamics."""

from dataclasses import dataclass, fields
from fractions import Fraction

from . import quantum as q


_SCHEME = "uniform central difference; interiors only; endpoints unchecked"
_ASSUMPTIONS = (
    "hbar=1; explicitly closed, constant exactly Hermitian H",
    "hypothetical exact solution normalized; supplied sample_error is an unverified bound",
    "central stencil has checkerboard null modes; no global correctness or execution coverage",
    "raw vectors have a fixed phase convention; no phase fitting",
)


@dataclass(frozen=True)
class DynamicsResult(q.QuantumResult):
    timestamps: tuple = ()
    fine_timestamps: tuple = ()
    observations: tuple = ()
    hamiltonian_digest: str | None = None
    scheme: str = _SCHEME
    sample_error: int | float | None = None

    def as_record(self):
        result = super().as_record()
        result.update(
            timestamps=list(self.timestamps),
            fine_timestamps=list(self.fine_timestamps),
            observations=[list(row) for row in self.observations],
            hamiltonian_digest=self.hamiltonian_digest,
            scheme=self.scheme,
            sample_error=self.sample_error,
        )
        return result


def _identity(matrix):
    return q._digest(
        tuple(
            tuple(tuple((v.numerator, v.denominator) for v in z) for z in row)
            for row in matrix
        )
    )


def _grid(times, states, na, nr):
    samples = q._trajectory(states)
    if len(samples) < 3:
        raise q._Unavailable("need at least3 samples for an interior central stencil")
    points = tuple(q._real(t) for t in q._sequence(times, len(samples)))
    h = q._bounded(points[1] - points[0])
    if h <= 0 or any(q._bounded(b - a) != h for a, b in zip(points, points[1:])):
        raise q._Unavailable(
            "strictly increasing exactly uniform represented timestamps required"
        )
    q._normalized(samples, na, nr)
    return points, samples, h


def _model(raw_h, closed, constant, error):
    if closed is not True or constant is not True:
        raise q._Unavailable(
            "closed_system and time_independent must be explicitly True"
        )
    matrix = q._matrix(raw_h)
    if q._hermitian_residual(matrix):
        raise q._Unavailable("exactly Hermitian represented H required")
    if error is None:
        raise q._Unavailable("an explicit sample_error bound is required")
    epsilon = q._real(error)
    if epsilon < 0 or epsilon >= Fraction(1, 4):
        raise q._Unavailable(
            "sample_error must be nonnegative and less than1/4 in vector norm"
        )
    return matrix, epsilon


def _residuals(matrix, samples, h):
    rows = []
    factor = (q._bounded(1 / (2 * h)), Fraction(0))
    for j in range(1, len(samples) - 1):
        derivative = tuple(
            q._mul(q._sub(b, a), factor) for a, b in zip(samples[j - 1], samples[j + 1])
        )
        residual = tuple(
            q._sub(q._mul((Fraction(0), Fraction(1)), d), v)
            for d, v in zip(derivative, q._matvec(matrix, samples[j]))
        )
        rows.append(q._norm2(residual))
    return tuple(rows)


def _run(name, inputs, tolerance, normalization_tolerance, calculate):
    detail = {}

    def observed(data, a, r, na, nr):
        return calculate(data, a, r, na, nr, detail)

    base = q._run(
        name,
        "supplied_quantum_grid:q02",
        inputs,
        tolerance,
        _ASSUMPTIONS,
        observed,
        normalization_tolerance=normalization_tolerance,
    )
    values = {f.name: getattr(base, f.name) for f in fields(q.QuantumResult)}
    values["provenance"] = "host_deterministic_supplied_inputs:q02"
    return DynamicsResult(**values, **detail)


def check_schrodinger_residual(
    hamiltonian,
    times,
    states,
    *,
    tolerance=None,
    sample_error=None,
    closed_system=None,
    time_independent=None,
    normalization_tolerance=q.Tolerance(),
):
    """Conditional central-stencil envelope; endpoint and checkerboard blind spots remain."""

    def calculate(data, a, r, na, nr, detail):
        raw_h, raw_times, raw_states, closed, constant, error, _ = data
        matrix, epsilon = _model(raw_h, closed, constant, error)
        points, samples, h = _grid(raw_times, raw_states, na, nr)
        scale = q._matrix_scale(matrix)
        detail.update(
            timestamps=raw_times,
            hamiltonian_digest=_identity(matrix),
            sample_error=error,
        )
        values = _residuals(matrix, samples, h)
        detail["observations"] = tuple(
            (
                raw_times[j],
                q._sqrt_metric(v),
                q._sqrt_metric(q._bounded(v / scale**2)) if scale else None,
            )
            for j, v in enumerate(values, 1)
        )
        maximum = max(values)
        truncation = q._bounded(q._bounded(scale**3) * q._bounded(h**2) / 6)
        uncertainty = q._bounded(epsilon * q._bounded(1 / h + scale))
        metrics = dict(
            max_residual=q._sqrt_metric(maximum),
            truncation_allowance=q._metric(truncation),
            sample_error_allowance=q._metric(uncertainty),
            step=q._metric(h),
        )
        if scale * h > 1:
            raise q._Unavailable(
                "undersampled model scale: S*h>1; central aliasing remains possible below gate",
                metrics,
            )
        if scale and uncertainty >= scale / 4:
            raise q._Unavailable(
                "sample precision insufficient relative to Hamiltonian scale", metrics
            )
        limit = q._bounded(a + r * scale + truncation + uncertainty)
        metrics["acceptance_threshold"] = q._metric(limit)
        status = q._compare(maximum, limit, squared=True)
        return (
            status,
            "Conditional interior central-stencil comparison only; endpoints unchecked and checkerboard modes invisible",
            metrics,
            None,
        )

    return _run(
        "Schrodinger discrete residual",
        (
            hamiltonian,
            times,
            states,
            closed_system,
            time_independent,
            sample_error,
            _SCHEME,
        ),
        tolerance,
        normalization_tolerance,
        calculate,
    )


def compare_refinement(
    coarse_hamiltonian,
    coarse_times,
    coarse_states,
    fine_hamiltonian,
    fine_times,
    fine_states,
    *,
    tolerance=None,
    sample_error=None,
    closed_system=None,
    time_independent=None,
    normalization_tolerance=q.Tolerance(),
):
    """Two-grid agreement only; no asymptotic order or correct-evolution verdict."""

    def calculate(data, a, r, na, nr, detail):
        ch, ct, cs, fh, ft, fs, closed, constant, error, _ = data
        matrix, epsilon = _model(ch, closed, constant, error)
        fine_matrix, _ = _model(fh, closed, constant, error)
        if matrix != fine_matrix:
            raise q._Unavailable("Hamiltonian identities differ")
        cp, coarse, h = _grid(ct, cs, na, nr)
        fp, fine, hf = _grid(ft, fs, na, nr)
        if (
            cp[0] != fp[0]
            or cp[-1] != fp[-1]
            or h != 2 * hf
            or len(fine) != 2 * len(coarse) - 1
            or tuple(fp[::2]) != cp
        ):
            raise q._Unavailable(
                "same interval and exact dyadic timestamp correspondence required"
            )
        if coarse[0] != fine[0]:
            raise q._Unavailable("initial vectors differ; no phase fitting")
        detail.update(
            timestamps=ct,
            fine_timestamps=ft,
            hamiltonian_digest=_identity(matrix),
            sample_error=error,
        )
        # Indices are used only after complete timestamp correspondence is proved.
        differences = tuple(
            q._norm2(tuple(q._sub(x, y) for x, y in zip(c, fine[2 * j])))
            for j, c in enumerate(coarse)
        )
        detail["observations"] = tuple(
            (ct[j], q._sqrt_metric(v), None) for j, v in enumerate(differences)
        )
        metrics = dict(
            max_discrepancy=q._sqrt_metric(max(differences)),
            rms_discrepancy=q._sqrt_metric(
                q._bounded(sum(differences) / len(differences))
            ),
        )
        cr = _residuals(matrix, coarse, h)
        fr = _residuals(matrix, fine, hf)
        shared = tuple(fr[2 * j - 1] for j in range(1, len(coarse) - 1))
        metrics.update(
            coarse_residual=q._sqrt_metric(max(cr)),
            fine_residual=q._sqrt_metric(max(shared)),
        )
        if max(cr):
            metrics["residual_ratio"] = q._sqrt_metric(
                q._bounded(max(shared) / max(cr))
            )
        status = q._compare(max(differences), a + r, squared=True)
        return (
            status,
            "Two-grid raw-vector agreement only; residuals are separate diagnostics, zero denominator ratios omitted; no convergence order or dynamics certification; checkerboard modes remain",
            metrics,
            None,
        )

    return _run(
        "Quantum two-grid agreement",
        (
            coarse_hamiltonian,
            coarse_times,
            coarse_states,
            fine_hamiltonian,
            fine_times,
            fine_states,
            closed_system,
            time_independent,
            sample_error,
            _SCHEME,
        ),
        tolerance,
        normalization_tolerance,
        calculate,
    )
