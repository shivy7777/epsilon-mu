# Quantum benchmarking Q0.3

Branch: `dev/quantum-benchmarking-q03`; base merged PR #10,
`72b9bc8a8cc96bad85cb7c8bb6116c8102c7ade6`. Version remains `0.5.3.dev0`.
No dependencies were changed or installed. All work remains experimental.

QuTiP is not installed in the existing environment. Current official stable
installation guidance requires Python3.12+, so it is not a backend usable across
this project's Python3.10/3.12 baseline without choosing and separately approving
an older release and dependencies. No installation was attempted.
Source: https://qutip.readthedocs.io/en/stable/installation.html
The analytical backend is available; independent numerical QuTiP comparisons
remain unavailable rather than fabricated. Numerical closed forms are binary64
references, not exact-evolution or interval-certified proofs.

The new reference record freezes model/parameters, Hamiltonian, initial state,
interval/timestamps, backend/version/solver/configuration and samples. Comparison
regenerates that reference from its model declaration before accepting the record.
Candidates cannot establish provenance by supplying their own residuals/reference
samples. All comparisons cover supplied sample points only; aliasing remains.

## Models and numerical contract

`epsilonmu.quantum_benchmarking.generate_reference` supports 2..256 strictly
increasing timestamps, elapsed from the first timestamp, with hbar=1:

- `rabi`, parameters `(omega,)`: H=(omega/2) sigma_x, initial (1,0).
- `diagonal`, parameters `(E0,E1)`: H=diag(E0,E1), normalized initial (alpha,beta).
  Each amplitude acquires its own exp(-i E t) factor. Common energy offsets remain
  present because they change raw-vector phase.
- `mixed_pauli`, parameters `(a,b)`: H=a sigma_x+b sigma_z. Since H squared equals
  (a squared+b squared) I, U=cos(r t) I-i sin(r t) H/r, r=hypot(a,b). At r=0
  the state remains unchanged; no division-by-zero fallback is invented.

The backend is `analytical:q03-formula-v1`. Phase arguments are bounded to1024
radians, native numerical inputs and existing rational budgets are required,
and underflow/unrepresentable metrics abstain. Exact integer H entries remain
integers. An unrepresentable nonintegral half-frequency is rejected. Formula
evaluations use binary64 math-library trigonometry with no interval error bound.
Regeneration proves reference consistency, not independent numerical accuracy.
Tests separately check quarter turns, component exponentials and H squared=25I.

`compare_reference` snapshots inputs, regenerates the frozen reference and checks
all samples, metadata and digest. Wrong H, initial vector (including phase),
timestamps, length/dimensions or changed backend/version/configuration yield
UNKNOWN. It preserves input/reference digests, assumptions, separate property and
normalization tolerances, scope, Q0.3 provenance and immutable canonical JSON
of H/initial/grid/parameters. Supplied-input identity does not attest solver
execution. These records cannot substitute for classical runtime evidence.

Primary status concerns **raw sampled-vector agreement only**, at unit-state
threshold atol+rtol. Separately reported metrics are maximum/RMS Euclidean vector
distance, maximum physical-ray distance sqrt(1-|overlap| squared/(norm1 squared
norm2 squared)), maximum squared-norm error and energy deviation from the first
sample. Rational squared distances survive until bounded square-root conversion.
Ray geometry does not modify the candidate. No normalization, interpolation,
phase fitting or missing-sample replacement occurs. Raw and ray verdicts may
differ under a time-dependent global phase.

Invalid normalization makes comparison UNKNOWN but retains the measured norm
error and a normalization diagnostic. Energy and Q0.2 equation diagnostics are
separate findings, not votes. Optional `sample_error` defaults to None, making
residual evidence UNKNOWN unless the caller declares that unverified bound.
Nonuniform/undersampled grids, endpoint and checkerboard blind spots retain
Q0.2's limitations. Reference agreement does not establish the sample-error bound.

## Investigation adapter

The classical planner expects files and relationships; supplied quantum arrays
have different evidence semantics. A minimal adapter leaves that contract intact.
Read-only `CAPABILITIES` registers nine functions under `quantum.`: normalization,
hermiticity, unitarity, eigenpair, energy, rabi_reference, schrodinger_residual,
refinement and reference_comparison.

`select_capabilities(goal, available)` recognizes normalization_drift,
incorrect_hamiltonian, numerical_instability and wrong_dynamics. It selects only
allowlisted actions whose explicit argument dictionaries bind to the verifier.
Each verifier still validates scientific evidence. `execute_investigation` makes
one pass; only literal True from `authorize(name)` permits each action. Unknown
goals execute nothing. Trusted caller-supplied policy/inputs are assumed; no LLM,
autonomous loop, multi-agent framework or model authority is added.

## Public engineering benchmark

Run `python -B -m evaluation.quantum_benchmark`; JSON goes to stdout, so redirect
outside the source tree. Fourteen reproducible, deliberately injected public
cases exercise three correct analytical models, a separate RK4 candidate, coarse
Euler, excessive timestep, reversed H, wrong relative phase, norm drift,
stationary norm-preserving dynamics, time-dependent energy-preserving global
phase, sparse aliasing, identical wrong refinements and H mismatch.
This is not blind evaluation or independent scientific ground truth.

Most cases use H=sigma_x, 33 dyadic timestamps on [0,0.5]. Comparison tolerance
is1e-8+1e-8; normalization uses Q0.1 defaults. Residual sample_error=1e-8 is an
explicit **unverified premise**, not measured solver error. Euler h=2 is the
large-step case; sparse samples at0,2*pi,4*pi alias stationary wrong dynamics.
Records retain input digests, model/solver configuration, independent claim
statuses, expected statuses, discrepancies, Python version and total runtime.

Measured on CPython3.10.22:14cases,0.564seconds,58claim-specific checks:

| Claim | Checks | Detected FAIL | False PASS | False FAIL | UNKNOWN |
|---|---:|---:|---:|---:|---:|
| Norm/energy invariants | 28 | 4 | 0 | 0 | 3 |
| Conditional residual | 14 | 5 | 0 | 0 | 4 |
| Sampled reference | 14 | 5 | 0 | 0 | 4 |
| Two-grid agreement | 1 | 0 | 0 | 0 | 0 |
| Capability selection | 1 | 0 | 0 | 0 | 0 |

All58 scoped expectations matched; there is no combined scientific accuracy
score. UNKNOWN is distinct from detection. Valid invariant PASS on wrong dynamics
and agreement PASS on identical wrong grids are not false PASS for other claims.
The runner also counts any unexpected status, including expected abstentions.

| Candidate | Reference | Maximum discrepancy | RMS discrepancy |
|---|---|---:|---:|
| Three analytical models | PASS | 0 | 0 |
| Independent candidate RK4 | PASS | 2.484e-10 | 1.445e-10 |
| Reversed H | FAIL | 0.958851 | 0.567021 |
| Wrong relative phase | FAIL | 0.678010 | 0.400945 |
| Stationary wrong dynamics | FAIL | 0.494808 | 0.289053 |
| Extra time-dependent global phase | FAIL | 0.494808 | 0.289053 |
| Sparse alias | Sampled PASS only | 4.899e-16 | 3.162e-16 |

Euler/norm-drift comparisons are UNKNOWN while normalization FAILs. H mismatch
is UNKNOWN. Sparse residual is UNKNOWN. Identical wrong refinements agree (PASS)
while their equation/reference checks FAIL; agreement is not accuracy.
`evaluation.quantum_benchmark.investigation_demo()` selects and explicitly
authorizes four checks for reversed-sign dynamics. Endpoint normalization and
sampled energy PASS, residual/reference FAIL. No LLM or causal certification is used.

## TDD, review and validation

33 tests failed before the module existed. A tolerance regression exposed and
preceded correction of a double-squared comparison limit. Two runner regressions
preceded correction of misnamed adapter evidence arguments. Independent native
scientific review reproduced rounded H metadata at omega=2**54+2; its regression
failed before exact half-integer metadata was preserved. The regression engineer
also checked approval gates, metadata tampering, phase bounds and diagonal offsets.
Original scientific tests were not weakened or modified.

Final validation (no full suite was repeated):

| Command/scope | Actual result |
|---|---|
| `.venv/Scripts/python.exe -B -m pytest tests -q -p no:cacheprovider --basetemp=<unique temporary directory>` | Python3.10.22:704passed,104.06s |
| `.venv/Scripts/python.exe -B -m pytest tests/test_quantum_benchmarking.py tests/test_quantum_benchmark_runner.py tests/test_quantum_foundations.py tests/test_quantum_numeric_edges.py tests/test_quantum_dynamics.py -q -p no:cacheprovider` | 183passed,1.20s |
| Same five quantum files under `.venv-workflow/Scripts/python.exe` | Python3.12.10:183passed,1.15s; full3.12suite not repeated |
| Focused classical/scientific compatibility below, Python3.10 | 409passed,75.44s |
| `uv lock --check --offline` | PASS,31resolved records; lock unchanged |
| `python -m ruff check epsilonmu tests evaluation`, both environments | PASS |
| `python -m ruff format --check <CI15-file list>` | PASS; new four-file gate also PASS on3.12 |
| `uv build --offline --wheel --out-dir <temporary directory>` | PASS; wheel CRC and packaged source bytes verified |
| `git diff --check` and new-file whitespace scan | PASS |

The focused409 run used `pytest -q -p no:cacheprovider` with a unique temporary
basetemp on: test_dual_history, test_history_sinks, test_helper_calls,
test_refinement_roles, test_execution_provenance, test_trace_completeness,
test_observation_coverage, test_observation, test_identity_integrity,
test_evidence_reporting, test_numeric_transition, test_state_transition,
test_verification_numeric_boundaries and test_investigation (all under `tests/`,
with `.py` suffix). Quantum tests include51 new Q0.3 controls and132 prior controls.
CI's exact incremental formatting command is in `docs/workflow-improvements.md`.
Repository/global AGENTS hashes, package version, dependency files and existing
production/tests were preserved. Only the nine intended files changed; index
remains empty, AGENTS remains untracked. No publication or remote CI was initiated.

## Limitations and next increment

Only supplied two-level, closed, constant-model samples are covered. No density
matrices, open systems, circuits/multi-qubit verification, arbitrary H, complete
execution coverage, continuous-time proof or convergence order is established.
No security sandbox or general quantum correctness is claimed. Type/coverage
percentages are unmeasured because those tools are not installed. Historical
seven-control independent evaluation remains pending without its approved runner.

Recommended Q0.4: separately authorize an optional Python-compatible QuTiP version
and independent reference-error protocol, then compare all three models with the
public analytical baseline. Full planner integration and advisory LLM demos remain
deferred; neither may broaden the authority of scientific findings.
