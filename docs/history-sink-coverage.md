# Verified scalar history sinks (experimental v0.5 development)

This document records the original single-sink PR #7 contract and validation.
The subsequent [dual-history increment](dual-history-verification.md) supports
two distinct components with a combined ordered-stream proof. The single-sink
guarantees below remain; the current host entry point is `history_plans`.

Baseline: merged PR #6, main `150ee4702684d086de6027bbdd723b0774060b93`.
Branch: `dev/v0.5-history-sinks`; version remains `0.5.3.dev0`.

## Purpose and existing behavior

The generic observer already recovers numeric list snapshots and sampled scalar
values. Those observations remain useful within their existing sampled-series
scope. They do not associate every list element with a particular executed append,
loop step, component or invocation. Repeated scalar observations may be deduplicated.
Matching list lengths or child-generated counters cannot establish a complete
history. This increment adds a separate host-checked append-history contract.

## Supported subset

```python
history = []
x = 0.0
v = 0.5
dt = 0.125
for i in range(4):
    x = x + v * dt
    history.append(x)
```

The first subset requires one module-level, built-in empty list and one top-level
literal-range loop with 1–256 iterations. The sole append is unconditional, is the
last body statement, and takes one bare scalar binding updated in that step.
Body statements occupy distinct single source lines. State updates are supported
native scalar assignments/augmented assignments; helper calls may use the existing
closed helper-function contract. Initializers must establish closed native scalar
values. Only harmless constant expressions/pass may follow the loop.

Multiple sinks, aliases, captured methods, rebinding, other container references
or mutation, imports/opaque initialization, conditional/skipped appends, early
termination, nested execution, nonliteral bounds, extend, expression arguments,
same-line statements and appending before the update remain unsupported. In this
initial subset negative range bounds/steps expressed as unary AST expressions
also abstain. Existing numeric replay/operator and work budgets still apply.

## Mechanism and independent evidence

`history_coverage.history_plans` validates container binding and source structure,
then reuses `helpers.expand_helpers` and `transition.apply_step`/`scalar` for bounded
native Python replay. It derives the ordered expected values, step ordinals,
range indices, source line and component. Expected values stay in the parent;
the child receives only the locations/names needed for observation. No general
interpreter, external dependency or rewritten simulation execution is introduced.

`_looptrace.LoopTrace.observe_history` observes the original source before append
and at its next line/return boundary. It requires an actual built-in list, the
same container object, exactly one added element, an unchanged prefix, and an
appended value matching the pre-append scalar binding. It records one event per
step, including repeated equal values. The existing loop observer supplies actual
frame invocation IDs. Helper expansion cannot create an observed append event.

`_probe` adds `history_events` to the trace only when that observation was planned.
`trace_validation.validated_trace` retains strict protocol/coherence checks.
`history_coverage.verified_history` additionally requires successful non-timeout
execution, matching run/source identity, and exact ordered event agreement with
the independent host schedule and native values. Numeric types must agree;
float hexadecimal representations distinguish signed zero. Neither count matching
nor a child completion flag is independently sufficient.

## Data and scientific scope

`VerificationReport.histories` contains only verified `HistoryObservation` records:
native values, execution-step ordinals, actual range indices, append source line,
and host-assigned `EvidenceIdentity`. The scope is
`block:<line>/history:<name>/component:<state>/invocation:1`, with
`execution_coverage=source_schedule_and_values`.

Step ordinals and range indices establish iteration-to-observation mapping. They
are not a claim about physical elapsed time or an independently inferred physical
timestep. Timestep refinement retains its existing separate role/duration guards.

The deterministic `finite history: <name>` check uses these actual verified values.
PASS certifies completeness and finiteness only for the stated append history.
Empty histories and unsupported/unrepresentable values yield UNKNOWN, with no
verified history record. Values are not filled in from predictions or converted
to fabricated zero/infinity. Native integers remain exact in verified records;
integers whose magnitude cannot be represented as a finite binary64 value remain
outside this initial history contract. Actual nonfinite witnesses still support
the existing sampled-nonfinite FAIL, even when history certification is unavailable.

Missing/truncated traces, coherent omissions, malformed metadata and mismatched
values/identity produce UNKNOWN and `measurement_available=False`. New findings
append after existing findings to preserve earlier evidence ordering/IDs. Existing
reporter predicates cannot treat a history UNKNOWN or a legacy sampled-series PASS
as complete-history certification. A finite-history PASS alone does not make the
pipeline overall VERIFIED or certify global trajectory finiteness.

Legacy recovered energy histories keep their existing candidate-sample scope;
their reason now explicitly excludes complete-history certification. The existing
restoring-direction execution schedule still excludes append calls. A new history
certificate does not upgrade that separate relationship from UNKNOWN. Multiple
energy sinks, cross-series conservation alignment and arbitrary simulation control
flow are not covered by this increment.

This assumes trusted simulations and the native Python arithmetic environment
used by the host and child. It does not authenticate malicious Python or establish
a security sandbox. It does not certify a physical law, continuous-time behavior,
unsampled intermediate states or universal scientific correctness.

## Test-first evidence and review

- Initial new suite: **34 failed in 4.42s** before production changes, including
  positive source/step/value association and helper execution cases.
- Two additional boundary controls reproduced PASS for a Boolean schema version
  and a failed process carrying a stale trace: **2 failed, 34 deselected in .77s**.
  Reusing the strict existing validator and successful-run gating corrected both.
- Initial legacy focused run: **2 failed, 209 passed in 21.85s**. Prepending the new
  history finding shifted established evidence IDs; appending it after existing
  checks restored those controls without changing assertions. New/history-report
  focused verification then passed **61 in 5.59s**.
- One native read-only scientific reviewer independently found the Boolean-schema
  issue and rechecked its correction, success gating and evidence ordering:
  **36 passed in 4.81s**. No remaining demonstrated blocker in the inspected bounded
  subset. Review did not edit files, run private inputs or run the full suite.
- Final **44 controls passed in 6.16s**. They cover constant histories, integer versus
  float cancellation, signed zero, exact representation, ordering, step/index/line,
  source/component/invocation/run mismatches, coherent omissions, aliases, mutations,
  unsupported control flow, limits, nonfinite observations and reporter abstention.

## Final local validation

Set `PYTHONDONTWRITEBYTECODE=1` in PowerShell from the repository root:

```powershell
.venv-workflow/Scripts/python.exe -m pytest tests/test_history_sinks.py -q -p no:cacheprovider --tb=short
.venv-workflow/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short
.venv-workflow-310/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short
.venv-workflow/Scripts/python.exe -m pytest tests/test_history_sinks.py tests/test_helper_calls.py tests/test_refinement_roles.py tests/test_execution_provenance.py tests/test_trace_completeness.py tests/test_observation_coverage.py tests/test_observation.py tests/test_identity_integrity.py tests/test_evidence_reporting.py tests/test_numeric_transition.py tests/test_state_transition.py tests/test_verification_numeric_boundaries.py -q -p no:cacheprovider --tb=short
uv lock --check
.venv-workflow/Scripts/ruff.exe check epsilonmu tests evaluation
.venv-workflow/Scripts/ruff.exe format --check tests/test_refinement_roles.py tests/test_helper_calls.py epsilonmu/helpers.py tests/test_history_sinks.py epsilonmu/history_coverage.py
git diff --check
```

- Complete public suite: **475 passed in 55.53s on Python 3.12.10**;
  **475 passed in 56.49s on Python 3.10.22**. All 431 earlier controls remain intact.
- Focused scientific/provenance/integration suite: **333 passed in 29.80s**.
  Counts overlap; do not sum these as distinct controls.
- Lock consistency passed (31 records); selected Ruff and five-file formatting
  passed on both interpreters; whitespace checks passed.
- `uv build --offline --wheel --out-dir <temporary-directory>` passed. The wheel
  has 41 entries; archive integrity and packaged observer/proof/pipeline byte
  comparisons passed. It was not installed or published.

Coverage percentage and static typing remain unmeasured: coverage/pytest-cov and
mypy/pyright are absent from the existing locked environments. No dependencies
were added. Only existing Git LF/CRLF warnings occurred during final checks.
Remote CI/target deployment were not run for this uncommitted increment.
Historical seven-control evaluation remains **PENDING — APPROVED RUNNER UNAVAILABLE**.

Changed files: `epsilonmu/history_coverage.py`, `epsilonmu/_looptrace.py`,
`epsilonmu/_probe.py`, `epsilonmu/trace_validation.py`, `epsilonmu/pipeline.py`,
`tests/test_history_sinks.py`, `.github/workflows/public-ci.yml`, `README.md`,
`CHANGELOG.md`, `docs/workflow-improvements.md`, and this document.
Main, other worktrees and global/repository instructions are preserved. The index
is empty; AGENTS.md remains untracked. Nothing was committed or published.

Recommended next step: bounded independent review of the new proof/observer boundary.
A later increment can consider two explicitly aligned scalar histories with their
own adversarial pairing tests, before permitting conservation conclusions over them.
