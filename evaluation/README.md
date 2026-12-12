# Paired scientific diagnosis pilot

For an opt-in v0.5.3 reporting test on the correct public oscillator only, run

```powershell
.\.venv\Scripts\python -m evaluation.run --correct-report
```

Review and approve each action and loopback transmission interactively. The `paired-diagnosis-v2` protocol gives standalone and tool-assisted models the same final instructions, schema, source and declared context. Both report an intended model, whether a defect is established, root cause, supporting and contradicting evidence, uncertainty, confidence and abstention. Source-line evidence is available in either arm. The assisted arm also receives the agent's findings and tool records.

Compare the exact final Ollama message content in raw_diagnostic_content with response and, in Mode C, scientific_report. These local records may contain confidential model text. Audit each assessment using its raw assertion index. Only the typed predicate is eligible for evidence support. The host does not certify the model's prose or convert a successful refinement into a confirmed cause. A malformed final response leaves the baseline report available in Mode C, with the raw content recorded separately for authorized local evaluation. An unreported historical tolerance remains unknown.

Run from the repository root in the EpsilonMu virtual environment. The harness is optional and unpublished. The two public examples are engineering controls. Neither is an unseen test.

## First controlled comparison

```powershell
.\.venv\Scripts\python -m evaluation.run --public-pilot --trials 1
```

This schedules six records. A human approves each scientific action and each exact outbound payload. Only loopback Ollama with qwen3:8b is supported. Run with an already installed model. Decline any unwanted action. The pilot removes each public example's answer-bearing first-line docstring from its temporary working copy, preserving source line numbering. Original files remain untouched. All modes receive the same neutral simulation.py snapshot and appended context comment. Both hashes are recorded. The deterministic analyzer may have limited support for context conveyed through comments.

Mode A invokes the existing inspection, verification and debugging APIs, reusing the baseline for up to one refinement. B makes a single structured diagnostic request with the source and context. C first invokes the existing bounded agent. Its internal planner receives its usual deterministic evidence. A final evaluation-only request gives Qwen the same source and diagnostic task as B, plus the agent records. Agent selections, hypotheses, observed changes and final answers remain separate in the JSON. Only trusted operator-supplied simulation code executes. Do not put model output into a case manifest.

Both model modes use the same model settings and per-mode ceiling. C may consume multiple approved requests before its final answer. Resource exhaustion and malformed answers count as incomplete trials. Report completion rates alongside conditional accuracy. A gain from B to C measures the whole assisted system, including deterministic findings, host policy and additional inference. It cannot isolate improvement in the model's intrinsic reasoning. A helps identify how much performance the deterministic system already provides.

## Independent cases

The custodian supplies a UTF-8 JSON object with exactly seven string fields: id, simulation (a trusted self-contained Python file relative to the manifest, or an absolute path), context, units, assumptions, observation_protocol, criteria. Use neutral IDs. Review source, comments and declared conditions for inadvertent diagnostic labels before freezing inputs. Avoid cases dependent on sibling files or their original path. The context is appended as a JSON-escaped comment; the expected observation protocol is descriptive. Freeze expected diagnoses and supporting evidence separately, including acceptable alternatives and abstentions. Include valid systems, incorrect laws, numerical instability, context-dependent discrepancies and insufficient evidence.

```powershell
.\.venv\Scripts\python -m evaluation.run --case C:\custodian\case.json --trials 3
```

The runner has no answer-key argument. Keep inputs, keys and private results on a custodian-controlled account or machine inaccessible to developers. Git ignore rules provide no access control. Runtime isolation is not a sandbox for arbitrary simulations. Local JSON contains scientific findings and model answers and must stay in protected storage. The consent preview includes the actual payload. Avoid recording the terminal. Only the score-only comparison report is intended for sharing after review.

## Adjudication and scoring

1. Before running, preregister a coding vocabulary for each case, accepted physical models, diagnoses, anomalies, expected abstention and what evidence could discriminate the alternatives. Lock the key. Key records are indexed by the SHA-256 of the common UTF-8 evaluation snapshot (available via the pure snapshot function). Each contains input_hash, models and diagnoses (arrays of acceptable codes), anomaly (true, false, or null for indeterminate), and should_abstain (boolean).
2. Freeze the original run JSON bytes. Give independent reviewers shuffled final model answers and corresponding numbered sources and evidence. Code model identification from intended_model and diagnosis from disposition and root_cause under the same vocabulary in both arms. Exclude the separate host-generated scientific_report from this assessment of the model's own answer. Hide mode labels and expected answers during initial coding. Tool citations can still reveal the arm. Reviewers should adjudicate substantive claims individually, checking cited line numbers or evidence records and whether each actually supports the assertion. Record disagreements before reconciliation. Credit an experiment as useful only when its measured outcome bears on a preregistered alternative, including informative negative results. Never use verifier agreement as a ground-truth label.
3. Supply a reviews JSON object indexed by SHA-256 of each run file's original bytes. For a completed run store input_hash, model, diagnosis (coded labels), anomaly (true/false/null), abstain, useful_experiments (integer), and claims. Each claim has role (diagnosis or supporting), refs (array of reviewer-verified source or evidence locators), and supported (boolean). For an errored run supply just input_hash. A correct but unsupported diagnosis earns correctness and zero supported-diagnosis credit. The scorer depends on reviewer accuracy.
4. Run the offline scorer:

```powershell
.\.venv\Scripts\python -m evaluation.score evaluation-results\RUN_ID C:\custodian\keys.json C:\custodian\reviews.json
```

The scorer writes scores.json and comparison.md locally. It requires the protocol identifier on every input row, including failures. Unversioned, historical and mixed-protocol records cannot be scored by this scorer. Keep historical scores with their original protocol and use a fresh result directory for new trials.

For B and C the scorer takes defect_established and abstain directly from the validated model response. A uses independently adjudicated labels. False positives and missed anomalies use their respective known-negative and known-positive denominators. Confidence in both arms is the probability that the final diagnosis and abstention decision are appropriate. The Brier event requires a correct coded diagnosis, a correct defect determination when the key supplies one, and an appropriate abstention decision. This separates calibration from evidence quality. Traceability measures the fraction of adjudicated claims with verifiable references; unsupported claims are counted separately. Unknown usage is explicitly reported. Optional --rates INPUT OUTPUT estimates token cost using user-supplied rates; otherwise cost is unavailable. No electricity or hardware cost is inferred.

Mode order rotates across cases and repetitions. Trials use fresh clients, budgets and temporary paths. The Ollama server can retain model caches and its tag and sampler defaults can change. Record the local model digest, server version, hardware, sampler defaults and rate currency separately before comparing sessions. Use identical settings across arms and inspect paired case/trial rows, including missing responses. Report descriptive differences and denominators. Repeats of the same case do not increase the number of independent scientific systems.
