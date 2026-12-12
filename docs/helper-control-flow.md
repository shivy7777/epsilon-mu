# Bounded scalar helper calls (experimental v0.5 development)

Baseline: merged PR #5, main `b775cf5`. Development branch:
`dev/v0.5-helper-calls`; package version remains `0.5.3.dev0`.

## Supported contract

The analyzer connects one top-level literal-range integration loop to a statically
defined module helper. For example:

```python
def step(x, v, h):
    v = v - x * h
    x = x + v * h
    return x, v

x, v = 1.0, 0.0
h = 0.125
for i in range(4):
    x, v = step(x, v, h)
```

The source must establish the callable binding, not just contain a familiar name:

- Definitions are unique and module-level, before the loop. Every definition in
  the closed module must satisfy this helper contract.
- Signatures have 1–8 explicit positional scalar parameters, without decorators,
  annotations, defaults, positional-only/keyword-only parameters or variadics.
- Calls use distinct bare-name arguments without keywords, aliases or dispatch.
- The final return is a tuple of two distinct state parameters. Assignment maps
  each to its corresponding caller variable. Parameter order may be permuted
  when that mapping remains exact.
- Bodies have at most 32 statements: numeric assignments/augmented assignments
  followed by that return. Local reads follow parameter binding/local definition.
  Modified parameters must be returned; function temporaries cannot escape.
- Module initializers are closed scalar arithmetic or empty history lists, with
  scalar targets. No imports, opaque initialization or rebinding are admitted.
  Attribute/subscript mutation is rejected before refinement.

Native integer/float limits, supported operators, range guards, expansion budgets
and bounded Python numeric replay remain governed by `transition.py`. Recognizing
a helper does not establish a physical law or complete trajectory. Constant-field
projectile helpers are recognized structurally; that does not certify the supplied
coefficient or a universal gravitational model.

## Mechanism and evidence

`helpers.expand_helpers` creates a separate AST view. Parameters map to distinct
caller names. Function temporaries receive fresh names that collide with neither
source variables nor other call sites. Statements retain Python order; tuple
right-hand sides read one pre-assignment snapshot. Intermediate expressions are
not algebraically substituted or reassociated.

`analysis.inspect_source` passes this view to existing role/transition machinery.
Original relationships remain separate. The extractor accepts an AST so expansion
does not require unparsing and changing original source locations. Resolved helper
definitions are suppressed in the view to avoid treating their locals as separate
integration scopes.

The actual simulation is always the original source, including its function call;
its bytes determine source identity. Trace specs retain original loop/header and
first-body lines and caller components. `trace_coverage.expected_coverage` derives
a host schedule from the validated view. Host-created call markers advance serials
for actual helper frames; they are not child completion flags. No scoped helper
row or numerical measurement is invented.

Runtime direction requires supported Python replay and matching original
observations with independent schedule coverage. Missing or coherently shortened
traces remain UNKNOWN. Incomplete numeric sampling cannot establish finiteness;
observed nonfinite witnesses still fail. Reporter eligibility rules are unchanged.

`agent._modified_source` uses expanded loop roles to select the caller timestep,
then changes only the original literal step and range count. Exact scaling,
ambiguity and fixed-duration guards remain. Experiments run the original helper
on copies, never the analysis view. Each helper group's own returned-state updates
must establish that same unique timestep; neither legacy `dt` spelling nor another
component's role supplies missing evidence across the boundary.

## Abstention and remaining limits

Recursion, nested functions/loops, branches/partial returns, effects, dynamic calls,
nonmatching returns, aliased arguments, global inputs, annotations and unresolved
locals remain unsupported. Failed resolution retains existing static inspection,
never invented transitions or coverage. Refinement declines unresolved state calls.

The existing schedule proof still excludes history append/extend calls. Such
programs can supply observed energy histories to the existing timestep experiment,
but restoring-direction execution coverage stays UNKNOWN. Measured drift decline
supports sensitivity only and cannot upgrade that separate check. An isolated
scalar named `energy` is not automatically a measured conservation series.

This assumes trusted simulations; it is not a sandbox or protection against
malicious Python, runtime patching or import side effects. Arrays, closures,
arbitrary return expressions and general Python control flow are unsupported.
Historical seven-control evaluation remains **PENDING — APPROVED RUNNER UNAVAILABLE**.

## Test-first evidence and scientific review

- Initial 23 controls: **6 failed, 17 passed in 2.22s**, before production changes.
- A native read-only reviewer found attribute/subscript assignment admission could
  let `step.__globals__["h"] = .25` double refinement duration from 1.0 to 2.0.
  Both before-loop/in-loop regressions failed first (2 failed, 23 deselected in
  0.53s), then passed after reuse of existing scalar binding checks. The reviewer
  independently rechecked both and the positive path: no remaining demonstrated
  blocker in that bounded scope. No reviewer edits or private inputs were used.
- Initial full runs each had **5 failed, 422 passed** (3.12: 45.57s; 3.10: 46.98s).
  The helper gate intercepted imported scalar `hypot` calls. Narrowing activation
  to tuple-state assignments/direct module helpers restored those existing tests;
  assertions were preserved. The affected focused set then passed 106 tests.
- A new helper control exposed the existing rational extractor crash for Python's
  `1e309` literal: 1 failed, 37 passed in 2.57s. A float-only finiteness guard now
  leaves the static expression unresolved while retaining runtime nonfinite FAIL.
  Finite exact integers are not converted to float or replaced with infinity.
- Final lead review found a helper with separate velocity/position steps could
  borrow legacy `dt` or another component's role, doubling the position-update
  horizon from .25 to .5. Both regressions failed (2 failed, 38 deselected in .51s)
  before the per-helper timestep/returned-state role requirement was added.
  The same independent reviewer rechecked these cases, positive refinement and
  actual nonfinite observations: **4 passed, 36 deselected in .58s**.

## Final local validation

Use `PYTHONDONTWRITEBYTECODE=1` from the repository root:

```powershell
.venv-workflow/Scripts/python.exe -m pytest tests/test_helper_calls.py -q -p no:cacheprovider --tb=short
.venv-workflow/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short
.venv-workflow-310/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --tb=short
uv lock --check
.venv-workflow/Scripts/ruff.exe check epsilonmu tests evaluation
.venv-workflow/Scripts/ruff.exe format --check tests/test_refinement_roles.py tests/test_helper_calls.py epsilonmu/helpers.py
git diff --check
```

Final new controls: **40 passed in 2.47s**. Complete public suite:
**431 passed in 49.24s on Python 3.12.10**, and **431 passed in 50.45s on
Python 3.10.22**. The focused scientific/integration run passed **337 in 41.10s**:
the new module plus `test_refinement_roles`, `test_agent`, `test_structural_roles`,
`test_investigation`, `test_evidence_reporting`, `test_identity_integrity`,
`test_state_transition`, `test_numeric_transition`, `test_trace_completeness`,
`test_observation_coverage`, `test_execution_provenance`,
`test_verification_numeric_boundaries`, and `test_hardening` (same pytest options).
Counts overlap and must not be added together.

The exact focused command uses the same environment setting:

```powershell
.venv-workflow/Scripts/python.exe -m pytest tests/test_helper_calls.py tests/test_refinement_roles.py tests/test_agent.py tests/test_structural_roles.py tests/test_investigation.py tests/test_evidence_reporting.py tests/test_identity_integrity.py tests/test_state_transition.py tests/test_numeric_transition.py tests/test_trace_completeness.py tests/test_observation_coverage.py tests/test_execution_provenance.py tests/test_verification_numeric_boundaries.py tests/test_hardening.py -q -p no:cacheprovider --tb=short
```

Lock consistency passed (31 records). Selected Ruff correctness and three-file
format checks passed on both locked interpreters; whitespace checks passed.
`uv build --offline --wheel --out-dir <temporary-directory>` built an uninstalled
wheel; archive integrity and inclusion of the helper/probe modules passed. A scoped
12-file credential-pattern/whitespace audit found no hits or broken README links.
Only existing Git LF/CRLF conversion warnings occurred, without check failures.

Changed files: `epsilonmu/helpers.py`, `epsilonmu/analysis.py`,
`epsilonmu/relationships/extractor.py`, `epsilonmu/relationships/symbolic.py`,
`epsilonmu/trace_coverage.py`, `epsilonmu/agent.py`, `tests/test_helper_calls.py`,
`.github/workflows/public-ci.yml`, `README.md`, `CHANGELOG.md`,
`docs/workflow-improvements.md`, and this document. Repository/global instructions
retain their prior hashes. AGENTS.md stays untracked; the index is empty. Main and
other worktrees were not modified; nothing was committed or published.

Coverage percentage and static types remain unmeasured: coverage/pytest-cov and
mypy/pyright are absent from the existing locked environments. No dependencies
were added. This uncommitted increment has no remote CI or target deployment run.
ECC TDD checkpoint commits are superseded by the owner's no-commit instruction.

Recommended next step: independent review of this bounded diff. A later small
increment could separately prove initialized history append sinks in the host
schedule, with adversarial tests, before expanding into branching or nested calls.
