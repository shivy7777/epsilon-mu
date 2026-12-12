# v0.5.3 final numerical correctness fixes

Implemented in `C:\EpsilonMu` on `dev/v0.5`, preserving the existing uncommitted
checkpoint. Version remains `0.5.3.dev0`, experimental. No reset, rebase, clean,
stash, staging, commit, push, PR, merge, publication, private-input access, or
Antigravity modification was performed.

## Root causes and corrected results

The convergence case uses timestep inputs `[0.4, 0.2, 0.1]` and observables
`[-9.5e307, 9.5e307, -7.5e307]`. All are finite. Previously the coarse
subtraction `9.5e307 - (-9.5e307)` overflowed to infinity. Dividing the finite
fine difference by infinity produced zero and an incorrect PASS. The new
calculation uses the exact binary values of those inputs and produces
`ratio=0.8947368421052632`, status **FAIL**. The same result is verified through
the public pipeline.

The conservation case uses kinetic energy `[10**400, 10**400]` and potential
energy `[0, 0]`. Its integer energy is finite and constant. Previously
`math.isfinite` attempted a binary64 conversion and raised `OverflowError`.
The integer is only 1,329 bits, within the new bounded native-integer domain.
It now produces **PASS**, `relative_drift=0.0`. A 2% change in the same large
integer energy produces **FAIL**, `relative_drift=0.02`.

Native Python energy addition is intentionally retained before ratio analysis.
For example, adding `10**400` and `0.0` raises in Python: the checker returns
UNKNOWN, rather than silently replacing that operation with another arithmetic
model. Likewise nonfinite energy sums remain UNKNOWN. A control using kinetic
values `[1e16, 1e16 + 2]` and potential values `[1.0, 1.0]` preserves Python's
rounded totals and a failing drift of `4e-16` at tolerance `3e-16`.

## Bounded calculation contract

- Accept native Python integers and finite floats; reject unsupported numeric
  types, booleans, nonfinite samples, and invalid conservation tolerances with
  UNKNOWN.
- Accept at most 4,096 samples and 4,096-bit integer inputs. Derived ratios have
  a 16,384-bit numerator/denominator bound. Input bounds also bound the size of
  the difference calculations; there is no unbounded arbitrary-precision path.
- Represent integers exactly and finite floats with `Fraction.from_float`.
  This uses the observed binary value, not an idealized decimal value or an
  alternative evaluation of the simulation's state updates.
- Preserve native `kinetic + potential` semantics first. The exact arithmetic
  compares the resulting declared totals; it does not rewrite simulation code.
- Preserve the existing float-valued cutoff and thresholds, including `1e-12`,
  `0.8`, and the caller's conservation tolerance. A zero or too-small reference
  remains UNKNOWN; the code does not invent a denominator.
- Require a finite, representable float ratio metric and agreement between
  exact and serialized-metric threshold decisions. Nonzero ratios that round
  to zero, ratios outside metric range, and threshold ambiguity yield UNKNOWN
  with an explanation and no substituted ratio/drift metric.
- A true, exactly zero drift can still be reported as zero. Conversion failure
  never supplies a fallback zero or infinity.

For example, a drift exactly above a conservation tolerance can round to the
tolerance in binary64. The new guard abstains instead of emitting a misleading
PASS or a FAIL inconsistent with the reporter's metric comparison. Similarly,
the exact convergence ratio `4/5` is below the existing binary64 `0.8`, while
its serialized float equals that threshold; the result is UNKNOWN rather than
silently changing threshold semantics. Safely separated adjacent-input controls
retain PASS/FAIL.

## Files changed in this task

- `epsilonmu/verification.py`: bounded exact comparison arithmetic, safe metric
  conversion, preserved Python energy sums, conservative UNKNOWN paths.
- `tests/test_verification_numeric_boundaries.py`: new public regressions.
- `README.md`: correct the SymPy runtime dependency; describe independent host
  execution schedules, observation losses, and numerical limits accurately.
- `CHANGELOG.md`: record these corrections and their experimental status.
- This report.

All other files in the prior 34-file release-review manifest retained their
SHA-256 hashes. No pre-existing test was edited or weakened. HEAD remains
`fdce3d146f1c6102233a0b03517bd253e1c60b4e`; the index remains unstaged.

## Subagent contributions

The read-only scientific auditor independently confirmed both root causes and
challenged threshold/metric consistency, native energy addition, and ratio
underflow handling. Its advice informed the bounded contract; it did not edit
files or conduct another release audit.

The regression engineer owned only the new test module. Its initial 33 controls
ran before production edits: **17 failed, 16 passed in 0.18s**. The final module
contains 39 controls, including exact-input oracles, original counterexamples,
large/mixed values, nonfinite intermediates, near-threshold ambiguity,
underflow/overflow, resource bounds, and pipeline/reporting integration.
The lead reviewed the code and independently ran the validation below.

## Validation

The two original external review regressions failed before production edits:
**2 failed in 0.06s**. They now pass: **2 passed in 0.01s**.

New numerical regressions, run first:

```
.venv/Scripts/python.exe -m pytest tests/test_verification_numeric_boundaries.py -q -p no:cacheprovider --tb=short
39 passed in 0.66s
```

Focused scientific integrity suite, including the new arithmetic controls and
all prior transition, float-semantics, execution/observation coverage, identity,
component-scope, and evidence-reporting controls:

```
.venv/Scripts/python.exe -m pytest tests/test_verification_numeric_boundaries.py tests/test_core.py tests/test_observation.py tests/test_observation_coverage.py tests/test_execution_provenance.py tests/test_evidence_reporting.py tests/test_identity_integrity.py tests/test_trace_completeness.py tests/test_numeric_transition.py tests/test_state_transition.py -q -p no:cacheprovider --tb=short
229 passed in 21.52s
```

Complete public suite:

```
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --tb=short
365 passed in 45.10s
```

`git diff --check` passed. There were no test failures or environment-related
failures in final validation. Git reports existing LF/CRLF conversion warnings,
which are not whitespace errors. Tests use the existing environment with parent
bytecode writes disabled and pytest's optional cache disabled. No dependency
installation was required.

## Remaining limitations and next action

The new arithmetic is deliberately bounded. Unsupported numeric domains,
resource exhaustion, unrepresentable ratios, and ambiguous boundary decisions
remain UNKNOWN, including some mathematically decidable cases. A derived metric
does not recover precision already lost in simulation arithmetic or sample
collection. Native mixed int/float addition can remain unsupported even when an
alternative exact mathematical sum could be formed.

Convergence retains the existing heuristic comparing the first two successive
observable differences, with decreasing supplied timesteps. It does not prove
asymptotic convergence, estimate a general solver order, or validate the physics.
Conservation applies only to the supplied/recovered series under its stated
assumptions. Earlier restrictions on trajectory and numerical observation
coverage remain in force. No universal numerical reliability or complete
scientific verification is claimed.

A further independent release-readiness review is justified before merging,
focused on these arithmetic changes, regression preservation, documentation, and
the intended publication diff. It has not been automatically initiated. The
historical seven-control independent evaluation remains PENDING; no private
runner or answer material was used. Any eventual merge must preserve the current
main history and still requires explicit user approval.
