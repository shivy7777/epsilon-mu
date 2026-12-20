# Quantum Foundations Q0.1 (experimental)

Baseline: merged PR #8, `0b1f8e25d55385390d26df551978e03605caea9a`.
Branch: `dev/quantum-foundations-q01`. Package version remains `0.5.3.dev0`.

## Interfaces and scientific assumptions

The interface/scope proposal was documented here before production implementation;
separate state-normalization tolerances were added after a reproduced review defect.

The new `epsilonmu.quantum` module checks explicitly supplied numerical evidence.
It does not execute simulations, infer execution coverage, or modify the classical
AST/history pipeline. It reuses `verification.Status` (PASS, FAIL, UNKNOWN).
No additional status categories or dependencies are proposed.

Public interfaces, each returning an immutable `QuantumResult`:

- `check_normalization(state, *, tolerance=Tolerance())` checks a two-component
  pure state's squared norm; invalid states are never silently normalized.
- `check_hermiticity(hamiltonian, *, tolerance=Tolerance())` compares the matrix
  against its conjugate transpose, independently of its eigenvalues.
- `check_unitarity(operator, *, tolerance=Tolerance())` checks the supplied
  operator's conjugate-transpose product against identity. It accepts no
  Hamiltonian and cannot certify Hamiltonian-specific evolution.
- `check_eigenpair(hamiltonian, energy, vector, *, tolerance=Tolerance())`
  reports absolute Euclidean residual and a scale-aware residual. A finite,
  nonzero candidate vector is required; scaling a wrong vector toward zero
  must not make it pass. This initial quantum check requires exactly Hermitian
  represented input and real energy.
- `check_energy_conservation(hamiltonian, states, *, time_independent=None,
  closed_system=None, tolerance=Tolerance(), normalization_tolerance=Tolerance())`
  requires both assumptions explicitly
  True, exactly Hermitian represented input and normalized supplied states.
  It compares raw expectations without renormalizing the supplied states.
- `check_rabi_trajectory(omega, times, states, *, tolerance=Tolerance(),
  normalization_tolerance=Tolerance())` compares
  supplied normalized pure states against a separately calculated analytical
  reference for `H=(omega/2)*sigma_x`, initial state `(1,0)`, and `hbar=1`.
  It uses phase-invariant pure-state discrepancy, so a global phase is immaterial.

`Tolerance(atol=1e-10, rtol=1e-10)` declares finite nonnegative tolerances.
Trajectory checks declare a separate dimensionless normalization tolerance:
loosening an energy-unit or reference discrepancy tolerance must not silently
relax the valid-state precondition. Both declarations are recorded and digested.
Native integers, floats and complex numbers in lists/tuples are the initial input
subset; Boolean and opaque numeric objects are unsupported. State and matrix
dimensions are strictly 2 and 2x2. Trajectories contain 2–256 supplied samples.
Benchmark times start at zero, increase strictly and have bounded phases.

`QuantumResult` records check name, existing Status, reason, immutable input digest,
assumptions, tolerance, residual metrics, provenance and scientific scope. A separate
result type is necessary because classical `CheckResult` identities describe scalar
execution/measurement contracts, not complex supplied matrices or their assumptions.
Quantum findings cannot satisfy the classical reporter's evidence signatures.

Supported inputs are copied into a bounded immutable numerical snapshot before
calculation and hashing. Canonical SHA-256 evidence includes native numeric
type/value (float hexadecimal representations), check name, assumptions, property
tolerance, and any separate normalization tolerance. Mutating the caller's list
afterward does not change the recorded evidence. A malformed but representable
native snapshot still has a digest; opaque objects and over-budget snapshots have
no canonical numerical identity (`input_digest=None`) and cannot produce PASS.
Provenance is `host_deterministic_supplied_inputs:q01`, never fabricated runtime
execution. `as_record()` produces independent plain reporting data; no classical
`EvidenceIdentity` or aggregate VERIFIED conclusion is manufactured.

Finite native values are preserved as exact rational real/imaginary components
while evaluating algebraic input properties. This measures properties of the given
represented numbers; it does not reconstruct candidate Python arithmetic or change
its operation order. Verdict comparisons use bounded exact arithmetic; displayed
residuals use guarded binary64 conversion/square roots. Unsupported arithmetic,
unrepresentable or underflowing nonzero metrics yield UNKNOWN, never fabricated
zero/infinity. Binary64 trigonometric reference values are approximations, not
certified intervals for transcendental functions.

Finite, well-formed inputs violating a tested property yield FAIL. Malformed,
nonfinite, unsupported, insufficient or numerically unresolvable inputs yield
UNKNOWN with a distinct explanation. Passing normalization/energy/unitarity is
never promoted to a general Schrödinger-evolution verdict. Every conclusion covers
only the supplied values/samples; no complete runtime trajectory is certified.

Explicit exclusions: density-matrix input, open systems, Lindblad evolution,
circuits, multi-qubit entanglement, GPU acceleration, arbitrary dimensions and
autonomous quantum experiments. No general quantum simulator is introduced.

## Numerical definitions

Let `a=atol`, `r=rtol`, and `L(z)=abs(Re(z))+abs(Im(z))`. Input integers remain
exact; finite float/complex components are converted to their exact represented
fractions, not rounded through a new float conversion. Native operations in any
candidate simulation are not replayed or reinterpreted by this API.
`rtol` is dimensionless; `atol` has the units of the tested residual. Energy,
eigenpair and Hermiticity absolute tolerances therefore differ in meaning from
dimensionless normalization, unitarity and ray-comparison tolerances.

- Normalization uses `n=<psi|psi>` and `abs(n-1) <= a+r`. A zero vector always
  fails normalization; it is not a quantum state even with a loose tolerance.
- Hermiticity uses `D=max L(Hij-conj(Hji))`, `B=max L(Hij)`, and `D <= a+r*B`.
  A Hermiticity PASS is approximate. Eigenpair and energy prerequisites are stricter:
  represented `H` must be exactly Hermitian; no projection or repair is performed.
- Unitarity uses `D=max L((U-dagger U-I)ij)` and `D <= a+r`. It does not bind `U`
  to a Hamiltonian or elapsed time.
- Eigenpair absolute residual is `R=||H*phi-E*phi||2`. Put
  `S=sum L(Hij)+abs(E)`. The decision is `R/||phi||2 <= a+r*S`, preventing tiny
  amplitudes from hiding a wrong eigenpair. Reported metrics are
  `absolute_residual=R`, `unit_vector_residual=R/||phi||2`, and, when `S>0`,
  `scaled_residual=R/(S*||phi||2)`. For `H=0,E=0` the latter is undefined `0/0`
  and is omitted explicitly. The actual zero absolute/unit-vector residuals still
  establish the within-tolerance eigenpair result. No undefined quotient is zeroed.
- Energy requires explicit `time_independent=True, closed_system=True`, exactly
  Hermitian `H`, finite nonzero states satisfying the separate dimensionless
  normalization tolerance, and 2–256 samples. Raw expectations
  `Ej=<psi_j|H|psi_j>` must be real; `max|Ej-E0| <= a+r*abs(E0)` is tested.
  A zero reference energy therefore uses the declared absolute tolerance.
  Actual maximum normalization error is reported separately. No input is rescaled.
- The Rabi reference evaluates `theta=omega*t/2` from exact represented inputs,
  refuses `abs(theta)>1024` radians, then uses binary64 `cos(theta),-i*sin(theta)`.
  For each independently computed reference `p` and supplied state `s`, it reports
  `d=sqrt(1-|<p|s>|^2/(<p|p><s|s>))`. Both the overlap and cancellation-sensitive
  infidelity are evaluated as exact fractions before the final square root.
  `max(d) <= a+r` is the reference comparison. State normalization has its own
  tolerance. Global phase is ignored, not relative phase. Times start at zero and
  strictly increase; `omega` is real and time/frequency units must be consistent.

The Rabi result also records a separate `reference_digest` of the numerical
reference values, derived only from frequency/times. Changing candidate samples
changes their input digest while retaining the same reference digest. This is a
numerical analytical oracle, not a certified error enclosure for transcendental
functions or a claim of exact physical evolution at zero tolerance.

Limits are 4096 input integer bits, 32768 derived rational bits, snapshot depth6,
4096 snapshot nodes, and at most256 entries per container. Shape constraints remain
2/2x2; the container budget does not widen dimensions. Binary64 metric conversion
rejects overflow and nonzero underflow. Square roots are scaled before conversion
to avoid losing representable roots of unrepresentable squared values. Exact
verdicts that disagree with rounded displayed metric/tolerance comparisons abstain.

## Independent analytical benchmark and adversarial evidence

For `omega=2`, `H=sigma_x`, and `hbar=1`, use times `(0, pi/4, pi/2)` and the
independently known states `(1,0)`, `(sqrt(1/2),-i*sqrt(1/2))`, `(0,-i)`.
The production oracle uses trigonometry; public fixtures use these known quarter
turns and independently derived residuals, with no candidate propagator or LLM
oracle. Expected energy is zero at every sample. Independent global phases are
permitted because these are pure-state rays, not a claim about a phase-fixed vector.

Conjugating that trajectory reverses its relative phase. Norms and energy still
pass; at the middle sample the forward/reversed rays are orthogonal, so direct
reference comparison must FAIL with discrepancy1. A stationary `(1,0)` history
also preserves both invariants while missing the transfer to `(0,-i)`. A real
rotation can preserve norm while failing both energy and reference checks.

Tests additionally cover malformed dimensions/types, NaN/infinity, wrong complex
conjugation, slight nonunitarity, wrong eigenpairs at tiny/huge amplitudes,
unrepresentable and underflowing metrics, exact tolerance boundaries and
cancellation near ray fidelity one. Algebraic/analytical necessary conditions
remain separate scientific claims, with no automatic overall correctness verdict.

## TDD and bounded review

The native Regression Engineer wrote53 public controls and independently derived
their known expectations. Before production, **53 failed in0.99s** for the missing
quantum API; lead-owned numeric boundaries added **14 failures in0.36s**. These were
executed test failures, not collection/setup failures. Initial implementation:
**67 passed in0.26s**.

The read-only Scientific Integrity Reviewer reproduced a false PASS when a loose
energy/reference tolerance also loosened input normalization. Lead regressions
showed **2 failed in0.28s** before the separate normalization-tolerance correction.
The reviewer also identified an undefined zero-operator scaled eigenpair metric
and zero-state bypass under deliberately loose normalization tolerance. Strengthened
controls showed **3 failed in0.25s** before the metric was omitted and nonzero-state
preconditions enforced. One earlier zero-scale test had incorrectly accepted a
zero quotient; correcting that expectation strengthened the evidence contract.

After fixes, the reviewer independently ran the five affected controls:
**5 passed,80 deselected in0.14s**, and probed result metadata/digest changes.
No demonstrated blocker remained in that bounded recheck. Neither agent edited
production, inspected private evaluation material or ran the complete suite.
Regression-review gaps led to additional public metadata/conjugation/input controls.

ECC TDD and verification-loop were applied. The user's no-commit instruction
overrides skill checkpoint commits. Final validation and limitations follow below.

## Validation commands

Run from the repository root in PowerShell; existing locked environments are used.
Use a unique `$env:TEMP` directory for each classical/full run because older
default pytest roots have permission restrictions. No Python version or dependency
was installed for this milestone.

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
.venv/Scripts/python.exe -m pytest tests/test_quantum_foundations.py tests/test_quantum_numeric_edges.py -q -p no:cacheprovider --tb=short
$taskTemp=Join-Path $env:TEMP ('epsilonmu-q01-classical-'+[guid]::NewGuid().ToString('N'))
.venv/Scripts/python.exe -m pytest tests/test_dual_history.py tests/test_history_sinks.py tests/test_helper_calls.py tests/test_refinement_roles.py tests/test_execution_provenance.py tests/test_trace_completeness.py tests/test_observation_coverage.py tests/test_observation.py tests/test_identity_integrity.py tests/test_evidence_reporting.py tests/test_numeric_transition.py tests/test_state_transition.py tests/test_verification_numeric_boundaries.py -q -p no:cacheprovider --tb=short --basetemp $taskTemp
$taskTemp=Join-Path $env:TEMP ('epsilonmu-q01-full310-'+[guid]::NewGuid().ToString('N'))
.venv/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short --basetemp $taskTemp
$taskTemp=Join-Path $env:TEMP ('epsilonmu-q01-full312-'+[guid]::NewGuid().ToString('N'))
.venv-workflow/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short --basetemp $taskTemp
uv lock --check --offline
.venv/Scripts/ruff.exe check epsilonmu tests evaluation
.venv/Scripts/ruff.exe format --check tests/test_refinement_roles.py tests/test_helper_calls.py epsilonmu/helpers.py tests/test_history_sinks.py tests/test_dual_history.py epsilonmu/history_coverage.py epsilonmu/quantum.py tests/test_quantum_foundations.py tests/test_quantum_numeric_edges.py
.venv-workflow/Scripts/ruff.exe check epsilonmu tests evaluation
.venv-workflow/Scripts/ruff.exe format --check tests/test_refinement_roles.py tests/test_helper_calls.py epsilonmu/helpers.py tests/test_history_sinks.py tests/test_dual_history.py epsilonmu/history_coverage.py epsilonmu/quantum.py tests/test_quantum_foundations.py tests/test_quantum_numeric_edges.py
uv build --offline --wheel --out-dir <unique-temporary-directory>
git diff --check
```

The benchmark was also executed directly in Python 3.10: correct reference PASS,
maximum ray discrepancy `6.123233995736766e-17`; energy PASS, maximum deviation0.
Reversed-phase energy PASS but reference FAIL, discrepancy1. Stationary states
conserve energy but reference FAIL. Its JSON artifact retains all result records,
input digests and the independent numerical reference digest.

## Final validation and readiness

- Quantum controls: **85 passed in0.30s** on Python 3.10.22.
- Existing focused scientific-integrity controls: **379 passed in48.63s**.
- Complete public suite: **606 passed in82.72s on Python 3.10.22** and
  **606 passed in79.10s on Python 3.12.10**. All 521 earlier public tests are
  unmodified and passing. Counts overlap; do not sum them as distinct controls.
- Lock consistency passed offline (31 records); Ruff selected correctness and
  nine-file formatting passed in both existing environments. No lockfile,
  package version or dependency declaration changed.
- Offline wheel build passed. The archive has42 entries, valid CRCs and an exact
  byte match for the validated quantum module. It was not installed or published.
- `git diff --check`, new-file whitespace and local Markdown-link checks passed.
  A scoped eight-file check found zero credential-pattern hits or unrelated files.
  Existing Git LF/CRLF warnings occurred; no final environment failures remained.
- Coverage/pytest-cov and mypy/pyright are unavailable in the existing environment;
  percentage coverage and static typing are **unmeasured**. Remote CI has not run.
  Target deployment acceptance is not applicable to this uncommitted local API.

Changed files: `epsilonmu/quantum.py`, `tests/test_quantum_foundations.py`,
`tests/test_quantum_numeric_edges.py`, `.github/workflows/public-ci.yml`,
`README.md`, `CHANGELOG.md`, `docs/workflow-improvements.md`, and this document.
Existing classical production/tests, main, other worktrees, global instructions,
and untracked AGENTS.md are preserved. The index is empty. No commit, push,
pull request, merge, tag, deployment or publication was performed.

Ready for independent Gemini review of this bounded increment. Passing sampled
reference comparison does not prove continuous-time dynamics, a general
Hamiltonian propagator, or correctness of the process that supplied the samples.

Further extension points require separate contracts: general-H propagation
comparison, certified reference intervals, additional finite dimensions and
execution-backed complex observations. None are implemented here. Historical
seven-control independent evaluation remains **PENDING — APPROVED RUNNER UNAVAILABLE**.
