# v0.5.3 numerical observation coverage integrity

Verified and corrected in `C:\EpsilonMu` on `dev/v0.5`. Version remains
`0.5.3.dev0`, experimental and uncommitted. Existing changes were preserved.
No Antigravity files, private benchmarks, or answer keys were used or changed.
No commit, push, merge, PR, or publication was performed.

## Audit finding results

The original scalar/list/tuple conversion crash does not reproduce in the
starting implementation: all seven existing overflow regressions passed before
this task's production changes. The probe already caught `OverflowError` from
those float conversions. It returned no sample, without inventing infinity.

Related overflow paths remained reproducible: the NumPy-style `tolist()` adapter
could raise an uncaught `OverflowError`; static sampling of a large integer
literal could overflow in the parent; and parsing an explicit numeric sequence
could overflow during conversion. These paths are now handled. The adapter test
uses a public synthetic object exercising the adapter interface, without a
NumPy installation or an external model.

Incomplete numerical coverage reproduces. The smallest example is:

```python
positions = [0.0, 1.0]
huge = 10**400
```

Previously the script exited normally, `huge` was silently omitted, and the
pipeline issued `finite states: PASS` using only retained values. It now yields
`finite states: UNKNOWN` and, without another substantive check, INCONCLUSIVE.
The finite integer has not become a nonfinite observation.

## Root cause

The probe's bounded conversion returned `None` for both nonnumeric data and
lost or unrepresentable numeric data. Size, record, history, and event limits
also lacked numerical coverage diagnostics. Only retained series with at least
two values entered the finiteness check. Consequently a missing sample, an
unsupported numeric type, an isolated infinity, a value lost after the history
cap, or a container overwritten before the final snapshot could be overlooked.

## Targeted changes

- `epsilonmu/_probe.py`: report versioned local sampling diagnostics; distinguish
  conversion/type/limit gaps from actual nonfinite witnesses; handle adapter
  overflow; inspect supported containers at sampled line boundaries; preserve
  bounded final snapshots and existing loop-trace behavior.
- `epsilonmu/observation.py`: validate and carry `numeric_coverage` in
  `ObservationRun`; treat missing, malformed, duplicate, or rejected observation
  data conservatively; catch parent-side conversion overflow without fabricating
  values.
- `epsilonmu/pipeline.py`: include singleton numeric observations in finiteness;
  require no reported sampling losses for a positive sampled-binding check;
  retain actual nonfinite failures even when other coverage is incomplete;
  scope recovered finiteness to `observed_numeric_bindings`.
- `epsilonmu/verification.py`: recognize Python integers as finite directly for
  declared state checks, including integers beyond binary-float range.
- `tests/test_observation_coverage.py`: 34 public synthetic controls.
- `CHANGELOG.md` and this report: experimental behavior and validation record.

The existing reporter production code was inspected and retained. Its typed
predicate signatures distinguish declared state evidence from instrumented
sampled values. A regression passes an actual incomplete finding through the
reporter and verifies INCONCLUSIVE, no confirmed failure, and no supporting or
contradicting scientific assertion. Existing reporting and provenance controls
also pass. No display label or model assertion supplies missing evidence.

## Observation contract

The probe emits `EPSILONMU_OBSERVATION_COVERAGE:` metadata with schema version,
the number of numeric conversion encounters, actual nonfinite encounters, and
named sampling-gap counters. Counters include repeated observations; they are
not distinct physical samples or exact counts of every omitted value.

The metadata is observer-local loss accounting. It is not independent execution
coverage, a proof that every program operation was observed, or a replacement
for the separate host-derived loop schedule. Run/source, transition, component,
invocation, and execution-coverage protections remain unchanged.

The parent uses three outcomes for recovered finiteness:

- FAIL when retained values or the observer's direct inspection contain an
  actual nonfinite value. Missing other samples does not erase that witness.
- UNKNOWN when coverage metadata is unavailable/invalid or any sampling gap is
  reported, unless an actual nonfinite witness already establishes failure.
- PASS only for the numeric bindings examined at supported sample boundaries
  with no detected sampling gap. The identity and reason explicitly restrict
  this to sampled bindings, not complete-trajectory or global program finiteness.

Loss reasons cover conversion errors, unsupported values/containers, sequence
length, record/history limits, bulk inspection/event budgets, changed tracers,
worker execution, and parent-rejected records. Purely nonnumeric module/function/
class bindings, strings, bytes, booleans, `None`, and finite integer ranges do not
become fictitious numeric samples.

Existing bounds remain 4,096 sequence elements, 128 records, 512 retained scalar
history entries per record, and 100,000 trace events. Repeated non-final numeric
inspection now also has a 100,000-conversion budget to avoid quadratic rescans
of growing arrays. Exhaustion records a gap. Bounded final snapshots are still
available for the existing recovered-series checks. Scalars and supported
containers are inspected at line/return boundaries; final data does not erase
an earlier nonfinite witness.

A Python integer that cannot be represented as a float is a conversion gap,
not infinity. For explicitly declared states, the original integer is checked
for finiteness directly; `[0, 10**400]` therefore passes that declared-sample
finiteness check without any float substitution.

Finiteness alone remains INCONCLUSIVE. Independently supported physical PASS or
FAIL findings can still determine the aggregate verdict in their own scope;
unrelated sampling gaps do not erase their evidence.

## Before and after

- Retained finite data plus unrepresentable integer/list/tuple, oversized data,
  unsupported numeric types, storage limits, or disabled tracing: finiteness PASS
  became UNKNOWN.
- Isolated infinity, infinity after a finite history cap, or an overwritten
  nonfinite container: previously missed PASS became actual-observation FAIL.
- Mixed `[10**400, float('inf')]`: a failed conversion no longer prevents a later
  actual nonfinite element from being observed; PASS became FAIL.
- Adapter overflow: instrumentation exit 1 became normal script exit with UNKNOWN
  observation coverage.
- Large integer literal: parent exception became UNKNOWN recovered finiteness.
- Explicit `[0, 10**400]`: parent exception became PASS for declared sample
  finiteness, because both integers are finite.
- Sufficient ordinary observations and exact sequence/record/history boundaries
  retain scoped PASS; genuine NaN/infinity retains FAIL.

## Validation

Before production edits, the initial 18-control regression file produced
**17 failures and 1 pass**. The existing seven scalar/list/tuple overflow controls
passed independently. A further test reproduced unbounded container-inspection
work before the inspection-budget correction. During development, one focused
run exposed a public oscillator timeout from rescanning growing arrays; the
bounded correction resolved it, without raising timeouts or weakening checks.

Final focused run (instrumentation, observation, reporting, identity, execution,
trace coverage, numerical semantics, and state transitions):

```
.venv/Scripts/python.exe -m pytest tests/test_observation.py tests/test_observation_coverage.py tests/test_execution_provenance.py tests/test_evidence_reporting.py tests/test_identity_integrity.py tests/test_trace_completeness.py tests/test_numeric_transition.py tests/test_state_transition.py -q -p no:cacheprovider --tb=short
184 passed in 18.74s
```

Final complete public suite:

```
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --tb=short
326 passed in 44.54s
```

The new observation-coverage module contains 34 passing controls. The final
complete suite includes the seven prior overflow controls and all earlier
trajectory, state-transition, numerical-semantics, component-scoping, and
evidence-identity tests. `git diff --check` passes with existing Git line-ending
conversion warnings.

## Remaining scientific limitations

These observations concern supported numeric bindings at Python sampling
boundaries, not every arithmetic intermediate, object attribute, imported/native
computation, hidden `__` binding, external process, or initial condition. Values
created and erased between boundaries may never be visible. Unsupported numeric
types and large datasets conservatively yield UNKNOWN, even if finite in fact.
No general Python sandbox or malicious-code protection is claimed.

Observer diagnostics are not authenticated and do not independently exclude
coherent omission by a tampered producer. This task assumes trusted simulations
and instrumentation. The positive check is explicitly bounded in scope.

Finiteness does not establish stability, conservation, convergence, force-law
correctness, or scientific model validity. Conservation/refinement retain their
existing supplied/recovered-series semantics; this correction does not certify
the completeness of those series. No new independent external audit completion
or general scientific correctness is claimed.
