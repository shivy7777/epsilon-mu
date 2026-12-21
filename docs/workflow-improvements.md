# Public development workflow

These changes selectively adapt the independently authored workflow-improvements
worktree to the published v0.5.3 source. That worktree remains untouched. Its
optional synthetic Streamlit dashboard is not integrated or installed here.

## Isolated, locked environment

Use the installed uv 0.13.6 from the repository root (PowerShell):

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$PWD/.venv-workflow"
$env:UV_NO_ENV_FILE = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
uv sync --locked --python 3.12
uv run --locked --no-sync python -m pytest tests -q -p no:cacheprovider
uv run --locked --no-sync ruff check epsilonmu tests evaluation
uv run --locked --no-sync ruff format --check tests/test_refinement_roles.py tests/test_helper_calls.py epsilonmu/helpers.py tests/test_history_sinks.py tests/test_dual_history.py epsilonmu/history_coverage.py epsilonmu/quantum.py tests/test_quantum_foundations.py tests/test_quantum_numeric_edges.py epsilonmu/quantum_dynamics.py tests/test_quantum_dynamics.py epsilonmu/quantum_benchmarking.py evaluation/quantum_benchmark.py tests/test_quantum_benchmarking.py tests/test_quantum_benchmark_runner.py
git diff --check
```

The dev dependency group supplies pytest and Ruff. Runtime dependencies remain
SymPy only; no dashboard or provider credentials are required. Do not use
`--active` or point this environment at the existing development `.venv`.
Use `.venv-workflow-310` with `--python 3.10` to check the second CI interpreter.

`uv.lock` fixes resolved runtime/dev packages, including Python-version markers.
`--locked` rejects stale metadata; `--no-sync` runs the already-installed lock.
For a deliberate dependency update, run `uv lock`, review the lock diff, then
repeat validation. The lock does not pin OS images, action-tag contents, the
interpreter distribution or isolated build-tool resolution bit for bit.

## CI and incremental style checks

`.github/workflows/public-ci.yml` runs public tests on Python 3.10 and 3.12.
It uses read-only repository permissions, disables persisted checkout credentials,
and has no private inputs, artifact uploads or privileged pull-request trigger.
The whitespace gate fetches history and compares the PR base or push's previous
revision against the checked-out GitHub SHA. New-branch/manual runs without a
base compare the tracked snapshot against an empty tree. A clean working-tree
`git diff --check` alone would miss whitespace already recorded in commits.
Local validation does not establish that GitHub Actions ran; remote CI remains
unverified until an authorized push and workflow run.

Ruff lint initially gates selected correctness rules (`E9`, `F63`, `F7`, `F82`)
on `epsilonmu`, `tests` and `evaluation`. Private/local artifact exclusions remain
in force. Formatting gates the refinement/helper/history regression modules and new helper/history implementations explicitly;
legacy-wide formatting is deferred to avoid unrelated source churn. Add new
Python files to that explicit check as the project grows. Passing these narrow
checks is not a claim that every lint rule or legacy formatting check passes.
