# Quantum dynamics Q0.2 (experimental)

Base: merged PR9 `077dc289327d6e4b381d0e7dc62fdc77fb2fef70`.
Branch: `dev/quantum-dynamics-q02`; package version remains0.5.3.dev0.

## Contract proposed before implementation

`epsilonmu.quantum_dynamics.check_schrodinger_residual(H,times,states,...)`
uses the Q0.1 immutable input snapshot, exact complex rational arithmetic,
normalization, Hermiticity, tolerance, digest and Status infrastructure.
`compare_refinement(coarse_H,coarse_times,coarse_states,fine_H,fine_times,fine_states,...)`
compares two supplied grids without executing a candidate solver.
Results extend QuantumResult with immutable timestamps, located observations,
Hamiltonian identity and difference scheme; this is not a competing evidence model.

Initial subset: exactly Hermitian represented2x2 constant H, hbar1, closed system
explicitly declared; finite normalized two-component native numerical states.
Uniform grids are checked in exact represented arithmetic, not guessed from
rounded differences. Nonuniform grids are unsupported. Central differences use
only interior points: `(psi[j+1]-psi[j-1])/(2*h)`. Endpoints are supplied but their
equation residuals are not checked. Arrays have3–256 samples.

Acceptance requires an explicitly supplied property Tolerance and `sample_error`,
a declared upper bound epsilon on the Euclidean error of EACH supplied state
relative to ONE COMMON hypothetical exact normalized solution of the declared H:
`max_j ||supplied_j-psi_exact(t_j)||_2 <= epsilon`. It is not a squared-norm bound,
nor permission to choose a different exact solution at each timestamp. It is an assumption,
not evidence supplied by a solver-reported residual. Default missing declarations
produce UNKNOWN. Normalization has its own Q0.1 tolerance.

Let S be the sum of complex-L1 magnitudes of H entries (an operator-norm upper
bound). Under the stated constant-H unitary model, the exact solution has third
derivative norm at most S^3, giving central-difference truncation allowance
`S^3*h^2/6`. Sample errors contribute at most `epsilon*(1/h+S)` to the equation
residual. The additional user comparison budget is `atol+rtol*S`. No assertion
is made that the supplied data actually satisfy the declared sample-error bound.
FAIL means the data exceed this conditional envelope; PASS means only that the
discrete stencil does not reject those assumptions. Neither proves a solver or
continuous-time trajectory correct. S*h>1 is conservatively undersampled UNKNOWN.

Refinement requires identical numerical H, physical endpoints and initial vectors,
exact half-step grids, fine count2*N-1 and exact equality of validated shared
timestamps. Correspondence uses those timestamps, not array positions alone.
Report maximum and RMS raw vector discrepancy (phase convention is fixed), plus
separate shared-interior residual changes. No interpolation, phase fitting or
two-level asymptotic-order inference is performed. Agreement PASS is a consistency
observation even if BOTH supplied trajectories have wrong dynamics.

Invariants, stencil consistency, two-grid agreement and Q0.1 analytical reference
agreement remain separate results. Sparse values can conceal arbitrarily wrong
between-sample behavior, even below the chosen model sampling gate. No supplied
sample check establishes execution coverage, global correctness, exact evolution,
or validity outside the supplied interval.

The S*h gate is a conservative exclusion policy, not a Nyquist theorem or proof
that smaller timesteps resolve all supplied dynamics. The sample_error bound must
be below1/4 in dimensionless vector norm; if its residual allowance reaches S/4
for nonzero S, model-scale precision is insufficient and returns UNKNOWN. These
are explicitly conservative policy gates, not claimed rigorous error estimates.
Underflowing/unrepresentable metrics retain Q0.1 UNKNOWN semantics.

For H=0, coarse samples all v=(1,0) and fine samples (-1)^j*v have zero central
residuals and zero shared-time discrepancy. Both sampled checks can PASS despite
wrong fixed-phase dynamics. This checkerboard null mode is an explicit regression.
Likewise a smooth phase oscillation returning to v at every observation can hide
arbitrary between-sample dynamics. No finite sampling check removes this ambiguity.
Raw-vector dynamics comparisons are phase-sensitive, unlike the Q0.1 pure-ray
analytical comparison: a time-dependent global phase changes the fixed-H equation.

`DynamicsResult` subclasses Q0.1 QuantumResult and overrides as_record() to preserve
timestamps, fine timestamps, located (time, residual/discrepancy, scaled-or-None)
observations, Hamiltonian digest, scheme and sample_error. Input digests include
both trajectories, H values, declarations, tolerances and scheme from the same
frozen snapshot used for calculation. No candidate-supplied residual is consumed.
Zero-scale residual normalizations and zero-denominator residual ratios are omitted
or None; no stabilizing epsilon or fabricated zero is substituted.

## Numerical observations and independent controls

For H=sigma_x (omega2), times j/32, j=0..8 and supplied analytical states
`(cos(t),-i*sin(t))`, the host maximum interior residual is
`0.00016275246956572973`. The independently derived exact-solution expression is
`1-sin(h)/h`; the conservative truncation allowance is `0.0013020833333333333`.
At h=1/64 the maximum is `0.00004068960746455364`. At shared interior timestamps,
the fine/coarse residual ratio is `0.250009155455686`. This is an observation
consistent with the stencil's truncation behavior, not an asymptotic-order finding
about a candidate solver. Exact analytical samples agree at shared timestamps,
so both maximum and RMS vector discrepancy are zero.

Reversed-phase samples `(cos(t),+i*sin(t))` have known interior residual
`1+sin(h)/h`, observed `1.999837247530435`, and FAIL the conditional envelope.
Their normalization and energy checks PASS; Q0.1 analytical comparison FAILS.
Two stationary normalized trajectories under nonzero H agree perfectly across
grids (agreement PASS), while the separate equation-residual check FAILS.

The native Regression Engineer independently derived these expressions and wrote
45 public controls before production: **45 failed in0.10s** for the missing API.
The first integrated run had14 failures and31 passes because the positive fixture
omitted the explicitly required model declarations. Correcting the fixture (not
its assertions) produced45 passes; two additional missing-declaration controls
bring the Q0.2 total to47. Combined with85 unmodified Q0.1 controls:
**132 passed in0.28s**. Existing classical integrity controls:
**379 passed in30.27s**.

The read-only scientific reviewer verified the sign, conditional bound, shared
timestamp mapping, residual indexing, RMS, input identity and serialization, and
identified the checkerboard limitation above. A bounded independent recheck of
alias/refinement cases passed **3 tests,44 deselected in0.07s**. No demonstrated
mathematical or evidence-handling defect remained in the inspected subset.

ECC TDD and verification-loop were applied with no checkpoint commits, as requested.
Existing Python3.10.22 and3.12.10 locked environments were used. No dependency or
version change is required. Coverage/pytest-cov and mypy/pyright are unavailable;
coverage percentage and static typing remain unmeasured.

## Validation commands

From C:\EpsilonMu, PowerShell (`PYTHONDONTWRITEBYTECODE=1`):

```powershell
.venv/Scripts/python.exe -m pytest tests/test_quantum_dynamics.py tests/test_quantum_foundations.py tests/test_quantum_numeric_edges.py -q -p no:cacheprovider --tb=short
# Each full run uses a new temporary fixture root.
$taskTemp=Join-Path $env:TEMP ('epsilonmu-q02-full310-'+[guid]::NewGuid().ToString('N'))
.venv/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short --basetemp $taskTemp
$taskTemp=Join-Path $env:TEMP ('epsilonmu-q02-full312-'+[guid]::NewGuid().ToString('N'))
.venv-workflow/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short --basetemp $taskTemp
uv lock --check --offline
.venv/Scripts/ruff.exe check epsilonmu tests evaluation
.venv/Scripts/ruff.exe format --check epsilonmu/quantum_dynamics.py tests/test_quantum_dynamics.py
.venv-workflow/Scripts/ruff.exe check epsilonmu tests evaluation
.venv-workflow/Scripts/ruff.exe format --check epsilonmu/quantum_dynamics.py tests/test_quantum_dynamics.py
uv build --offline --wheel --out-dir <unique-temporary-directory>
git diff --check
```

The focused classical command used the13 existing integrity modules recorded in
the Q0.1 validation procedure. No private evaluation cases were accessed. Historical
seven-control evaluation remains PENDING — APPROVED RUNNER UNAVAILABLE.

Q0.3 could add independently justified endpoint/alternative stencils and stronger
reference/alias diagnostics, with new evidence contracts. Neither an unimplemented
stencil nor three-level convergence order is inferred by this milestone.

The residual API does not impose a particular initial state: a different normalized
initial state can solve the same equation. Refinement requires the two initial
vectors to agree; a specified Rabi initial condition belongs to the separate Q0.1
reference check. Global constant phases are not fitted in raw-vector refinement.

## Final results and repository state

- Complete public suite: **653 passed in49.09s on Python3.10.22** and
  **653 passed in48.90s on Python3.12.10**. All606 previous controls are unchanged.
- Combined quantum tests: **132 passed in0.28s** (47 Q0.2,85 Q0.1).
- Focused classical scientific-integrity tests: **379 passed in30.27s**.
  These counts overlap; do not add them as distinct tests.
- Offline lock consistency passed (31 records). Ruff correctness and applicable
  formatting passed on both interpreters. Offline wheel build passed with43 entries,
  valid CRCs and byte-identical packaged Q0.2 source. No dependency changes.
- Whitespace and local documentation links pass. Coverage percentage/static typing
  remain unmeasured; remote CI was not run. No final environment failure occurred.

Seven intended files: `epsilonmu/quantum_dynamics.py`,
`tests/test_quantum_dynamics.py`, this document, `README.md`, `CHANGELOG.md`,
`.github/workflows/public-ci.yml`, `docs/workflow-improvements.md`.
Existing classical/Q0.1 code/tests, version0.5.3.dev0, AGENTS.md, global instructions,
main and other worktrees are preserved. All changes are uncommitted; no publication
action occurred. Ready for bounded independent Gemini review with the stated
sampling, conditional-accuracy and convergence limitations.
