# ECC quality engineering pass

Scope: the uncommitted v0.5 increment on `dev/v0.5-next`, based on published main
`ab37f49997623575cf59fe65f07234484277a0f4`. This pass reviews the original 12-file
increment, preserves its work and pre-existing untracked AGENTS.md, and expands
neither the roadmap nor scientific verification claims. Version stays 0.5.3.dev0.

## Exact skill availability and application

Installed ECC package: 2.2.3. Skill names were checked against the current Codex
catalog and installed SKILL.md paths; no components were installed.

| Requested name | Actual availability and use |
| --- | --- |
| tdd-workflow | Applied `ecc:tdd-workflow`, from `skills/tdd-workflow/SKILL.md` |
| verification-loop | Applied `ecc:verification-loop`, from `skills/verification-loop/SKILL.md` |
| systematic-debugging | No exact ECC skill. Applied available `superpowers:systematic-debugging` |
| architecture-review | No exact ECC skill. Used ECC `agents/architect.md` as guidance, not a skill invocation |
| code-review | No exact ECC skill. Applied `mattpocock-skills:code-review`; ECC `agents/code-reviewer.md` supplied additional guidance |

These workflows overlap with the project's existing RED/GREEN, bounded review,
conservative evidence, focused/full tests and preservation procedures. They do
not supersede scientific contracts. ECC's checkpoint-commit instructions were
not followed because this task explicitly forbids commits. Its 80% coverage
target is not certified: coverage/pytest-cov are absent from both environments.
Mypy and Pyright are also absent; no static type-check pass is claimed. Example
JavaScript commands were replaced with the project's actual Python/uv/Ruff gates.

## Focused plan and attribution

- TDD: retain the existing 18 refinement controls and add only controls for
  demonstrated admission defects; observe RED before production corrections.
- Debugging: trace duration and binding discrepancies through the actual
  transformer, rather than changing thresholds or generating fallback evidence.
- Architecture/code review: two read-only native agents independently assess
  Standards and Spec axes. The lead owns all edits and final validation.
- Verification loop: offline build, syntax/lint, public matrix tests, bounded
  security/diff checks and explicit disclosure of unavailable verification gates.

## Standards axis

One LOW finding: CI ran `git diff --check` after a clean checkout, so committed
whitespace escaped the gate. A commit-free temporary Git-tree fixture reproduced
the problem: the old gate exited 0 for a clean working tree containing recorded
trailing whitespace; comparison of the actual trees exited 2.

Correction: checkout fetches history; the gate compares the PR base or push's
previous SHA with GITHUB_SHA. Initial/manual runs compare against an empty tree.
The actual YAML Bash block passed six behavior checks: clean content exited 0 and
trailing whitespace exited 2 for ordinary, zero-base and empty-base paths. No
commits were created in either the fixture or the project.

No additional documented-standard violation or established architecture smell
was found within the bounded reviewed diff. This is not a global correctness claim.

## Spec axis

Two P1 scientific findings were independently reproduced and corrected:

1. **Cross-scope role leakage.** Whole-source role inference let an unused
   function establish a timestep role for an incidental parameter in the actual
   loop. Refinement was admitted while actual duration changed from 4 to 8.
   The inverse case also wrongly rejected a valid loop because an unused function
   supplied another role. `_modified_source` now asks the existing analyzer about
   only the actual transformed loop. Negative and positive controls cover both.
2. **Pattern-capture range rebinding.** Python match captures store binding names
   in AST fields rather than Name/Store nodes. A capture could replace `range`
   with a function that always gives two iterations, admitting duration 0.25 to
   0.125. The shared `range_is_unshadowed` guard now recognizes MatchAs, MatchStar
   and MatchMapping rest captures. Executed-source and AST controls cover them.

## Lead debugging finding

One additional P1: a loop else suite containing one integration step runs once
regardless of the range bound. Scaling the bound and halving the timestep changed
33 steps at duration 4.125 into 65 steps at duration 4.0625, yet investigation
reported PASS as drift fell from 0.6423595685979043 to 0.28340023135570425.

Correction: the bounded transformer declines loop else suites. It returns no
modified program; investigation reports UNKNOWN with no refinement measurements.
It does not alter the baseline scientific verdict. Supporting arbitrary extra
integration paths would require a broader temporal proof and is outside this task.

## Architecture decisions and learning

No new production abstraction, dependency or role engine was introduced. The
existing transformer still owns experiment admission, the existing analyzer
supplies scoped roles, and the existing shared range guard owns binding checks.
`investigation.py` and its run-scoped baseline/experiment evidence rules were
reviewed and retained. Scientific thresholds, numeric replay, observation/trace
completeness and reporter eligibility were not relaxed.

Python names are bindings, not semantic guarantees: a spelling such as `range`
can refer to user code, and evidence from one function does not establish a
variable's role in another scope. A controlled timestep experiment also needs
the same duration; reduced drift after changing that duration is confounded.

## Exact validation

RED before production corrections:

- Loop-else controls: 3 failed / 18 deselected in 2.36s.
- Role/capture controls: 5 failed / 21 deselected in 1.77s.
- All previous assertions were preserved; eight controls were added.

| Final gate | Actual result |
| --- | --- |
| Refinement controls, Python 3.12.10 | 26 passed in 2.57s |
| Focused scientific/integration set, Python 3.12.10 | 287 passed in 34.66s |
| Complete public suite, Python 3.12.10 | 391 passed in 45.67s |
| Complete public suite, Python 3.10.22 | 391 passed in 45.46s |
| Offline wheel build | PASS; 39 archive entries, CRC and probe files checked |
| Ruff selected correctness lint | PASS |
| Ruff new-module format | 1 file already formatted |
| uv lock consistency | PASS; 31 resolved package records |
| Local diff and committed-snapshot whitespace | PASS |
| Actual CI shell block in controlled Git trees | 6 behavior checks passed |
| Static type checker | NOT RUN: unavailable/unconfigured |
| Coverage threshold | NOT MEASURED: tooling unavailable |

Full-suite commands, with `UV_NO_ENV_FILE=1`, `PYTHONDONTWRITEBYTECODE=1`, and
`UV_PROJECT_ENVIRONMENT` set to `.venv-workflow` (3.12) or
`.venv-workflow-310` (3.10):

```powershell
uv run --locked --no-sync python -m pytest tests -q -p no:cacheprovider --tb=short
uv run --locked --no-sync ruff check epsilonmu tests evaluation
uv run --locked --no-sync ruff format --check tests/test_refinement_roles.py
uv lock --check
git diff --check
```

Focused command (same PYTHONDONTWRITEBYTECODE setting):

```powershell
.venv-workflow/Scripts/python.exe -m pytest tests/test_refinement_roles.py tests/test_agent.py tests/test_structural_roles.py tests/test_investigation.py tests/test_evidence_reporting.py tests/test_identity_integrity.py tests/test_state_transition.py tests/test_numeric_transition.py tests/test_trace_completeness.py tests/test_observation_coverage.py tests/test_execution_provenance.py tests/test_verification_numeric_boundaries.py -q -p no:cacheprovider --tb=short
```

RED used the new module with `-k loop_else` and
`-k 'unused_function or match_capture or capture_forms'`, respectively. GREEN used
the whole new module with the same pytest options. Counts overlap the complete
suite and are not additive.

Build command: `uv build --offline --wheel --out-dir <temporary-output-directory>`.
It used the cached build backend; no project dependency or agent component was
added. The wheel remains outside the source tree; ignored build metadata was not
staged or published. The initial CI fixture setup failed because Windows text
stdin translated a Git tree entry to CRLF. Byte input corrected the fixture;
the six final CI checks and final application validation had no environment failures.

## Modified files and preservation

This pass changes `epsilonmu/agent.py`, `epsilonmu/transition.py`,
`tests/test_refinement_roles.py`, `.github/workflows/public-ci.yml`, `README.md`,
`CHANGELOG.md`, `docs/workflow-improvements.md`, `docs/v05-next-segment.md`, and this
new report. The original 12 increment files remain present; `.gitignore`,
`pyproject.toml`, `uv.lock` and `epsilonmu/investigation.py` retain their entry hashes.
Repository/global agent instructions, main and independently authored worktrees
remain unchanged. Nothing is staged, committed, pushed, merged or published.

The bounded secret-pattern/whitespace scan covered all 14 changed or untracked
files (including the preserved AGENTS.md): no credential-pattern hits or trailing
whitespace were found, and every lock registry is public PyPI. This is a scoped
scan, not proof that arbitrary confidential material can never exist. All 11
inventoried source-tooling worktree SHA-256 hashes still match; the four unchanged
increment files and repository instructions match their entry hashes as well.

## Remaining risks and review readiness

Ready for a bounded independent Gemini review of this uncommitted diff, with
the reported verification gaps. This is not Gemini approval or release certification.
Remote Linux/GitHub Actions has not run. Lint/format enforcement is deliberately
incremental; coverage and static types remain unmeasured. The built wheel has not
been installed as a separate deployment environment.

The experiment still assumes supported trusted scalar code and meaningful
physical-time roles; legacy dt handling retains its documented assumptions.
Dynamic rebinding/import side effects, arbitrary control flow, complex integrators
and general scientific correctness are not proven. Historical seven-control
independent validation remains PENDING — APPROVED RUNNER UNAVAILABLE. No private
benchmarks or answer keys were accessed. Recommended next step: Gemini reviews
these bounded admission and CI corrections before any publication authorization.
