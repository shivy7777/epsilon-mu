# Bounded dual-history verification

Development branch: `dev/v0.5-dual-history`, based on merged PR #7
`0dc0a5201307e368595123817bd1b80574a57b4c`. Version remains `0.5.3.dev0`.
This is experimental; the historical seven-control independent evaluation remains
**PENDING — APPROVED RUNNER UNAVAILABLE**.

## Purpose and supported pattern

The prior contract rejected all multiple sinks. This increment establishes sample
correspondence for two independently checked scalar histories without treating
equal lengths as execution proof or granting conservation eligibility.

```python
positions = []
velocities = []
x = 0
v = 1.0
for i in range(3, 11, 2):
    x = x + 2
    v = v * 0.5
    positions.append(x)
    velocities.append(v)
```

Expected positions are `(2, 4, 6, 8)`, exact integers; velocities are
`(0.5, 0.25, 0.125, 0.0625)`, native floats. Both histories have steps
`(1, 2, 3, 4)` and range indices `(3, 5, 7, 9)`.

Supported programs satisfy the existing closed-module scalar arithmetic/helper
contract and have one top-level literal-range loop with 1–256 iterations. Two
distinct built-in lists are initialized separately to `[]`. Their sole appends
take two distinct bare scalar bindings updated during that step. Appends occupy
distinct single source lines, are unconditional, consecutive, and last in the
loop body, after every state update. The original single-sink subset remains.
The sink order may be reversed; pairing retains the actual append source order.

## Mechanism and evidence contract

`history_coverage.history_plans` generalizes the existing bounded host replay.
It resolves each container/component and derives each complete native value,
step, range index and append-line schedule. Expected values remain outside the
child plan. Both schedules come from the same replay of one range, so their
lengths agree. This producer invariant is required by combined-stream construction.

`_looptrace.LoopTrace.observe_history` still brackets the original append, verifies
the actual built-in list object, unchanged prefix and one-element growth, and
flushes a pending append before arming the next append. The global budget is
256 times the validated sink count (at most 512 events), retaining 256 per list.
Pure helper expansion supplies analysis/replay only; original functions execute.

`verified_histories` requires the existing strict trace envelope and **exact
ordered agreement of the full interleaved runtime stream** with the host schedule.
Only then does it extract each sink for the existing `verified_history` checks.
Comparing separately filtered streams first would miss swapped append order.
Native numeric type and float hexadecimal representation are significant:
`2` versus `2.0`, `1` versus `True`, and `-0.0` versus `0.0` cannot substitute.

The result contains two separate `HistoryObservation` records and two finite-history
checks, with distinct container/component scopes and append lines. Both retain
host-assigned run/invocation identity and `source_schedule_and_values` coverage.
Successful non-timeout execution and original source digest agreement are required.
`VerificationReport.history_alignment` is a frozen `HistoryAlignment` referencing
those two existing records; it does not duplicate their numeric data or replace
their identities. Alignment requires the same run, block, invocation, complete
steps and range indices. A single verified history leaves alignment `None`.

The small alignment record is needed because two independent observations alone
do not express the cross-stream ordering guarantee. The existing verifier, AST
replay, observer and identity types are reused; no general interpreter is added.

## Abstention and scientific scope

Any incomplete, extra, duplicate, reordered, misassociated or value-mismatched
event makes **both** history checks UNKNOWN and returns no certified histories or
alignment. This all-or-nothing policy intentionally does not salvage the healthy
member of a damaged pair. No missing observation is inferred from host predictions.
Failed-process diagnostics may still make the overall report FAILED while its
history evidence remains UNKNOWN.

Aliases, rebinding, captured methods, mutation, conditional/skipped appends, nested
or multiple loops, more than two sinks, duplicate components/containers, interleaved
state updates, unchanged appended components, same-line statements, unknown range
bindings/schedules and unsupported numeric replay still abstain. Existing range
literal, arithmetic/work-budget, initializer and helper restrictions remain.

Unrepresentable finite integers abstain without fabricated infinity/zero. Genuine
nonfinite observations retain the existing sampled FAIL witness even if neither
history can certify. Native integer arithmetic and Python floating-point operation
order are unchanged. No numerical threshold or scientific reporting gate is widened.

Alignment means correspondence between these recorded samples only. It does not
establish physical timestep/elapsed time, simultaneous continuous-time states,
conservation, a physical model, restoring-direction coverage, unsampled intermediate
finiteness or whole-trajectory correctness. Legacy recovered-series checks remain
separate. Both complete and incomplete pairs leave overall INCONCLUSIVE absent
other substantive evidence; raw model assertions cannot upgrade the scope.
Trusted simulation/native host-child arithmetic assumptions remain; no sandbox.

## TDD, review and validation

User journeys and acceptance criteria were derived from the requested bounded
increment, not an external plan. The new public `tests/test_dual_history.py` first
ran against unchanged production code: **24 failed, 11 passed in 4.51s**. Positive
and adversarial baseline checks failed because no dual history was supported.
Two earlier attempts had 35 setup errors from pre-existing temporary-directory
permissions; these are environment failures, not RED evidence. A unique directory
under `$env:TEMP` resolved them without changing configuration or dependencies.

The initial integrated history run had **1 failed, 78 passed in 12.67s**. The new
test incorrectly expected overall INCONCLUSIVE for a failed process; its expected
overall diagnostic was corrected to FAILED while retaining UNKNOWN/empty history
and no-alignment assertions. Then **79 passed in 12.74s**. All 44 original history
controls and their assertions are unchanged.

Two native read-only agents contributed bounded scientific review and independent
regression design. They checked sequential append boundaries, global/per-sink
budgets, full-stream order and evidence identity. No demonstrated blocker remained
in the inspected subset. Regression review identified stronger equal-value type,
signed-zero, large-integer and reporter controls, added by the lead. Neither agent
edited files, ran private inputs or independently executed the full suite.

ECC `tdd-workflow` and `verification-loop` were applied to this Python/pytest project.
User instructions prohibit checkpoint commits; all changes remain uncommitted.
Coverage percentage/static typing are not claimed without installed tools.

| Guarantee | Public regression evidence | Result |
| --- | --- | --- |
| Separate native values, identities and complete schedules | `test_two_exact_histories_have_separate_identities_and_alignment` | PASS |
| Original helper execution and full 256-step budget per sink | Helper and 1/129/256-step controls | PASS |
| Full-stream order, source/run/component/invocation and sample identity | Missing/extra/duplicate/reordered/misassociated mutations | PASS |
| Exact type, signed zero and native arithmetic | Equal-value representation and cancellation controls | PASS |
| Unsupported structure and numeric gaps abstain | Unsupported-source, malformed-stream and large-integer controls | PASS |
| Nonfinite witness and constrained reporting survive | Nonfinite observation and complete/incomplete reporting controls | PASS |

Final validation on the integrated production source:

- **46 dual-history regressions passed in 8.53s**.
- **379 focused scientific/integration tests passed in 36.37s**.
- **521 public tests passed in 61.08s on Python 3.12.10**.
- **521 public tests passed in 62.56s on Python 3.10.22**.
- All 475 existing public tests, including 44 original history controls, are
  unmodified and passing. Counts overlap; do not sum these as distinct tests.
- Ruff selected correctness rules and six-file formatting passed in both existing
  environments. `uv lock --check` passed with 31 records and no lockfile change.
  The initial sandboxed uv attempt could not lock the existing shared cache;
  retry with permitted cache access passed, with no dependency additions.
- Offline wheel build passed. Its 41 entries pass archive integrity checks and
  packaged `history_coverage.py`, `pipeline.py`, `_looptrace.py` exactly match the
  validated checkout. The wheel was not installed or published.
- `git diff --check`, new-file whitespace and local Markdown link checks passed.
  Only existing Git LF/CRLF warnings occurred. A scoped 10-file audit found zero
  credential-pattern hits or unrelated intended files; this is not a security proof.
- Coverage/pytest-cov and mypy/pyright are absent; percentage coverage and static
  types were **not measured**. Remote CI was not run. Target deployment acceptance
  is not applicable to this local, uncommitted development task.

Exact validation commands (PowerShell, repository root):

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
# Use a fresh directory for each pytest run; existing default temp roots have ACL restrictions.
$taskTemp=Join-Path $env:TEMP ('epsilonmu-dual-focused-'+[guid]::NewGuid().ToString('N'))
.venv-workflow/Scripts/python.exe -m pytest tests/test_dual_history.py -q -p no:cacheprovider --tb=short --basetemp $taskTemp
$taskTemp=Join-Path $env:TEMP ('epsilonmu-dual-integrity-'+[guid]::NewGuid().ToString('N'))
.venv-workflow/Scripts/python.exe -m pytest tests/test_dual_history.py tests/test_history_sinks.py tests/test_helper_calls.py tests/test_refinement_roles.py tests/test_execution_provenance.py tests/test_trace_completeness.py tests/test_observation_coverage.py tests/test_observation.py tests/test_identity_integrity.py tests/test_evidence_reporting.py tests/test_numeric_transition.py tests/test_state_transition.py tests/test_verification_numeric_boundaries.py -q -p no:cacheprovider --tb=short --basetemp $taskTemp
$taskTemp=Join-Path $env:TEMP ('epsilonmu-dual-full312-'+[guid]::NewGuid().ToString('N'))
.venv-workflow/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short --basetemp $taskTemp
$taskTemp=Join-Path $env:TEMP ('epsilonmu-dual-full310-'+[guid]::NewGuid().ToString('N'))
.venv-workflow-310/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short --basetemp $taskTemp
uv lock --check
.venv-workflow/Scripts/ruff.exe check epsilonmu tests evaluation
.venv-workflow/Scripts/ruff.exe format --check tests/test_refinement_roles.py tests/test_helper_calls.py epsilonmu/helpers.py tests/test_history_sinks.py tests/test_dual_history.py epsilonmu/history_coverage.py
.venv-workflow-310/Scripts/ruff.exe check epsilonmu tests evaluation
.venv-workflow-310/Scripts/ruff.exe format --check tests/test_refinement_roles.py tests/test_helper_calls.py epsilonmu/helpers.py tests/test_history_sinks.py tests/test_dual_history.py epsilonmu/history_coverage.py
uv build --offline --wheel --out-dir <unique-temporary-directory>
git diff --check
```

Changed files: `epsilonmu/history_coverage.py`, `epsilonmu/_looptrace.py`,
`epsilonmu/pipeline.py`, `tests/test_dual_history.py`,
`.github/workflows/public-ci.yml`, `README.md`, `CHANGELOG.md`,
`docs/workflow-improvements.md`, `docs/history-sink-coverage.md`, and this document.
Repository/global instructions, other worktrees, published main and version
metadata are preserved. AGENTS.md remains unchanged/untracked; the index is empty.
No commits, pushes, pull requests, merges, tags or publication were performed.

Ready for bounded independent Gemini review. Any future use of aligned histories
for conservation must separately establish model assumptions, quantity identity,
time interpretation and numerical arithmetic; this increment does not do so.
