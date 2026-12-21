# Unreleased v0.5 development

Added Q0.3 bounded Rabi, diagonal and mixed-Pauli analytical reference records,
host-checked sampled comparison, and a minimal nine-capability quantum adapter
with explicit per-action authorization. Separate physical invariants, residuals,
reference agreement and refinement claims are exercised by public injected
benchmarks. Reference metadata preserves exact integer Hamiltonian coefficients;
unsupported reference arithmetic abstains rather than inventing measurements.
No classical planner contract or dependencies changed. QuTiP remains unavailable;
binary64 formula agreement is not independent numerical or general dynamics proof.
See `docs/quantum-benchmarking-q03.md` for measured results and limitations.

Added bounded Q0.2 supplied-trajectory central-difference residuals and exact
dyadic refinement agreement using Q0.1 evidence/arithmetic contracts. Separate
conditional truncation/sample-error budgets, interior locations and Hamiltonian
identity preserve conservative scope. Two-grid agreement makes no convergence-order
claim; aliasing remains explicit. See `docs/quantum-dynamics-q02.md`.

Added the experimental Quantum Foundations Q0.1 supplied-input API for bounded
two-level complex states and matrices. Separate normalization, Hermiticity,
unitarity, scale-aware eigenpair, conditional sampled energy and analytical Rabi
reference checks retain immutable input evidence, tolerances and limitations.
Invariant PASS does not establish dynamics. No classical pipeline behavior or
dependencies changed. Validation: 85 quantum controls, 379 existing integrity
controls, and 606 public tests on each of Python 3.10/3.12 passed.
See `docs/quantum-foundations-q01.md` for the contract,
adversarial findings and validation.

Extended bounded history coverage to two distinct updated scalar components and
two unaliased lists with consecutive final appends. A complete host-derived
interleaved schedule and exact runtime observations must agree before per-sink
verification and explicit alignment. Each sink retains its separate identity and
256-sample limit; incomplete/ambiguous pairs abstain. Alignment alone establishes
neither conservation nor global scientific correctness. No physical-law/reporting
eligibility or dependency changes. Validation: 46 new controls, 379 focused tests
and 521 public tests on each of Python 3.10/3.12 passed. Contract and validation:
`docs/dual-history-verification.md`.

Added bounded verified scalar history sinks. A host-derived native Python schedule
and values must agree with original pre/post append observations, including exact
numeric type/representation and source/component/invocation/step identity. One
closed, unaliased list and an unconditional final append are supported; unsupported
or incomplete histories abstain. Verified histories and scoped finiteness remain
separate from legacy sampled-series evidence and restoring-direction coverage.
Validation: 44 new history controls, 333 focused tests and 475 public tests on each
of Python 3.10/3.12 passed. Details and limitations: `docs/history-sink-coverage.md`.

Bounded control-flow expansion connects direct, statically resolved module scalar
helpers to their caller's integration loop. An analysis-only AST view preserves
statement/tuple order, local isolation and original trace locations; simulations
still execute original source with original evidence identity. Host schedules
account for helper frames. Unsupported bindings, effects, branching, recursion
and incomplete coverage abstain. Refinement keeps the helper and fixed duration.
An actual-nonfinite literal now stays outside rational static extraction instead
of crashing it; runtime witnesses retain FAIL. See `docs/helper-control-flow.md`
for exact admission limits, test-first evidence, review and validation.

The ECC quality pass reproduced and corrected three experiment-admission defects:
unscaled loop-else steps, timestep roles leaking from unused functions, and static
pattern captures hiding a rebound `range`. Unsupported else suites now abstain,
role inference is local to the transformed loop, and the shared binding guard
recognizes match capture forms. The CI whitespace gate compares recorded revision
trees rather than an unchanged checkout. Existing assertions and scientific
thresholds remain intact. See `docs/ecc-quality-pass.md` for exact skill availability,
RED/GREEN evidence, final validation and remaining verification gaps.

Bounded equal-duration range-loop refinement now reuses existing timestep roles
instead of requiring the name `dt`. One unambiguous positive finite literal step
can be halved while multiplying the iteration count. Ambiguous roles, changed or
unsupported step definitions, explicit `range` rebinding, and lossy scaling remain unavailable. Agent records
derive the baseline timestep from the admitted halving experiment; measured run
identities and baseline verdicts remain separate. Drift reduction establishes
timestep sensitivity only, not convergence or a correct physical law.

Selectively integrated public CI and uv/Ruff development configuration from the
independent workflow worktree without changing it. The lock matches v0.5.3 metadata;
CI targets public tests on Python 3.10/3.12 with narrow correctness lint and an
incremental formatting gate. Dashboard code/dependencies are excluded. Remote
Actions execution remains unverified until an authorized push; historical
seven-control independent validation remains PENDING — APPROVED RUNNER UNAVAILABLE.

The final local public suite passed 383 tests on both Python 3.10.22 and 3.12.10.
The 18 new refinement controls and expanded 180-test integration group passed;
selected lint, incremental formatting, lock and whitespace checks passed. A
bounded independent review found a shadowed-range duration confound, reproduced
and corrected before these final runs. See `docs/v05-next-segment.md` for scope,
commands and preservation evidence. These are public engineering controls, not
completion of the historical independent evaluation.

# 0.5.3.dev0 (experimental)

Convergence and conservation now derive differences and ratios with bounded exact arithmetic on native integer and finite binary-float inputs. This fixes a false convergence PASS caused by subtraction overflow and a crash on constant integer energy `10**400`. Native Python energy addition is preserved before analysis. Unsupported/nonfinite arithmetic, resource limits, unrepresentable metrics, nonzero metric underflow, and exact/rounded threshold ambiguity yield UNKNOWN without fabricated infinity or zero. README dependency, execution-coverage, and observation-coverage descriptions now match the implementation. Independent release revalidation remains pending.

Final numerical correction validation: 39 new numerical controls, 229 focused scientific-integrity tests, and all 365 public tests passed. The two original release-blocking reproductions now pass. Details and remaining limits are recorded in `docs/final-numerical-correctness.md`; a new independent release-readiness decision has not been made.

Numerical observation coverage now records skipped conversions, unsupported types, size and storage limits, inspection/event limits, interrupted tracing, worker execution, and parent-rejected records. Incomplete sampling cannot establish a finiteness PASS; actual observed nonfinite values still establish FAIL. Recovered finiteness is explicitly scoped to observed numeric bindings, not a complete trajectory. Large finite Python integers are never replaced with synthetic infinity. NumPy-adapter and parent-side conversion overflows no longer escape, and declared integer finiteness does not require a float conversion. Focused validation passed 184 tests; the complete public suite passed 326 tests. See `docs/numerical-observation-coverage.md` for the exact contract and limitations. Independent revalidation remains pending.

Execution-trace coherence is now separated from execution coverage. A bounded host-side AST schedule independently derives expected component/invocation step counts and loop-header counts for literal-range loops, literal Boolean branches, and simple local calls. Missing steps, invocations, or components cannot certify a trajectory merely by reducing matching child counters. Unsupported schedules or mismatches yield UNKNOWN execution and restoring-direction status; observed counts remain diagnostic. This is a trusted-script completeness check, not authentication against a malicious child or a general Python coverage proof.

Scientific reporting now requires the host-assigned `execution_coverage=source_schedule` identity for restoring-direction confirmation or contradiction. Legacy observation-only findings remain unverified, including renamed typed findings. Early termination and interrupted instrumentation cannot certify a trajectory; independently supported runtime errors retain their runtime failure status. The final validation counts and exact contract are recorded in `docs/execution-trace-trust-boundary.md`. Independent revalidation remains pending.

The parent now validates trace schema, source and run identity, completion, component coverage, invocation uniqueness, and step outcome totals before using loop observations for a restoring-direction finding. Incomplete or inconsistent traces yield unknown execution rather than a trajectory verdict. Independent revalidation remains pending.

Oscillator trajectory verdicts now require observed loop execution and matching numeric direction for the cited component and invocation. Static replay alone cannot confirm a trajectory defect. Independent revalidation remains pending.

Fixed a floating-point cancellation that reversed both restoring-direction verdicts. Constant folding preserves Python scalar types and operation order. The reporting layer requires the new bounded numeric replay method before it can confirm a direction defect. Older algebra-only findings remain unverified for that purpose. Independent numerical revalidation is pending.

The restoring-direction check now composes scalar updates in execution order. Its evidence identifies the integration block, component and complete-step method. The initial 12 split-update and related controls reproduced the defect before the fix. All 22 state-transition controls and all 196 public tests passed after hardening. Independent publication revalidation remains pending.

After hardening, the complete public suite passed all 174 tests. The focused integrity suite passed all 17 tests, including independent functions reusing local variable names. Both public oscillator reporting controls passed using mocked model responses.

The initial publication audit passed 153 public tests but reproduced false attribution from a constraint name, masking between components, and unmatched model questions. Host-assigned run and check identities now distinguish declared measurements, inferred candidates, symbolic comparisons and generic bounds. Assessments resolve cited evidence against component and integration-block scope. Standalone and assisted evaluation use a shared versioned final schema and confidence target. Historical scores remain under their original protocol. Historical seven-control independent validation: PENDING — APPROVED RUNNER UNAVAILABLE.

Added evidence-checked diagnoses and deterministic ratio-to-percentage conversion. Energy check records now carry the tolerance used for that check. Reporting distinguishes failed checks, measured refinement outcomes, unsupported assertions and open questions. The two public oscillator regressions exercise the previous false-positive diagnosis and incorrect percentage. Scientific thresholds and governing laws are unchanged.

# 0.5.2.dev0 (experimental)

The researcher observed local Qwen3 8B inference and an approved timestep experiment on the public oscillator. The new terminal synthesis passed mocked integration tests, including contradictory predictions and malformed replies. A live synthesis replay and a blinded comparative reasoning study remain outstanding.

After a measured refinement, agent mode can spend one remaining planning step selecting evidence-linked highlights. The full host-generated summary retains measurements, conflicting assessments and open questions even when a provider omits them or returns an invalid response.

# 0.5.1.dev0

Independent revalidation of this experimental checkpoint passed all 111 public tests. Of seven established synthetic controls, the renamed reversed spring improved from INCONCLUSIVE to FAILED and the other six verdicts held. Independent loopback tests observed zero, one, and two requests when initial approval was denied, retry approval was denied, and both attempts were approved, respectively. The evaluation used a mock planner and assessed restoring direction only in the renamed case. Live-model reasoning, generalization to unseen simulations, and production security remain unvalidated.

Each outbound attempt requires a fresh destination and payload approval. Agent reports distinguish initial observations and checks, contextual reference comparisons, model predictions, and new refinement measurements. The oscillator verifier can check a resolved linear acceleration slope independently of variable names. Reports list checked and unverified registered relationships.

# 0.5.0.dev0

Added opt-in model-assisted scientific investigation with a fixed tool registry, approved actions, evidence-linked predictions and bounded timestep experiments. Deterministic debug remains the default.

# 0.4.0.dev0

Hardened simulation and timestep-refinement environments after synthetic integration identified inherited provider credentials. Usage is now settled per attempt independently of commentary acceptance. Clients can share request, token, estimated cost and deadline limits, with reservations retained for unknown usage. Loopback and mocked checks do not establish live inference compatibility or native credential-store support.

Added optional BYOK and local inference configuration, consented request previews, structured advisory responses, resource limits and provider-reported usage. Deterministic scientific verification remains independent of provider availability.

# 0.3.0 development

Independent validation completed on experimental commit `0c938d0`: 60 public tests passed and four known benchmark outcomes reproduced. Gravitational intent and the cause of oscillator instability remained unresolved. Contextual parameter warnings indicate suspected errors. Validation did not satisfy every criterion.

Successive discrete derivative updates now supply candidate position, velocity and timestep roles. Explicit unit annotations can disambiguate inputs to mechanics checks. Central-field component exponents can be checked independently of coefficient names under stated Newtonian intent. Time-based refinement supports a single increasing literal-bounded clock when both runs take proportionate step counts. Debug reports contextual parameter discrepancies as suspicions.

The initial Git commit declares 0.1.0. The local history contains no separate v0.2 release revision or tag.

The inspection pipeline now records assignment expressions, source lines, dependency edges and model evidence. Mechanics rules compare supported scalar expressions using exact rational arithmetic and SymPy. Static analysis constructs symbolic objects directly from Python AST nodes.

Verification reports a scoped overall outcome. Timestep experiments still run on temporary copies of trusted scripts. Role binding, control flow and unit inference remain partial.
