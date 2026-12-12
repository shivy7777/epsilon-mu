# Next v0.5 development segment

This is uncommitted development from published main `ab37f49`, on
`dev/v0.5-next`. The published checkpoint and version `0.5.3.dev0` are preserved.
No commit, push, PR, merge, tag, release or deployment is part of this increment.

## Documented goals versus proposed work

The checked-in implementation/observation/v0.3 plans are historical; their core
inspection, observation, mechanics, bounded investigation and outcome APIs exist.
There is no dedicated current v0.5 milestone list and no open GitHub issues were
returned during this review. Do not present the following proposals as old promises.

Documented outstanding validation/limitations in README and CHANGELOG:

- Historical seven-control independent evaluation: PENDING — APPROVED RUNNER
  UNAVAILABLE. This task does not run, replace or certify those controls.
- Live inference, native credential storage and generalization to unseen models
  remain unverified. Public mocked/local tests do not complete that validation.
- Role binding, control flow, arrays and complete execution coverage cover bounded
  subsets. Spring-direction checks leave magnitude, energy and stability separate.
- Bounded timestep investigation exists; arbitrary program repair and broad
  physical-model inference remain outside the implemented contract.

Proposed bounded extensions selected here:

- Make the existing experiment usable with an established renamed scalar step,
  closing a demonstrated mismatch between role analysis and experiment admission.
- Integrate public CI, locked developer dependencies and incremental style gates.
- Keep the synthetic dashboard separate; it supplies neither measured scientific
  accuracy nor independent validation and is unnecessary for core development.

## Acceptance criteria fixed before production changes

1. A supported literal-range loop with one timestep role halves that step and
   scales its iteration count; the hand-checked public fixture stays at duration 4.
2. An unrelated `dt` does not override the integration step. Multiple step roles,
   reassignment, nonliteral/nonpositive/nonfinite inputs and underflow abstain.
   Count scaling also requires the existing unshadowed-built-in-range assumption.
3. Real copied-script experiments leave the original source unchanged, report
   measured drift changes with distinct run-scoped conservation identities, and
   retain the baseline verdict. Approval gates and scientific conclusions persist.
4. Existing legacy `dt`, supported clock loops and scientific protections remain
   covered by public tests. Agent records report the established baseline step.
5. Locked development commands work on Python 3.10/3.12; focused/full public tests,
   selected Ruff lint, incremental format and whitespace checks pass.

## Mechanism and design

`epsilonmu/agent.py::_modified_source` already owns restricted temporary-copy
transformation. It now reads the host's existing `Analysis.roles`, declines
ambiguous/unsupported role inference, and uses one timestep candidate before
falling back to the legacy `dt` path. Existing structural and single-assignment
guards still apply. No new role engine or general code-rewriting abstraction is
introduced because those existing components already do the necessary work.

A bounded independent review exposed a user-defined `range` that ignores its
argument. Before correction, actual duration fell from 0.25 to 0.125 while energy
drift fell from 0.015625 to 0.00390625, producing an unjustified equal-duration
experiment PASS. Three public controls reproduced this before the fix. The
existing transition-analysis range-binding guard is now a shared
`transition.py::range_is_unshadowed` function used by both consumers. Extracting
that small check prevents two implementations of the same safety assumption.

The refined value must be positive and finite, and multiplying it by the factor
must recover the supplied original numeric value. This avoids converting a tiny
nonzero step into zero or silently rounding an exact integer step. For the
admitted one-halving experiment, `investigation.py::investigate` uses twice the
refined step for `baseline_dt`; it does not guess from the variable name.

`tests/test_refinement_roles.py` independently fixes expected sample counts,
timesteps and duration, executes real scripts, and checks measured evidence and
agent-facing records. The new capability expands experiment admission only;
verification thresholds, trace/observation completeness and reporting eligibility
are not relaxed. A candidate role is conditional structural evidence, not proof
that every use of the parameter represents physical time.

## Developer infrastructure and isolation

See [the public workflow](workflow-improvements.md). The separate source worktree
was based on v0.5.2, so its pyproject and dashboard-heavy lock were not copied over
current metadata. Compatible CI and ignore settings were adapted and a new lock
was generated. Both source-worktree authorship and the pre-existing local `.venv`
are preserved; new dependencies use `.venv-workflow` and `.venv-workflow-310`.

The optional credentials extra still appears in the universal lock but is not
installed for default development. Streamlit and its dependency tree are absent.
Formatting is explicitly incremental; legacy-wide formatting is not certified.
GitHub Actions itself cannot be demonstrated before a separately authorized push.

## Learning and remaining limits

A refinement experiment needs a controlled comparison: change the step size
while holding simulated duration fixed. Lower drift over a shorter trajectory
does not establish improved integration at the original horizon.

Multiplying a floating-point step by an integer is not automatically reversible:
halving a subnormal value can round away information. The round-trip condition
checks the actual Python value, rather than assuming real-number algebra applies.
The existing clock path separately checks floating-point loop termination.

This remains a restricted scalar experiment. Nested loops, early exits, ambiguous
roles, unsupported expressions and complex renamed integrators can remain
unavailable. Static range rebinding is rejected; dynamic rebinding/import side
effects are outside the supported assumptions, not security-sandbox guarantees.
Drift reduction supports sensitivity under declared observations and
model assumptions; it does not establish trajectory finiteness, a correct force
law, asymptotic convergence or general scientific correctness.

Next proposed increment: broaden public role-binding controls or incrementally
format another touched module. Independent historical validation requires its
approved runner; a dashboard should first get separate requirements and review.

## Validation and bounded review

Results are recorded here after final validation. Initial 14 new controls were
7 failed / 7 passed before production changes. The added agent-facing control
also failed before its implementation. Three shadowed-range controls then failed
before their correction (3 failed / 15 deselected). Existing assertions were not
weakened to fit the code; the final new module contains 18 controls.

Final results after the range correction:

| Validation | Exact result |
| --- | --- |
| New refinement module, Python 3.12.10 | 18 passed in 2.96s |
| Expanded focused integration, Python 3.12.10 | 180 passed in 28.68s |
| Complete public suite, Python 3.12.10 | 383 passed in 48.47s |
| Complete public suite, Python 3.10.22 | 383 passed in 47.24s |
| Ruff selected correctness lint | Passed |
| Ruff incremental format check | 1 file already formatted |
| uv lock --check | Passed, 31 resolved package records |
| git diff --check and new-file whitespace scan | Passed |

The 180-test focused command was:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
.venv-workflow/Scripts/python.exe -m pytest tests/test_refinement_roles.py tests/test_agent.py tests/test_structural_roles.py tests/test_investigation.py tests/test_evidence_reporting.py tests/test_identity_integrity.py tests/test_state_transition.py tests/test_numeric_transition.py tests/test_trace_completeness.py -q -p no:cacheprovider --tb=short
```

For the new module, the same pytest options were used with only
`tests/test_refinement_roles.py`. Both full-suite runs used this command, with
`UV_PROJECT_ENVIRONMENT` set to `.venv-workflow` (3.12) or
`.venv-workflow-310` (3.10), and `UV_NO_ENV_FILE=1`:

```powershell
uv run --locked --no-sync python -m pytest tests -q -p no:cacheprovider --tb=short
uv run --locked --no-sync ruff check epsilonmu tests evaluation
uv run --locked --no-sync ruff format --check tests/test_refinement_roles.py
uv lock --check
git diff --check
```

Focused and independent runs overlap the complete suite; counts are not additive.
The regression engineer independently observed 15 passing original controls in
3.01s before the lead added the three range controls. The read-only auditor
reviewed tooling compatibility and the bounded implementation, found the one
range-binding defect, and reported no other material finding in that scope. The
lead reproduced and corrected it; no further broad audit was initiated. Final
validation had no test or environment failures. GitHub/Linux CI has not run.

## Changed files and preservation

- `epsilonmu/agent.py`: role-backed admission, supported scaling and range guard.
- `epsilonmu/transition.py`: share the existing range-binding check without
  changing its transition-analysis semantics.
- `epsilonmu/investigation.py`: report the admitted original timestep accurately.
- `tests/test_refinement_roles.py`: 18 public positive, negative and end-to-end controls.
- `.github/workflows/public-ci.yml`, `.gitignore`, `pyproject.toml`, `uv.lock`:
  selectively integrated public developer infrastructure.
- `README.md`, `CHANGELOG.md`, `docs/workflow-improvements.md`, this report:
  unreleased behavior, setup, assumptions, validation and remaining work.

The separate tooling worktree's 11 inventoried files match their original SHA-256
hashes. Repository and global AGENTS.md hashes are unchanged; the repository file
remains the pre-existing untracked file. The original `.venv` still uses pytest
9.1.1; isolated locked environments use pytest 9.2.0, Ruff 0.17.7 and SymPy 1.14.0.
Main, origin/main and this branch's unchanged HEAD remain
`ab37f49997623575cf59fe65f07234484277a0f4`. No unrelated destination file was
overwritten; stale version/dashboard configuration was reconciled selectively.
All implementation and tooling changes remain uncommitted for owner review.

## ECC quality follow-up

The results above describe the original 383-test increment, not the later ECC
quality pass. That pass adds eight public controls for loop-else duration,
loop-local timestep roles and pattern-capture binding, and makes the CI whitespace
gate compare recorded revisions. Loop-else suites are now unsupported; role
evidence from unrelated functions cannot affect experiment admission. The
capture-aware range guard retains the same shared ownership. Current validation,
exact skill availability and remaining gaps are in
[the ECC quality report](ecc-quality-pass.md). Historical results remain intact.
