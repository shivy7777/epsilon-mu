# v0.5.3 execution-trace trust boundary

Implemented in the existing `C:\EpsilonMu` checkout on `dev/v0.5`.
Existing uncommitted work was retained. No private benchmarks or answer keys were
used. The independent Gemini worktree was not accessed or modified. No commit,
push, merge, publication, or deployment was performed.

The package remains `0.5.3.dev0` and experimental. The complete correction is
uncommitted, including the host schedule check from the earlier implementation
and the reporting hardening added in this follow-up.

## Root cause

The producer's `complete` flag, rows, and coverage counters all describe the same
observer's events. The old parent accepted consistency between those values as
execution completeness. Removing observations together with their counters
preserved every consistency check. Empty rows could then become NOT_EXECUTED,
and a shortened execution could become a complete PASS or FAIL. Run and source
identity bind observations to a run and source; they do not prove coverage.

The initial correction independently derived a bounded source schedule. The
follow-up also reproduced a reporting gap: pre-correction observation-only
identities remained eligible for defect confirmation or contradiction. Reporting
now requires the host-assigned coverage identity too.

## Files in the correction

- `epsilonmu/trace_coverage.py`: new bounded host-side AST execution schedule.
- `epsilonmu/pipeline.py`: require independent coverage before trajectory or
  block-execution conclusions; remove the former closed-source heuristic.
- `epsilonmu/trace_validation.py`: explicitly validate coherence only; reject
  non-string component identifiers without raising an exception.
- `epsilonmu/_probe.py`, `epsilonmu/_looptrace.py`: document the producer's
  observer-local completeness guarantee without claiming independent coverage.
- `epsilonmu/verification.py`: add the default-UNKNOWN `execution_coverage`
  identity field; existing positional identity fields retain their order.
- `epsilonmu/reporting.py`: require host-established coverage for direction
  confirmation and contradiction; filter insufficient typed direction findings
  regardless of their display labels.
- `tests/test_trace_completeness.py`: coordinated omission and unsupported
  schedule regressions, malformed component identity coverage, and reporting
  checks for both restoring and anti-restoring omissions.
- `tests/test_execution_provenance.py`: valid repeated calls, unused functions,
  early break/return/exit/error, tracer disabling, and event-limit exhaustion.
- `tests/test_evidence_reporting.py`: reject legacy and observer-only coverage
  identities for both confirmation and contradiction, including renamed findings.
- `CHANGELOG.md`: describe the correction and its limits.
- This report.

## Evidence guarantees

Trace schema, run/source identity, unique component/invocation identities,
nonnegative counts, entry/outcome accounting, and observer completion remain
required. These checks establish coherence, not completeness.

The host derives expected step counts for each component and invocation, and
header counts for each component, from source before execution. This proof is
kept outside the child protocol. It supports a restricted subset: literal
integer `range` loops, literal Boolean branches, simple assignments and arithmetic,
and direct calls to unique module-level functions with no arguments, defaults,
decorators, or annotations. The schedule traversal has a 10,000-statement budget.
The pipeline uses it only after successful process completion.

Independent facts are the host-parsed source structure, the source digest checked
against the copied script, the host-derived schedule, and process exit/timeout
results. The child supplies event values, their numeric classifications, run and
source tags, local completion, and all trace counters. Tags are checked against
the host plan; none of the child counters or flags independently establishes
that no event was missed.

All expected rows, invocation identifiers, step counts, and header counts must
match the coherent trace. Coordinated deletion of steps, invocations, or whole
components therefore cannot pass simply by decreasing child counters too.
Missing proof or any mismatch produces UNKNOWN restoring-direction status and
UNKNOWN block execution, with observed step counts retained as diagnostics.
An empty trace establishes NOT_EXECUTED only when the independent schedule also
establishes absence for that component.

Only agreement with the host schedule assigns
`execution_coverage=source_schedule`. This is a host evidence classification,
kept out of the child protocol. It is not a new child counter or completion flag.
The reporter requires that classification together with the existing run,
component, method, measurement, execution, and invocation identities before a
direction finding can confirm a defect or contradict a claim. Old records
without the field, UNKNOWN coverage, and observer-only assertions remain
unverified. The reporter preserves the supplied host aggregate verdict rather
than recalculating it from an independently supplied historical state.

With matching coverage, existing complete-step static replay and numeric
direction agreement are still required for PASS or FAIL. Mixed or unresolved
directions do not certify a direction. Existing source/run identities and
scientific-report evidence gates remain intact. Independent non-trace checks
retain their existing semantics; an overall verdict is not proof of all physics.
Runtime exceptions still establish runtime FAIL without establishing a direction
defect. Static direction assessments remain available through source inspection
and labeled diagnostic reasons, even when runtime direction status is UNKNOWN.

## Counterexample results

The original vulnerable outcomes below are the supplied audit results. Current
regressions create these coherent omissions from real child traces, assert that
the coherence validator still accepts them, and then check the corrected pipeline
and reporter. No vulnerable production path was reintroduced to reproduce them.

- Executed two-step loop, with every row removed and all counters changed to
  zero: previously NOT_EXECUTED; now UNKNOWN direction and UNKNOWN block
  execution, with no confirmed direction failure.
- Two actual one-step invocations, with one invocation row removed and counters
  reduced to match the remaining row: previously accepted as a one-step failure;
  now UNKNOWN direction and UNKNOWN block execution. A separate regression also
  shortens a single invocation's aggregate row from two steps to one.
- Both mutations are exercised for restoring and anti-restoring updates, and
  omitted components are tested too. With these traces as the sole substantive
  scientific evidence, overall outcome is INCONCLUSIVE.
- Legacy observation-only reporting records: eight new negative controls failed
  before the reporter change. FAIL records could confirm a direction defect and
  PASS records could contradict a claim. After the change, neither is eligible;
  the final controls additionally cover renamed findings.

## Validation

Final focused regressions (trace, execution, reporting, identity, numeric
semantics, and state transitions):

```
.venv/Scripts/python.exe -m pytest tests/test_trace_completeness.py tests/test_execution_provenance.py tests/test_evidence_reporting.py tests/test_identity_integrity.py tests/test_numeric_transition.py tests/test_state_transition.py -q -p no:cacheprovider
137 passed in 10.83s
```

Final complete public suite:

```
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
285 passed in 31.83s
```

Regressions include coherent deletion of all rows, partial steps, repeated
invocations, and components for both restoring and anti-restoring examples;
dynamic schedules with actual observed rows; child-supplied proof rejection;
and conservative handling of recursion, budget exhaustion, shadowed builtins,
decorators, defaults, duplicate functions, dynamic branches, break/continue,
and exception control flow. End-to-end controls retain valid PASS/FAIL and
NOT_EXECUTED conclusions, and reject early termination and incomplete
instrumentation. Existing scientific and reporting controls pass.
`git diff --check` reported no whitespace errors (Git emitted existing
line-ending conversion warnings). The initial focused run had a pytest-cache
permission warning; subsequent runs disabled that optional cache.

## Remaining limitations

This is a trusted-script coverage check, not a security boundary against a
malicious child, tampered interpreter, or fabricated values/events that preserve
the expected schedule. It does not authenticate numeric samples independently.
Imports, external execution, dynamic loop bounds, while loops, and other
unsupported executed syntax cannot establish coverage through this mechanism.
Unsupported schedules conservatively downgrade all restoring-direction findings
in that run, including components that might admit a more local proof. The
bounded schedule can also reject large otherwise simple programs. No claim of
general Python execution coverage, general physical correctness, or independent
external audit completion is made.

Coverage concerns only recognized scalar-loop components in this execution.
Direction agreement does not establish force magnitude, conservation, stability,
convergence, model validity, or behavior for other initial conditions. Recovered
numeric series remain bounded samples under their existing checks; this change
does not certify their trajectory completeness. The reporter trusts canonical
host-generated state; its coverage marker is not a cryptographic certificate.
