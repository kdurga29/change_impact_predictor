# Engineering validation — 2026-12-02

## Post-recovery acceptance

Ubuntu recovery is verified. The complete suite passes **98 tests, 0 failures, 0 errors, 0 skips**, all optional flags enabled, using temporary PostgreSQL and isolated heavyweight processes. [Fresh aggregate/output](./benchmarks/recovered-complete-suite.json). All four former live failures also pass in the [focused run](./benchmarks/recovered-four-live.xml).

Fresh production-browser acceptance passes **3 platform scenarios plus 1 actual AI scenario**, including real inference, approval, Docker verification and cited model-selected investigation. [Platform](./benchmarks/recovered-platform-browser.xml), [AI](./benchmarks/recovered-browser-browser.xml), [actual workflow](./benchmarks/browser-runtime.json). Both pinned images pass refreshed containment probes. Fresh advisory audits, TypeScript, dependency compatibility, PostgreSQL restore and configuration-only Compose validation pass within the [production review's limits](./production-readiness.md).

Both fresh guided public tqdm model attempts fail unchanged regression tests. [Actual attempts](./benchmarks/llm-patch-verification.json). The independently supplied published minimal forwarding fix passes Docker verification, reproduces test_enumerate on the buggy snapshot and preserves signature/test inventory. [Reference evidence](./benchmarks/recovered-tqdm-reference.json). This is not a successful model-generated public repair.

The frontend/project structure and completed training experiments are preserved. Only local startup/validation orchestration changed: await guest startup before attestation and keep WSL alive during acceptance. Nothing was published or deployed. [Current delivery](./implementation-report.md), [commands](./verification.md).

All unavailable-runtime results and training experiments below are historical evidence; they do not describe current runtime availability or new experiments performed after recovery.

## Historical security and runtime continuation

Latest disk-lock investigation: [measured WSL diagnosis](./wsl-disk-lock-diagnosis.md). Elevated inspection found actual Windows memory exhaustion followed by VHD flush failure (`0xC000009A`), the original single-thread VM worker and a persistent sharing conflict. No named disk handle was found, so the exact remaining kernel reference is unproven. Graceful HCS shutdown timed out; a guarded normal Host Compute Service stop remains pending. No destructive recovery or repeated Windows restart. Application test counts and GNN results below were not rerun during this diagnosis-only continuation.

Complete suite: **94 passed, 4 failed, 0 errors, 0 skipped**. Production browser suite: **3 passed, 0 failed, 0 skipped**. [Current tests](./benchmarks/final-automated-validation.json), [current production-readiness review](./production-readiness.md). The four runtime gates remain blocked by the same WSL disk lock; the AI browser readiness failure is retained separately. No imported repository code ran on the host; nothing was published or deployed.

Security updates removed all 26 reported pip/setuptools/Transformers advisory entries, subject to the CPU-wheel/native/OS limitations in the review. Actual CodeBERT and semantic MCP still pass after the update. Production HTTPS-origin configuration is validated before database access. A real local PostgreSQL application-data backup/restore passed; deployment-host disaster recovery remains unverified.

## Expanded initialization-sensitivity evaluation

All six repository assignments and training seeds **42, 43, 44** were declared before evaluation. Completed **54 actual GNN fits at 80 epochs**, alongside conventional/static models on identical held-out identities. Actual elapsed time **207.93 seconds**. [All predictions, partitions, seed results and checkpoint hashes](./benchmarks/training-seed-comparison.json).

| Model | Mean AP over assignments/seeds | Min–max individual AP |
| --- | ---: | ---: |
| static_distance | 0.3006 | 0.0909–0.6944 |
| logistic | 0.3261 | 0.1167–0.7166 |
| gradient_boosting | 0.2704 | 0.0850–0.7303 |
| xgboost | 0.1811 | 0.0500–0.3534 |
| sage | 0.4246 | 0.2000–0.7751 |
| gat | 0.4277 | 0.0909–0.7440 |
| gcn | 0.4308 | 0.0909–0.7433 |

These are **the same 191 unique observations / 45 positives and three projects**, reused across assignments and initializations. Ranges describe sensitivity, not confidence intervals or new labels. No best seed/architecture was selected using test results; no model was promoted.

```powershell
.venv/Scripts/python.exe -m scripts.evaluate_training_seeds datasets/prepared models/training-seed-evaluation --epochs 80
```


## Earlier continuation evidence

## Resumed validation — 2026-12-02

Fresh complete suite, all runtime flags enabled: **85 passed, 4 failed, 0 errors, 0 skipped**. [Actual output](./benchmarks/resume-automated-validation.json). The former complete-suite report is retained separately. No unavailable integration is converted into a skip or mocked success.

The fresh [AI browser run](./benchmarks/resume-runtime-browser.json) timed out after 60 seconds waiting for API readiness; its report has no executed browser test cases. With real unavailable Redis configured, a separate API request returned **HTTP 503 / Rate limiting service unavailable** in 2.40 seconds. [Measured cause](./benchmarks/resume-readiness-diagnosis.json): the global request limiter fails closed before the health route. No limiter bypass, mock integration or fabricated browser pass was introduced. TypeScript and modified Python editor diagnostics pass; the frontend source/design is unchanged.

WSL still fails to attach the existing Ubuntu disk with `Wsl/Service/CreateInstance/MountDisk/HCS/ERROR_SHARING_VIOLATION`. The active Windows environment reports kernel boot **2026-11-30 09:48:24 +05:30** and retains the same stuck VM (`vmwp` PID 18316 / `vmmemWSL` PID 21876, created December 2 at 13:13:30). The requested restart is not reflected in these observed kernel/process facts. Docker cannot be inspected, and Ollama/Redis loopback ports are unavailable. The original PostgreSQL service is running. [Fresh service evidence](./benchmarks/resume-service-status.json). No disk deletion, filesystem repair, distro unregister, host execution of repository code or automatic Windows restart was attempted.

### Expanded measured GNN evaluation

All **six** train/validation/test assignments across the three repositories were selected before evaluation and executed, with fixed training seed 42 and **80 epochs for each of 18 GNN fits**. The complete common comparison asserts matching held-out identities/labels/partitions for conventional ML and all GNNs. Actual elapsed time: **60.68 seconds**, including the six comparison runs in one process. Split seeds, raw predictions, metrics and checkpoint hashes are retained in [the expanded comparison](./benchmarks/repository-rotation-comparison.json).

| Model | Macro AP across six assignments | Min–max AP |
| --- | ---: | ---: |
| static_distance | 0.3006 | 0.0909–0.6944 |
| logistic | 0.3261 | 0.1167–0.7166 |
| gradient_boosting | 0.2704 | 0.0850–0.7303 |
| xgboost | 0.1811 | 0.0500–0.3534 |
| sage | 0.4664 | 0.2500–0.7417 |
| gat | 0.4268 | 0.0909–0.7109 |
| gcn | 0.4385 | 0.0909–0.7384 |

Every repository is held out twice (different train/validation roles), so test partitions now include tqdm's 116 observations/41 positives and PySnooper's 60/3, in addition to Cookiecutter's 15/1. **The same 191 observations / 45 positives are reused; these are not six independent datasets or new regression labels.** Only three projects/eight usable paired graphs are available. No architecture selection, production promotion, confidence interval or statistically supported superiority claim follows. More distinct repositories and independent regression pairs remain necessary. No new acquisition/replay or completed training experiments were repeated after recovery; imported code still runs only in attested Docker.

### tqdm repair diagnosis

The observed buggy return passes `start` into the progress wrapper, leaving Python `enumerate` with one argument. The published fixed reference passes it to the outer `enumerate`, preserving the function signature. Recorded model attempt 1 was a no-op; attempt 2 changed the default to 42 and retained the buggy return. Its explanation inverted the actual cause. [AST-based audit of the actual candidates](./benchmarks/tqdm-repair-diagnosis.json).

The existing statement-only edit contract excludes function-definition spans; a new regression test confirms that a whole-function/default-argument replacement is rejected. A no-op rejection is also tested. These contract stubs are not model inference. A fresh actual model repair and unchanged-test Docker verification remain blocked by WSL; the public repair remains **unverified**. No published fixed code has been substituted for generated output.

Reproduce the expanded benchmark without executing imported source:

```powershell
.venv/Scripts/python.exe -m scripts.evaluate_repository_rotations datasets/prepared models/repository-rotations --epochs 80
.venv/Scripts/python.exe -m scripts.diagnose_tqdm_repair
```

The frontend source/design was not changed. Current modified Python files pass editor diagnostics, syntax compilation and package compatibility checks. Focused evaluation/GNN tests passed 13 tests; candidate-edit contracts passed 3 tests. Full-suite outcomes above supersede those focused checks.

## Previous continuation evidence

The existing CodePulse project and frontend design are preserved. Free local dependencies and services were provisioned with approval. No publication or deployment occurred. Downloaded repository code ran only inside isolated Docker containers.

**Historical blocker:** WSL became unresponsive during final browser validation. After the approved service recovery, Windows reported `Wsl/Service/CreateInstance/MountDisk/HCS/ERROR_SHARING_VIOLATION`. Service restart, distribution termination and targeted VM shutdown had not released it. A Windows restart was recommended then; the [latest disk-lock diagnosis](./wsl-disk-lock-diagnosis.md) supersedes that recommendation with actual memory-exhaustion and disk-flush-failure evidence. No automatic restart was performed. Docker/Redis/Ollama passed earlier live checks but are currently unavailable. The actual runtime browser scenario first failed on SQLite disk I/O after inference, then could not start against the unavailable services. Per-run database isolation was added; its runtime retry is still unvalidated.

## Automated validation

Latest combined Python result: **83 passed, 4 failed, 0 errors, 0 skipped (actual JUnit aggregate)**. [Complete output](./benchmarks/automated-validation.json). All runtime flags are enabled; the failures are Redis and the three actual inference/Docker/API runtime checks because WSL services are unavailable. The temporary PostgreSQL cluster stopped cleanly; the original PostgreSQL service was preserved. The ordinary API was found stopped during recovery, then restored on port 8000; its health check passes with optional execution disabled.

Heavy ML/MCP files run in fresh sequential processes to avoid retaining two CodeBERT instances in one Windows memory budget. The earlier unbatched run recorded a real `MemoryError` in semantic MCP hashing: [retained output](./benchmarks/unbatched-validation.json). Semantic MCP passes in the isolated full-suite run; no fallback counts as semantic validation. TypeScript, the production frontend build, Python syntax and `pip check` pass. Eight focused candidate/sandbox tests passed in 6.53 seconds. Editor diagnostic tooling was unavailable, so no fresh editor-diagnostics result is claimed.

The production frontend browser suite passed **3/3 scenarios in 1.1 minutes**, including a rebuild/startup, accessibility states, trusted fixture execution and the existing authenticated project workflow. The harness compiles with its isolated API rewrite; it does not weaken origin checks. [Frontend evidence](./benchmarks/frontend-validation.json). The actual local-model/Docker browser scenario has not passed: [failed attempts](./benchmarks/runtime-browser-attempts.json).

Before the WSL outage, the three actual runtime integration tests passed in 167.41 seconds and the actual Redis test passed in 3.48 seconds. [Earlier runtime record](./benchmarks/runtime-before-outage.json). These earlier passes do not supersede the latest complete-suite failures.

## Dependency resolution

The exact Requests v2.32.3 archive (SHA-256 `ce709c9c71109afc6d0308b3975dab231c03fb414ac572bcbd55e40909f0a2b3`) now has **1,532 unresolved call sites**, down from 2,181, and **776 distinct graph edges**, up from 209. There are 667 functions, 36 files and 878 resolved calls out of 2,410. Call sites and graph edges are different quantities. [Every remaining call and its category](./benchmarks/requests-audit.json) is retained.

Remaining categories: 398 built-ins, 317 external dependencies, 251 unknown receivers, 202 parameter receivers, 165 parameter callables, 64 dynamic callables, 62 constructors without a local initializer, 24 constructed-receiver uncertainties, 18 ambiguous/cyclic aliases, 14 dynamic bindings, 8 unresolved super methods, 7 local-import/object-attribute calls and 2 ambiguous imports. Unknown types are not guessed. Built-ins and external libraries do not imply missing local edges.

## Genuine semantic retrieval

CodeBERT revision `3b0952feddeffad0063f274080e3c23d75e7eb39` (~499 MB weights) performs actual CPU encoding, attention-mask mean pooling, normalization and FAISS inner-product retrieval, persisted in content/model-addressed SQLite storage. Remote model code and automatic request-time downloads are disabled. Real HTTP and official MCP-client retrieval passed. Windows FAISS initialization was moved before the protocol loop after reproducing a native initialization stall.

Eight disclosed manual Requests probes measured keyword and hybrid recall@5 **0.625**, MRR@5 **0.5417**. There is **no measured semantic quality gain** on that small diagnostic. [Raw semantic measurements](./benchmarks/semantic-runtime.json), [fresh HTTP validation](./benchmarks/semantic-http.json).

## Actual real-world regression training

Pinned BugsInPy metadata revision `11c5f1eea954a42132cfd06bf257766a7963e0fd`, bugs 1–3 for PySnooper, tqdm and Cookiecutter: nine attempted pairs, **4,792,569 bytes** of source archives. Actual isolated fixed-to-buggy replay produced **eight usable graphs, 191 function observations and 45 positives**. PySnooper bug 3 was excluded for collection/infrastructure failure. Baseline failures/skips, changed tests, mismatched inventories and unmapped cases are excluded, never relabeled as passing. Parametrized cases aggregate into function labels. Some published triggers did not reproduce and remain zero-positive observations. This is reverse fix replay, not a claim to reproduce original forward bug introduction.

Repository split, seed 42: train tqdm 116 observations/41 positives; validation PySnooper 60/3; held-out Cookiecutter **15/1**. Actual CPU GraphSAGE, GAT and GCN training ran for 80 epochs with validation-only checkpoint selection. Conventional models and GNNs use identical held-out identities, labels and partitions; hashes, predictions, runtimes and classification/ranking metrics are recorded. No model was promoted into production.

| Model | Held-out average precision |
| --- | ---: |
| static_distance | 0.0909 |
| logistic | 0.1667 |
| gradient_boosting | 0.0909 |
| xgboost | 0.1667 |
| sage | 0.2500 |
| gat | 0.1000 |
| gcn | 0.2500 |

All model families recovered the single held-out failure at the half-test budget. The sample is far too small for superiority, calibration or generalization claims. Duration savings are estimates from selected observed per-test durations, **not measured full-suite speedup**. [Paired execution evidence](./benchmarks/bugsinpy-executions.json), [input provenance](./benchmarks/bugsinpy-inputs.json), [all model results](./benchmarks/realworld-model-comparison.json).

## Why the previous ML AP was lower

The original controlled fixture remains learned pooled AP **0.5222** versus static **0.6063**; within failing held-out changes mean AP is 1.0 for both. Three features were constant; three identical feature-vector groups had opposite labels. Information loss and cross-change score inversions explain that fixture's deficit. [Reproducible diagnosis](./benchmarks/ranker-diagnosis.json).

The preparation pipeline now counts added/deleted lines for churn, preserves dependent counts, rejects fractional labels and negative/nonfinite features/durations, excludes edited/added/deleted tests, rejects duplicate change identities and uses conservative before/after edge unions. Fresh real observations exercise those corrections. The original CSV was not silently relabeled. The pilot results do not establish a universal fix for ML underperformance.

## Actual local model and agent

Ollama **0.40.19**, CPU-only, loopback-only, cloud disabled, one loaded model/parallel request and 4,096-token context. Selected model `qwen2.5-coder:1.5b-instruct-q4_K_M`, **986,062,089 bytes**, digest `d7372fd828518a4d38b1eb196c673c31a85f2ed302b3d1e406c4c2d1b64a0668`. The 398 MB 0.5B model was also measured and had inadequate repair/reasoning quality. The machine has Ryzen 5 5500U, ~5.85 GiB physical RAM and integrated AMD graphics; CPU inference is slow and memory pressure can stall WSL. Do not run simultaneous large model workloads.

Plans are structured and restricted to read-only source/dependency/test actions. Actual selected observations feed the final model answer. Citations are checked against supplied locations; prose remains an unverified hypothesis. Model output cannot choose shell commands or modify originals. Candidate edits are exact unique AST-statement spans, scope checked and syntax validated. Timeouts, bounded prompts, completion provenance and token counts are recorded. [Actual agent evidence](./benchmarks/llm-investigation.json).

## Docker execution and patch verification

Docker Engine **29.1.3** and Redis **7.0.15** run inside existing WSL2 Ubuntu 24.04. Docker uses user namespace remapping, seccomp and cgroup v2. Two immutable runner image IDs were built: Python 3.8 historical-dependency image and modern Python image. Both passed actual filesystem/network/privilege/resource/time/output/cleanup checks, including an OOM-killed 512 MB allocation under a 256 MB cap. [Historical image probes](./benchmarks/sandbox-runtime.json), [modern image probes](./benchmarks/sandbox-modern-runtime.json).

Execution requires a fresh attestation bound to policy hash, daemon ID and image ID, plus explicit operator enablement. Containers run UID 65532, no network, read-only source/root, dropped capabilities, no-new-privileges, bounded tmpfs/processes/CPU/RAM/output/time and no Docker socket. The trusted runner copies sources into bounded private scratch for writable fixtures; no writable host output mount exists. Bounded encoded JUnit transfers through attached output and is parsed with defused XML. Setup/call/teardown phases merge without duplicating test identities. A flag alone cannot bypass validation.

The authenticated API requires candidate approval and a distinct baseline, then actually executes baseline, changed and corrected revisions against unchanged selected tests. Verification requires identical nonempty inventories, a passing baseline, a reproduced changed failure and fully passing corrected tests. Tests/conftest files cannot be patched. API/UI persist and display actual outcomes and generation provenance. Actual generated controlled-fixture patches passed two unchanged tests through this workflow: [API evidence](./benchmarks/application-ai-workflow.json). These fixture checks establish integration, not public-repository repair accuracy.

Public tqdm bug-1 repair: **Not repaired within the recorded attempt budget: the actual model produced invalid or failing candidates. They were rejected; no public-repository repair success is claimed.** [All recorded candidates and actual outcomes](./benchmarks/llm-patch-verification.json). The repair request supplies an argument-forwarding diagnostic hypothesis, so even a passing result would be guided repair, not autonomous root-cause accuracy.

## Remaining limitations

- Tiny real-world benchmark; one held-out failure; historical dependencies and non-reproducing triggers; no statistically supported superiority or calibrated production model.
- Small CPU model can hallucinate, propose invalid edits or fail tests. Citations do not establish truthful reasoning. Only selected unchanged tests establish patch verification scope.
- Imported Python execution requires a prebuilt trusted dependency image. Arbitrary dependency installation/network execution is unavailable. Container probes are not an exhaustive kernel-escape audit; dishonest repository tests can forge their own outcomes.
- WSL and embedding/inference processes compete on a 6 GB machine. A runtime restart/recovery may be required under memory pressure; production reliability is not certified.
- Durable multiworker jobs, hard parser cancellation, deployment-specific backup/restore, threat review and public-production operational acceptance remain outside verified local delivery. Nothing is published or deployed.
