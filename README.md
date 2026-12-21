# EpsilonMu

**Experimental development version `0.5.3.dev0`.** Agent output includes a host-generated scientific report. It lists failed checks, the scope of verification, measured energy drift, and unresolved relationships. Add `--diagnostic-report` to `epsilonmu debug simulation.py --agent` for a separately approved structured model diagnosis within the same request and time budgets. The original structured answer is kept separately from the checked report.

In the v0.5.2 two-oscillator pilot, local Qwen3 completed evidence synthesis after an approved timestep experiment. With the correct oscillator, it cited the passing energy check but still suspected a defect. With the unstable oscillator, it copied a dimensionless drift ratio into a percentage. The v0.5.3 report derives percentages and thresholds from verifier metrics. For example, a drift ratio of 0.005025 is 0.5025%, and a ratio of 20,750.64 is 2,075,064%.

Each proposed defect names a testable claim, cites evidence IDs, and gives the model's reasoning, uncertainty, and assessment of support and contradiction. The host evaluates only the typed claim. For example, a passing finite-state check contradicts a claim of nonfinite observed samples. It leaves long-term stability open. A measured decline in drift supports timestep sensitivity; the cause remains open. Free-text explanations and alternative models remain advisory even when a cited check fails. Unknown references and unsupported claims cannot change the verdict. The model can abstain, report insufficient evidence, leave a suspicion unverified, or request further evidence.

The initial v0.5.3 publication audit ran 153 public tests and identified three integrity defects. The updated public regressions exercise those defects with synthetic inputs and mocked providers. Historical seven-control independent validation: **PENDING — APPROVED RUNNER UNAVAILABLE**. The earlier live correct-oscillator result was one exploratory evaluation on v0.5.2.

Each verification run assigns an ID and records how each check obtained its evidence. A user-defined scalar bound can fail under the display name `energy`; it establishes only a bounds failure. Confirming excessive mechanical-energy drift requires applicable measurements, a threshold, and a consistent failed comparison in the cited run. Instrumented series inferred from variable aliases are marked as candidates. A restoring-direction comparison refers to a component in a particular integration block. Opposite outcomes within one scope remain unresolved, and component evidence alone cannot confirm a system-wide claim. These records describe what the host checked; they do not authenticate the simulation's own input data.

The public comparison harness uses the `paired-diagnosis-v2` protocol. Modes B and C answer the same final question with the same schema and confidence target. C also receives deterministic findings and approved tool evidence. The scorer compares the original answers, and the local records keep raw final answer text separate from the host's checked conclusions. The v2 scorer rejects historical and unversioned runs. See [the evaluation protocol](evaluation/README.md).

Independent revalidation of the previous `0.5.1.dev0` checkpoint ran all 111 public tests successfully and repeated seven established synthetic controls twice. The verifier detected the reversed restoring direction after the spring variables were renamed. The other six verdicts stayed unchanged. A separate loopback HTTP test confirmed that each retry required approval for its destination and payload and that denying a retry prevented a second transmission.

The controls used a mock planner. Only the timestep-refinement case generated new experimental evidence. The spring check established the direction of linear acceleration, leaving its magnitude unverified. Performance on unseen models, live-model reasoning, and native credential storage remain unverified. Simulation code still runs with the researcher's host permissions.

Independent validation of experimental v0.3 commit `0c938d0` reproduced four previously evaluated cases. All 60 public tests passed. The verifier recognized projectile and oscillator dynamics and flagged an Earth-gravity discrepancy. It missed a gravitational radial-law discrepancy and detected oscillator energy growth without diagnosing Euler instability. Private timestep refinement correctly declined unequal durations. A public equal-duration control reduced drift. Accuracy on unseen simulations remains unknown.

**Status: early experimental development.** EpsilonMu is not suitable for validating production scientific results. Passing available checks does not establish that a simulation is physically correct.

**An agentic debugger for computational physics.**

Scientific code can execute successfully while still producing physically incorrect results. EpsilonMu extracts symbolic relationships from Python AST and runs bounded numerical experiments. The v0.4 development branch adds an optional provider client. The inspect, verify and debug commands continue to operate locally and produce deterministic findings.

### Bounded helper calls in v0.5 development

Direct module-defined scalar helpers now contribute integration-step analysis
when positional bindings, returned state and the callable itself are established
in a closed module. Python statement order, original execution, component identity
and independent coverage remain required. Ambiguous bindings, effects, nested
control flow and incomplete returns abstain. Refinement retains the original call
and checks the caller timestep and duration. This does not support arbitrary
Python functions or prove physical-law correctness. See [the exact helper
contract](docs/helper-control-flow.md), including the separate limits of history
sampling and execution coverage.

### Verified history sinks in v0.5 development

One unaliased built-in list with an unconditional final `history.append(x)` in a
bounded top-level range loop can now receive execution-backed history coverage.
The host derives the expected step/value sequence; original runtime append events
must match its source, component, invocation, ordering and exact numeric values.
Repeated samples are retained. Unsupported or incomplete histories remain UNKNOWN.
The scoped finite-history check does not establish global finiteness or upgrade
legacy sampled-series or restoring-direction coverage. See [the history-sink
contract](docs/history-sink-coverage.md) for the 256-step limit and other exclusions.

Two distinct updated scalar components may also be recorded in two separate
unaliased lists with consecutive final appends in the same bounded loop. The host
checks the complete interleaved observation stream before verifying either sink.
`VerificationReport.history_alignment` references their separate evidence records
only when source/run/invocation and complete step/index schedules agree. This
establishes sample correspondence, not conservation, physical elapsed time or
global correctness. Unsupported or incomplete pairs remain unresolved. See the
[dual-history contract](docs/dual-history-verification.md).

## Quantum Foundations Q0.1 (experimental)

The separate `epsilonmu.quantum` API verifies supplied two-component complex
states and 2x2 matrices: normalization, Hermiticity, unitarity, eigenpair residuals,
conditional sampled energy conservation, and comparison with one analytical
two-level benchmark (`hbar=1`). Results retain input digests, assumptions,
tolerances, residuals and scope. Unsupported evidence remains UNKNOWN.
Normalization, energy conservation and unitarity alone do not establish correct
Schrödinger evolution. This API does not infer runtime coverage or change the
classical verification pipeline. See the [Q0.1 contract](docs/quantum-foundations-q01.md)
for numerical methods, independent reference evidence and exclusions.

### Quantum dynamics Q0.2 (experimental)

`epsilonmu.quantum_dynamics` separately checks interior central-difference equation
residuals and exact dyadic two-grid agreement for supplied two-level trajectories.
Its acceptance envelope includes conditional truncation and explicitly declared
sample uncertainty; results retain timestamps, Hamiltonian identity and stencil.
Uniform-grid agreement establishes no convergence order or global dynamics.
Central differences have aliasing/checkerboard blind spots. See the
[Q0.2 contract](docs/quantum-dynamics-q02.md) for assumptions and numerical evidence.

### Quantum benchmarking Q0.3 (experimental)

`epsilonmu.quantum_benchmarking` generates bounded binary64 analytical references
for Rabi, diagonal and mixed-Pauli two-level models. Comparison validates model
identity and records separate raw-vector, physical-ray, norm and energy metrics;
it does not normalize, interpolate or phase-fit candidate samples. A nine-check
registry supports one-pass, individually authorized deterministic investigations.
The public runner uses injected engineering controls, not blind validation.
QuTiP is unavailable and no independent numerical reference-backend result is
claimed. See the [Q0.3 contract](docs/quantum-benchmarking-q03.md).

## Optional AI configuration

For Ollama, EpsilonMu sends `"think": false` by default so compatible models such as Qwen3 can use the output budget for the final JSON answer. In the local AI configuration, set `ollama_think` to `true` to request thinking or `null` to use the server default. EpsilonMu reads only `message.content`. A separate `message.thinking` field never supplies the answer.

### Experimental v0.5 investigation

Agent planning uses a direct JSON action or stop object. Ollama receives the proposal schema in the approved request; research commentary and connection probes retain their separate commentary schema. When equal-duration refinement is available for excess energy drift, the deterministic planner selects the experiment. The model can confirm that plan and predict the outcome; only researcher approval permits execution. Rejection logs contain a fixed validation category without model text, arguments, research observations or credentials.

In 0.5.1 each transmission, including a rate-limit retry, presents the destination and payload again. Declining ends the request before another attempt is charged or sent. Authorization records contain only the retry index and approval decision. Reports label baseline observations, baseline checks, contextual references, model hypotheses and new experiments. A prediction of WARNING can agree with a contextual reference without confirming a parameter error. UNKNOWN is compared as INCONCLUSIVE while the original check status remains visible.

The harmonic-oscillator sign check follows paired position and velocity updates and resolves scalar assignments at the point where velocity changes. For a demonstrably linear acceleration about zero displacement, it checks whether the coefficient is negative. This checks direction only. Unknown coefficient signs, nonlinear or offset laws and unsupported control flow can leave the relationship unverified. Coverage lists registry relationships separately from model recognition.

`epsilonmu debug examples/orbit/bad_timestep.py --agent --max-steps 4 --max-attempts 4 --max-tokens 16000 --deadline 60` enables model-assisted investigation of a trusted simulation. Configure a provider and explicitly enable all three evidence categories first. Each provider request shows a payload preview. Baseline execution and each proposed tool require researcher approval. The default debug command still works offline.

The agent proposes bounded, testable predictions about a named deterministic check or whether one equal-duration timestep refinement will reduce energy drift. Other actions retrieve static relationships, model recognition, numerical observations or existing evidence. Its JSON report records the source hash, baseline outcome, measured values and provenance, check IDs, model predictions, supporting or contradicting tool records, experiment conditions, budget use and stopping reason. Only deterministic results assess predictions. Agreement with an existing baseline check supplies no independent experimental confirmation. A decrease in drift supports sensitivity to the timestep under the tested conditions.

Use `--timeout` for simulation execution, and optionally `--max-cost` with `--rates INPUT OUTPUT` for a local cost estimate. The investigation uses one shared in-memory provider budget. Deadlines are cooperative. Inspect untrusted output as data and run only trusted simulations: the original script executes on your machine. A declined request, unsupported model, repeated action, invalid proposal, provider failure or exhausted budget can leave the investigation incomplete. The recorded baseline verdict retains its original scope. Live inference and native keyring integration remain unverified.

Run `epsilonmu providers list`, then `epsilonmu configure`. Choose the provider, a model available to your account or local server, the API base URL, an authentication method, and the allowed evidence categories. Configuration defaults to loopback-only access and an empty sharing policy. Use `127.0.0.1` or `[::1]` for local servers. Cloud connections require HTTPS and explicit remote configuration.

| Provider | Authentication | API |
|---|---|---|
| OpenAI | OPENAI_API_KEY or native keyring | [Chat completions](https://platform.openai.com/docs/api-reference/chat/create) |
| Anthropic | ANTHROPIC_API_KEY or native keyring | [Messages](https://platform.claude.com/docs/en/api/messages/create) |
| Gemini | GEMINI_API_KEY or native keyring | [Generate content](https://ai.google.dev/api/generate-content) |
| Ollama | Local server, no key | [Chat](https://docs.ollama.com/api/chat) |
| OpenAI-compatible | EPSILONMU_API_KEY, native keyring, or none | Chat completions with JSON response format |

Install `pip install -e ".[credentials]"` to enable supported native OS credential stores. With environment authentication, set the variable outside the configuration file. The saved path is printed by configure. Use `epsilonmu config show` to inspect nonsecret settings and `epsilonmu config reset` to remove the active configuration and its active keyring entry. Reset before switching keyring accounts if you want the old credential removed. Model names and endpoint paths are public configuration identifiers. Never embed secrets there.

`epsilonmu providers test` previews a fixed connectivity prompt and asks for confirmation before sending it. Cloud probes can incur usage charges. To interpret selected research evidence programmatically:

```python
from epsilonmu.ai.client import Client, Evidence
from epsilonmu.ai.configuration import load

def approve(preview):
    print(preview)
    return input("Send this payload? [y/N] ").lower() == "y"

client = Client(load())
evidence = Evidence(measurements=("Observed drift: 2.1%",),
                    hypotheses=("Timestep sensitivity suspected",))
advisory = client.interpret(evidence, approve)
print(advisory.commentary)
```

Enable each required category during configuration. Supply deterministic conclusions separately in `Evidence.conclusions`. The response schema accepts only commentary, with token counts taken from the provider envelope. Keep the original verification report alongside any interpretation. Commentary can be inaccurate. Previews exclude authentication headers and redact configured keys and common credential assignments. Review the entire payload for confidential content. A custom or local endpoint must be trusted, since the receiving server controls its own logging and onward routing. For offline Ollama use local weights and disable cloud features on the server.

Edit the nonsecret numeric fields in the config file to set `max_input`, `max_output`, `context`, `requests`, `timeout` (seconds), and `retries`. Input admission uses UTF-8 byte length plus a framing allowance as a conservative estimate. Output limits are sent to the server. Each client enforces its configured attempt limit, including retries. Clients can also share an investigation budget. Only short HTTP 429 retries are automatic. Usage totals sum valid directional counts from accepted, rejected, and readable HTTP error responses. The unknown_usage counter counts attempts with either direction missing. A subtotal of zero with unknown usage does not establish zero billing. With reliable model-specific prices per million tokens, call `advisory.estimated_cost(input_rate, output_rate)`. This is a simple estimate excluding discounts and special billing categories. It cannot enforce an exact spending limit.

## Investigation limits and subprocess environment

The integration audit found that simulation children inherited provider keys and that malformed commentary could discard usage data. The runner now constructs a fresh environment for every baseline, trace and refinement child. It uses the current Python executable by absolute path, sets the headless Matplotlib backend, and copies only system-root, temporary-directory and locale settings (`SYSTEMROOT`, `WINDIR`, `TEMP`, `TMP`, `TMPDIR`, `LANG`, `LC_ALL`, `LC_CTYPE`). Use the explicit Python argument `verify_file(script, forward_env=("LAB_DATA_DIR",))` or the same argument to `investigate_timestep` for a trusted simulation that needs extra variables. Forwarded variables are visible to the entire child process. Choose only nonsecret settings. This environment restriction is not a security sandbox. Scripts still run with the user's filesystem and other host permissions.

```python
from epsilonmu.ai.budget import Budget
from epsilonmu.ai.client import Client

# Example prices only. Supply verified prices in one currency per million tokens.
budget = Budget(max_attempts=6, max_tokens=8000, max_cost="0.05",
                rates=("1", "3"), deadline_seconds=30)
first = Client(config, budget=budget)
second = Client(config, budget=budget)
```

Share the same in-memory object across clients in one investigation. It reserves estimated input and maximum output before each transmission. Once the attempt ends, measured counts replace reservations independently for each direction. Unknown directions retain their estimates against the limit. The ledger distinguishes successful interpretations, rejected responses, failed attempts, and attempts with incomplete usage. Retries consume fresh reservations. A request that fails before dispatch approval consumes none. Requests already in flight, unreported server work, model-specific billing rates, and inaccurate token estimates can cause actual bills to exceed estimates. For mixed models, use conservative shared rates. The monotonic deadline limits admission, retry waits and per-attempt timeouts, and rejects late results. It cannot cancel provider-side execution or forcibly interrupt a stalled custom transport. No billing reconciliation or cross-process limit is provided.

Live inference compatibility and native OS credential storage remain unverified. Tests use synthetic credentials, mocked providers and a loopback HTTP fixture.

## Install

Use Python 3.10 or newer:

```bash
python -m pip install -e .
python -m pip install -e '.[test]'
pytest
```

EpsilonMu requires SymPy (`>=1.12,<2`) at runtime. Target simulations may additionally require NumPy, SciPy, Pint, or Matplotlib in the same Python environment. Native credential-store support uses the optional `credentials` extra.

## 30-second example

```bash
epsilonmu inspect examples/oscillator/unstable.py
epsilonmu verify examples/oscillator/unstable.py
epsilonmu verify examples/oscillator/correct.py
```

Expected summary:

```text
EpsilonMu | unstable.py | harmonic oscillator
Numerical checks:
  PASS    finite states: All supplied state samples are finite
  FAIL    energy: Maximum relative drift ...
Overall: FAILED
```

An ordinary standalone Python script can be inspected without adding an EpsilonMu API. EpsilonMu runs a temporary copy once and traces bounded numeric scalars and arrays, including function locals. It also reads simple labeled numbers from stdout. Observations record whether they came from static source, stdout, instrumentation, or explicit output. A script may still print `EPSILONMU_JSON:` followed by a JSON object to declare specific evidence. Supported explicit fields are `states`, `kinetic` and `potential`, `linear_momentum`, `angular_momentum`, paired `timesteps` and `observables`, `constraints`, and an optional `units` map. A successful run with no checkable evidence yields `UNKNOWN`.

Checks are conditional on model assumptions: energy conservation applies to a closed conservative system, and momentum conservation requires a closed system. Automatically recovered energy drift is a warning when EpsilonMu cannot establish a conservative mechanics model. `inspect` exposes classification confidence, structural evidence, relationships, source lines, and dependency edges. Passing available checks is not proof that the physical model is correct.

## Commands

```text
epsilonmu inspect SCRIPT
epsilonmu test SCRIPT [--timeout SECONDS]
epsilonmu verify SCRIPT [--timeout SECONDS]
epsilonmu debug SCRIPT [--timeout SECONDS] [--max-experiments N]
```

`test` and `verify` currently share a deterministic pipeline. Overall outcomes are `VERIFIED`, `FAILED`, and `INCONCLUSIVE`; individual checks use `PASS`, `FAIL`, `WARNING`, or `UNKNOWN`. `VERIFIED` requires an identified model and at least one supported physical check, and still covers only the checks EpsilonMu ran. Finiteness alone is `INCONCLUSIVE`. `debug` reports symbolic relationship failures as hypotheses and tests a timestep hypothesis when it finds energy drift, a literal `dt`, and one `range(N)` loop. It halves `dt` on temporary copies and scales the loop count to preserve simulated duration, up to two experiments by default. A decrease in drift supports a numerical-error explanation; it does not validate the force law. Exit code is 1 on `FAILED`, 0 on other outcomes, and 2 for invalid command input.

## Architecture

```mermaid
flowchart LR
  A[Python AST] --> B[Inert symbolic relationships]
  B --> C[Dependency graph and model evidence]
  C --> D[Mechanics rule registry]
  A --> E[Temporary-copy runner and tracer]
  E --> F[Observations with provenance]
  D --> G[Structured verification]
  F --> G
  G --> H[CLI and bounded experiments]
```

The runner copies one script to a temporary working directory and applies a timeout, but **does not isolate code from the host**. Only run scripts you trust. Local sibling imports, input files, subprocesses, native extensions, and code that depends on its original path may need adaptation or may escape the intended bounds. No command edits the target file.

## Supported physics and roadmap

The deterministic classifier recognizes selected restoring, two-axis constant-acceleration, and Newtonian central-force structures. Context from docstrings, comments, function names, and metadata is treated as fallible evidence. The mechanics registry represents `F = ma`, `p = mv`, `K = ½mv²`, uniform-field `U = mgh`, spring `F = -kx` and `U = ½kx²`, gravitational `F = Gm₁m₂/r²` and vector acceleration, `E = K + U`, and constant-acceleration position and velocity formulas. The symbolic subset normalizes reordered products, powers, division, `pow`, `sqrt`, and `hypot`; unsupported Python expressions remain unverified. The dimensional foundation covers mass, length, time, electric current, and temperature, with derived mechanics dimensions. The runtime plausibility registry still supports declared SI units and cautious parameter checks. Earth-surface text plus an SI hint or explicit `"environment": "earth_surface"` and units enables a **reference warning** for local gravity; an unusual value alone cannot establish a bug. Only mechanics is implemented. The experiment loop tests timestep sensitivity. Provider commentary is optional and separate from the experiment results.

## Contributing

Inspection binds candidate roles from shared integration steps in scalar component updates and from explicit SI string annotations such as `load: "kg"`. Multiple candidates can share a dimension. Strong gravitational intent enables a component-level radial exponent check. A matching radial power alone does not establish the coefficient or the physical origin of a force.

Timestep experiments also accept a single top-level loop of the form `while clock < end` with one unconditional `clock += step`. The start, step and end must resolve to fixed numeric literals. The experiment checks the actual floating-point step counts before comparing drift. Refined runs that would change duration, nested integration loops, and early exits are unsupported. Explicit synchronized energy series provide the strongest drift evidence.

Symbolic comparisons use SymPy on expressions constructed from the AST. For example, distributing a scalar across a sum of indexed components preserves equivalence. Fixed integer component reads, NumPy square and square root, and selected unary functions are supported. Role binding still relies on aliases for several laws. Results for arbitrary variable names, conditional assignments and general array broadcasting are incomplete.

Run `pytest` and include a correct/broken example pair for new checks. State the physical assumptions, an injected defect the check catches, and a counterexample it cannot catch. Avoid claiming that a heuristic proves correctness.
### Scope of oscillator verification

For supported scalar updates, the checker symbolically follows assignments through one integration step and compares the final velocity with its entry value. It checks whether the net acceleration points back toward equilibrium, assuming a nonzero timestep. Reports identify the component and source lines. A passing sign check leaves the physical spring constant, energy conservation and numerical stability as separate questions. An unresolved coefficient sign, ambiguous state mutation or unsupported integration scheme leaves the direction unverified.

The analyzer folds supported scalar constants in Python evaluation order using native integers and floats. To certify direction, it also replays every iteration of a bounded `range` loop from known initial values and compares the entry and exit velocities. The symbolic coefficient describes the algebraic term. Replay describes the direction for that particular trajectory. Instrumented simulation measurements, such as energy drift, have separate provenance. Rounded-away velocity increments, nonfinite arithmetic, unsupported operations, unknown inputs and replay-budget exhaustion leave the direction `UNKNOWN`.

Oscillator trajectory verification also requires the instrumented simulation run to observe the loop body and agree with an independently derived host schedule. The host establishes expected component/invocation step counts and loop-header counts for a bounded subset of literal-range loops, literal Boolean branches, and simple local calls. Only schedule agreement assigns `execution_coverage=source_schedule`. Unsupported schedules, missing observations, or count mismatches leave runtime direction and block execution `UNKNOWN`. An uncalled block can retain its separately labeled static assessment; `NOT_EXECUTED` requires the host schedule to establish absence for that component. This provenance assumes trusted simulation code and instrumentation.

The child trace contract uses schema version 1, the run ID, source digest, observer completion, coverage counters, and unique rows per component and invocation. These checks establish coherence only: matching child-generated counters cannot independently exclude missing steps or invocations. Execution-backed PASS/FAIL additionally requires host schedule agreement and the existing complete-step Python replay and numeric-direction checks. Early exits may remain unverified. The [execution-trace contract](docs/execution-trace-trust-boundary.md) describes the supported subset and limits; this is not a security sandbox or authentication against fabricated observations.

Recovered finiteness is scoped to numeric bindings examined at supported sampling boundaries. Conversion failures, unsupported types, size/storage limits, exhausted inspection/event budgets, or interrupted tracing produce explicit coverage gaps. A gap prevents a finiteness PASS; an actual observed NaN or infinity can still establish FAIL. Unrepresentable finite integers are never replaced with infinity. Even without detected gaps, sampled finiteness does not establish complete-trajectory finiteness, stability, or physical correctness. See the [numerical observation contract](docs/numerical-observation-coverage.md).

Conservation and convergence checks use bounded exact arithmetic on supplied native Python integers and the exact binary values of finite floats to derive differences and ratios. Energy totals retain Python's original `kinetic + potential` rounding and mixed-type semantics before comparison. Checks accept at most 4,096 samples and 4,096-bit integer inputs, with a separate bounded size for derived fractions. Ratios that cannot be represented as finite float metrics, nonzero ratios that would underflow to zero, and exact/rounded disagreements at a decision threshold yield `UNKNOWN`. Zero or near-zero reference values remain unresolved. Existing float thresholds are retained; the convergence ratio remains a heuristic on the supplied observable differences, not a proof of general convergence or universal numerical reliability.

### Unreleased v0.5 development

Bounded range-loop timestep experiments can use one unambiguous structurally
inferred step, such as `h` or `delta`, when paired scalar integration updates
inside the actual transformed loop establish its role. Unused functions cannot
establish or obscure that loop's step. The step must have one preceding positive finite numeric
literal assignment. Multiple timestep roles, reassignment, unsupported initializers,
loop `else` suites, explicit `range` rebinding (including pattern captures), or
halving that loses the supplied value leave refinement unavailable. Legacy
`dt` and supported clock-loop paths remain available. An unrelated variable named
`dt` cannot override an established integration step. Temporary copies and
run-scoped measurements remain separate from the unchanged source and baseline.
Reduced drift supports timestep sensitivity under the supplied assumptions;
it does not validate a force law or establish convergence. Complex integrators
whose step role cannot be established still require the supported legacy path.

See [the public development workflow](docs/workflow-improvements.md) for isolated
uv environments, the reviewed lockfile, public-test CI and incremental Ruff checks.
The optional synthetic Streamlit dashboard remains in its separate worktree.
