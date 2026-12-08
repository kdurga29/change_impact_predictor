# CodePulse final backend audit

Date: 2026-12-06. **Verdict: locally functional experimental source-release candidate; not ready for public production deployment.** Nothing was published or deployed. Application code, frontend, tests, dependency declarations and deployment configuration were not changed by this audit. Temporary audit harnesses and isolated test databases were used; new evidence and this report are documentation outputs.

## Executive results

- **Complete configured Python suite: 117 passed, 0 failed, 0 errors, 0 skipped.** Every `tests/test_*.py` file ran in fresh sequential processes, including real PostgreSQL, Redis, Ollama, Docker, CodeBERT/FAISS and semantic MCP tests. [Aggregate and memory samples](benchmarks/backend-audit-suite.json), [execution log](benchmarks/backend-audit-suite.log).
- **Three additional controlled probes reproduced bugs despite the passing suite:** inconsistent unexpected-error responses, project deletion leaving an in-process investigation running, and analysis SSE missing its timeout terminal state. These probes deliberately inject/block operations in an isolated temporary database; they are not AI-quality tests. [Probe results and all 36 endpoint declarations](benchmarks/backend-audit-probes.json).
- Existing GraphSAGE, GAT and GCN checkpoints successfully performed real inference on a stored 161-node/202-edge graph, loaded with `weights_only=True`. No benchmark training or model promotion was repeated. The complete existing GNN tests do include their small two-epoch synthetic training contracts. [Checkpoint results](benchmarks/backend-audit-runtime.json).
- 120/120 existing loopback API health/readiness requests returned HTTP 200 at concurrency eight; **p95 2326.231 ms, maximum 2996.253 ms**. This is not import/inference/container throughput or sustained capacity evidence. [Load and runtime evidence](benchmarks/backend-audit-runtime.json).
- Production remains blocked by the Compose runtime credential configuration, unvalidated deployed isolation/durability, resource pressure, incomplete account operations and unproven general-purpose repair quality. The suite is not a security certification or proof of complete endpoint branch coverage.

## Status definitions

The classifications below apply to the precise capability in each row, not an implied enterprise-wide guarantee.

| Classification | Meaning |
| --- | --- |
| Fully implemented and validated | Implemented behavior exercised successfully within the explicitly stated local scope. |
| Implemented but unverified | Implementation exists, but the specified real operational scenario has not been validated in this audit. Historical evidence is identified separately. |
| Partially implemented | Useful implementation exists, but important requested behavior, reliability or release controls remain incomplete. |
| Not implemented | No application implementation for the named capability was found. An intentional exclusion is not necessarily a release requirement. |

## Final feature status table

| Feature / precise scope | Classification | Evidence and remaining boundary |
| --- | --- | --- |
| Account login, registration policy, opaque sessions, logout and secure production cookies | Fully implemented and validated | Scrypt, hashed 24-hour session tokens, invalid-login behavior, origin checks and cookie/configuration contracts pass. Production registration defaults off. |
| Project/snapshot/job/patch ownership authorization | Fully implemented and validated | Cross-user/cross-project denial and deletion contracts pass. Application-level ownership, not PostgreSQL row-level security. |
| Account recovery, password change/reset, email verification, MFA, all-session revocation and account deletion | Not implemented | No corresponding API flows found. Privileged account-management tools were not added or run. |
| Project CRUD, source snapshots, preferences and history | Fully implemented and validated | Existing API workflows pass on SQLite; dedicated PostgreSQL workflow passes. In-process task deletion defect and response-size/retention limits are listed separately. |
| API error handling and streaming lifecycle, as a whole | Partially implemented | Expected validation/auth/storage failures are handled; three newly reproduced defects remain. |
| PostgreSQL schema and application persistence | Fully implemented and validated | Two real PostgreSQL tests pass in an isolated temporary cluster. Existing restricted persistent cluster remains readable with 13 snapshots and durability settings on. This does not prove crash/power-loss recovery. |
| Versioned schema upgrades and rollback migration framework | Not implemented | Initial `create_all()` plus schema-version row only; no ordered upgrade/rollback migrations. Initial schema is implemented. |
| Redis shared rate limiting, TTL and fail-closed behavior | Fully implemented and validated | Real Redis runtime contract passes; production requires shared Redis. Proxy peer identity remains a deployment concern. |
| Redis-dispatched SQL jobs, lost-dispatch recovery, expired leases, cancellation and stale-result fencing | Fully implemented and validated | Fresh durable-worker/SQL/process contracts pass using real Redis and isolated SQLite. Durable payload/results live in SQL, not Redis. |
| PostgreSQL-backed multi-worker contention, supervisor failover and real Redis-daemon/volume restart | Implemented but unverified | SQL outbox/leases/reconcile exist; no current combined fault/concurrency acceptance. Local Redis has AOF disabled and no configured memory ceiling. |
| Actual local Ollama inference | Fully implemented and validated | Configured 1.5B model produced real tokens in patch and agent tests. Fixed loopback transport, bounded output/deadlines and cancellation controls exist. |
| Bounded read-only agent tool selection and source citations | Fully implemented and validated | Real model selected an allowlisted source/dependency/test action and returned exact snapshot citations. No shell, arbitrary tool selection or original-source writes. |
| General autonomous investigation / root-cause diagnosis | Partially implemented | One bounded model-selected step and extractive observations, not an autonomous repair/debug loop or established root-cause accuracy. |
| Hybrid RAG, CodeBERT encoding and FAISS search | Fully implemented and validated | Real local CodeBERT/FAISS retrieval passes. Semantic reranking is limited to at most 12 lexical candidates and 1000-character windows, not whole-repository semantic recall. |
| Persistent numerical embedding/query cache | Fully implemented and validated | Real retrieval/cache and vector-store contracts pass. Vectors are persisted in SQLite; FAISS indexes are rebuilt in memory. Cache is content/model-addressed, not tenant-keyed. |
| Existing experimental GNN checkpoint inference | Fully implemented and validated | All three saved architecture checkpoints produce finite outputs; GNN tests pass. No new accuracy estimate or promotion implied. |
| Production imported-repository GNN ranking | Not implemented | Application intentionally uses static call distance. Experimental checkpoints are not wired/promoted into imported-repository ranking. |
| Read-only stdio MCP tools | Fully implemented and validated | Real MCP client invokes all eight tools, including semantic retrieval, invalid paths/types, errors and recovery. Remote multi-user MCP hosting/auth is not implemented or certified. |
| Bounded ZIP/source import and Python dependency/change analysis | Fully implemented and validated | Archive/path/size/duplicate/symlink checks, static resolution, cycles, snapshot comparisons and tests pass. No imported source runs on host. Static uncertainty is retained. |
| Public GitHub download/ref listing | Implemented but unverified | URL/host/ref restrictions are tested and prior public-repository evidence exists; this audit does not recertify live upstream GitHub downloading, rate limits or availability. No private-repository credential integration found. |
| JS/TS dependency analysis | Partially implemented | Explicit functions and relative ES imports have passing tests. CommonJS, re-exports, package aliases, callbacks/dynamic dispatch and detailed JS unresolved-call evidence remain incomplete. |
| Approved isolated Python Docker regression execution | Fully implemented and validated | Fresh real baseline/changed/corrected container test passes with current pinned-image attestation. Approval, bounded staging and unchanged test inventory are enforced. |
| Arbitrary repository/environment regression support | Partially implemented | Python selected tests and preprovisioned dependencies only; no request-triggered dependency installation, general JS test runner or arbitrary build commands. Modern minimal runner is not every repository's environment. |
| Candidate proposal, approval and persisted differential verification | Fully implemented and validated | Fresh authenticated actual-model fixture passes approval-before-execution and real Docker verification. Verified means selected unchanged tests only, not universal correctness or honest hostile tests. |
| Reliable general-purpose AI patch generation | Partially implemented | Controlled 1.5B repair passes. Historical public tqdm model repairs and 0.5B no-op suggestion failures remain valid negative evidence; source guards do not prove semantics. |
| Bounded iterative feedback-based repair through durable worker | Implemented but unverified | Endpoint/worker/at-most-two-attempt implementation and stubbed retry contracts exist; no current real-model end-to-end iterative worker repair acceptance. It returns a work-item report, not automatic repository changes. |
| Multi-tenant execution isolation / deployed security | Partially implemented | Ownership, constrained model actions and hardened local Docker gates exist. No hostile-tenant/kernel-escape certification, deployed TLS/proxy/OS review or production sandbox execution architecture acceptance. |
| Backup/restore and operational retention | Partially implemented | Existing local DPAPI dump/restore tooling and historical matching-table evidence; no fresh restore in this audit, external encrypted retention, separate-host/key recovery or scheduled disaster recovery certification. |
| Performance and scalability | Partially implemented | Bounded queues/processes/caches and a small health-load measurement exist. Memory/latency pressure, process-local limits, unpaginated large results and untested sustained multi-worker load remain. |
| CI / reproducible release packaging | Partially implemented | Workflow exists but does not enable integration/semantic/Redis/PostgreSQL fixture flags or optional ML/model provisioning. Floating images and broad backend dependency ranges are not immutable release artifacts. |
| Legacy analyzer modules | Partially implemented | Working static prototypes remain, but unbounded scanning, simplistic resolution, hardcoded unrelated paths, a broken package import and lack of dedicated current tests remain. They are not the authenticated application's analysis engine. |
| Public production deployment readiness | Partially implemented | Local tests pass; concrete configuration, security, operations and capacity gates below remain open. No deployment was attempted. |

## Tests, resource management and evidentiary limits

The audit explicitly enabled `CODEPULSE_VALIDATE_RUNTIME=1`, `CODEPULSE_VALIDATE_SEMANTIC=1` and a real test Redis URL. CodeBERT/MCP ran in their own processes with provisioned offline weights. Real Ollama/Docker tests ran separately with embedding loading disabled. BLAS/OpenMP concurrency was limited to one; Docker runs were sequential. Existing unrelated workloads and existing application servers were not terminated. No dependencies were installed and no WSL distribution, disk, swap configuration or data was reset.

| Fresh validation | Actual result |
| --- | --- |
| Complete Python suite | **117 passed; 0 failures/errors/skips**, 23 test files, about 691 seconds including process/startup overhead |
| Actual PostgreSQL workflow/migration contracts | 2 passed, temporary loopback cluster; existing database not rewritten |
| GNN test file | 5 passed; tiny synthetic contract training only |
| Actual CodeBERT/FAISS retrieval | 1 passed, 38.095-second process batch |
| Actual semantic stdio MCP | 1 passed, 46.176-second process batch |
| Actual Docker differential verification | 1 passed, 25.097-second process batch |
| Actual authenticated model-generated patch, approval and verification | 1 passed; pytest 108.14 seconds, process batch 117.955 seconds |
| Actual bounded agentic inference | 1 passed; 34.147-second process batch |
| Additional bug probes | 3 behaviors reproduced; not counted as passing suite tests |
| Existing saved GNN checkpoints | SAGE/GAT/GCN inference passed, no checkpoint writes/training |
| API health/readiness load | 120/120 HTTP 200, concurrency 8, p95 2326.231 ms |
| Installed dependency compatibility | `pip check`: no broken requirements found |

Per-batch JUnit files are named `benchmarks/backend-audit-<label>.xml`. PostgreSQL's wrapper embeds its actual JUnit counts/stdout in [its report](benchmarks/backend-audit-postgres.json); it cleans up its temporary cluster. [Full suite JSON](benchmarks/backend-audit-suite.json) lists every command, return code, count and elapsed time. A wrapper's successful launch alone was not treated as test success.

The host has approximately **5989 MiB physical RAM**. Across **666 samples**, free physical RAM fell to **2 MiB** and free commit headroom to **276 MiB**. No audit child hit the 200 MiB sustained-headroom stop condition; all suite batches completed. This is severe paging/headroom pressure, not evidence that OOM safety is solved. No simultaneous frontend build, inference/semantic loading or benchmark training was launched. After inference, the audit's 1.5B model was unloaded before saved-checkpoint probing. A resource-efficient reproduction uses the same staged process-per-file approach; do not run one monolithic optional-ML process or multiple heavy workloads on this machine.

An initial 20-second WSL status probe timed out after the suite released its guest keeper. That failure is retained in [runtime evidence](benchmarks/backend-audit-runtime.json); Redis/Ollama/API/PG probes still succeeded. Later bounded WSL memory/service results are retained separately in [final checks](benchmarks/backend-audit-final-checks.json), rather than overwriting the timeout. A PyTorch deprecation warning was rendered by PowerShell as `NativeCommandError` in the runtime log; consult the per-check JSON, not that shell's exit status, for actual outcomes.

The follow-up guest-ready check took 18.083 seconds. Docker, Redis and `codepulse-ollama` then all reported active; Redis/Ollama listened on loopback, Docker reported user namespaces/seccomp, and the guest had 2830 MiB RAM with 2241 MiB available and 1024 MiB unused swap. Existing PostgreSQL reported no superuser/CREATEDB/CREATEROLE/public-schema-CREATE privileges and retained all 13 snapshots. No service reconfiguration was performed.

**The already-running API is not the tested full-integration profile:** its actual health response reports execution disabled, semantic model unavailable and local model unavailable, despite readiness HTTP 200. The live integration tests explicitly configured their own isolated processes. Do not treat the open website's readiness as proof that its AI/worker/sandbox settings are enabled. See the existing [opt-in startup documentation](verification.md) before a future full-stack acceptance run; this audit did not restart/reconfigure the user's servers.

An additional offline import/analysis probe of the existing Requests workspace-export archive passed: **37 source files, 691 functions, 808 resolved edges and 1591 unresolved calls**, measured static analysis 8.247 seconds. The archive hash differs from the original upstream Requests benchmark archive, so its upstream revision is not independently recertified and no before/after benchmark comparison is claimed. [Exact archive hash, resolution details and limits](benchmarks/backend-audit-repository.json).

Final SHA-256 comparison of **163 fingerprinted application/frontend/test/script/configuration files found zero changed or missing files**. All 55 backend module records remain represented in the source inventory. [Final integrity and resource summary](benchmarks/backend-audit-final-checks.json).

No TypeScript/build/Playwright/frontend screenshot work was repeated: the current instruction is backend-only audit and no frontend modification. Earlier browser/security/dependency scans are historical, not newly counted here. No fresh advisory-network scan or external penetration test was performed. Previous auditable Python/npm findings were zero after the filelock update, but the installed custom torch CPU wheel could not be audited through PyPI tooling; OS/native/container/kernel contents remain outside that claim. [Historical security scope](production-readiness.md).

## Confirmed defects and remaining engineering work

### Remediation follow-up — 2026-12-06

The findings and probes below describe the read-only audit before this follow-up. Subsequent source inspection and focused tests establish these current statuses:

| Finding | Current status and evidence |
| --- | --- |
| Unexpected route/middleware/database errors | The current API boundary returns sanitized JSON and adds request/security headers; database exception details are not returned or logged. Route, middleware and SQLAlchemy exception tests pass. This does not certify every possible failure after an HTTP streaming response has already started. |
| Project deletion versus local investigation | Fixed by holding a shared local registry fence across database commit and task cancellation/removal; admission takes the same fence after the owner lock. Completion/error handlers preserve terminal state. Tests cover concurrent admission/deletion and a publisher racing deletion. |
| Analysis SSE `timed_out` | Already treated as terminal in the checked-out route. Parameterized tests prove immediate closure for all terminal states, including `timed_out`; read failures emit a sanitized retryable error event. |
| Project and patch quota races | Owner-row locking plus SQLite `BEGIN IMMEDIATE` were already present. Concurrent SQLite requests pass. Equivalent PostgreSQL contention tests are present but skipped because `CODEPULSE_TEST_DATABASE_URL` was not configured. |
| Source excerpts in progress logs | The logger records task ID and progress percentage, not caller-provided stage/message. A unique source marker test confirms it is absent from logs. Authorized task views retain bounded progress events; this is intentionally distinct from operator logging. |
| Runtime/migration DB credentials | The current Compose template assigns `codepulse_migrate` to the migration service and `codepulse_app` to API/worker; the bootstrap identity is separate. YAML and those assignments were parsed/checked. Docker is unavailable, so Compose's own renderer and service startup were not tested. |

Focused validation on this Windows workspace: **20 passed, 4 skipped, 0 failed** across audit regressions, quota/retention/migration, investigation lifecycle and PostgreSQL tests. The four skips are PostgreSQL integration/quota tests requiring an unset test URL. Pylance reported no syntax errors in modified Python files. No services were started, and no deployment, publication, training or dependency installation occurred. See the [delivery report follow-up](implementation-report.md#backend-audit-remediation--2026-12-06).

The workspace has no Git metadata; current files were inspected, but a baseline diff and exhaustive classification of pre-existing uncommitted changes are unavailable.

| Priority | Finding | Evidence / impact / release action |
| --- | --- | --- |
| Resolved in template; runtime unverified | Compose API/worker database identity | The historical probe/report described privileged credentials. Current [Compose](../compose.yaml) separates bootstrap, migration and runtime identities. Docker config/startup validation remains outstanding; do not treat source inspection as deployment acceptance. |
| Resolved; focused local tests pass | Unexpected endpoint exceptions | [Middleware](../codepulse/api.py) handles generic and SQLAlchemy failures with sanitized JSON and headers. Route, middleware and SQLAlchemy injection tests pass; post-start streaming failures are not universally converted to JSON. |
| Resolved; focused race tests pass | Project deletion versus local investigations | [Deletion](../codepulse/routes.py) serializes registry admission/completion with project deletion, cancels and removes local tasks, clears source-bearing result/events, and preserves terminal state. Durable PostgreSQL multi-worker race acceptance remains separate. |
| Resolved; focused tests pass | Analysis SSE `timed_out` terminal state | [Analysis events](../codepulse/routes.py) include `timed_out`; terminal-state parameterized tests verify no post-terminal sleep. |
| Resolved locally; PostgreSQL contention unverified | Project and patch quota admission | The [project/patch routes](../codepulse/routes.py) lock the owner row before quota counts; SQLite concurrent tests pass. PostgreSQL-specific quota tests are skipped until a test URL is configured. |
| Resolved for operator logs; API progress remains source-bearing | Investigation progress logging | [Task update logging](../codepulse/investigations.py) records only task ID and progress percentage. A unique source marker test passes; authorized progress views continue to carry bounded excerpts for existing UI functionality. |
| Medium operations | Current Redis persistence/memory configuration differs from Compose | Fresh service reports AOF disabled and `maxmemory=0`. SQL-authoritative recovery passes, but rate buckets/wake-ups and resource behavior across daemon/host failure are not certified. Validate actual deployed AOF/volume/memory configuration and restart recovery. |
| Medium performance | Expensive work is not globally admission-controlled | Candidate generation is synchronous; verification/parser gates and fallback pools are per-process. Multi-API processes can multiply them. HTTP bodies are buffered up to 24 MiB; no application upload read deadline/global byte budget. Scrypt, native parsing and model calls require deployment-level concurrency/timeout controls. Peer rate limiting exists, but does not establish bounded concurrent memory. |
| Medium performance | Large project responses and retained SQL history can grow | Project detail returns full candidate originals/corrections/diffs and up to 100 complete job views without payload pagination. Terminal WorkItems expire after seven days, but Job rows, sessions and candidate retention lack general age-based cleanup. Candidate/source quotas are distinct; patch bodies do not count toward snapshot source quota. |
| Medium correctness / scope | Static call resolution is deliberately incomplete | Python dynamic bindings/unknown receivers, module-level behavior, fixtures and JS dynamic imports can be missed. Validated static reachability is not regression truth. Preserve warnings and do not advertise scores as failure probabilities or a complete dependency graph. |
| Medium reliability | Iterative AI repair and real-repository repair quality remain unproven | Current fixture tests do not execute the entire durable repair route with real feedback and model retries. Historical public-repository failures are retained. Validate real unchanged-test repairs independently before stronger claims. |
| Low legacy defect | Legacy resolver utility fails normal package import | [Legacy test resolver](../analyzer/analysis/test_resolver.py) imports bare `import_resolver`, includes an unrelated hardcoded Windows path and runs scanning/printing at module scope. The app does not import it and pytest's configured test root excludes it. |
| Low documentation drift | Older reports contain obsolete operational statements | Historical sections still describe workers as in-process/unverified, lack of quotas, or the old failed suite. Their dates matter; use this audit's scoped table and fresh evidence rather than combining incompatible historical totals. |

### Other release/deployment limitations

1. **No deployed security boundary certification.** Existing local Docker restrictions include UID 65532, read-only source/root, no network, cap-drop, no-new-privileges, seccomp/user namespaces, 256 MiB memory, CPU/PID/file/time/output limits and current policy/daemon/image attestation. Fresh integration exercises execution, not a repeated full escape/OOM containment campaign. Prior containment evidence is [separate](benchmarks/final-runtime-sandbox.json). Repository tests can forge outcomes; verification is not proof against malicious authors.
2. **No validated production sandbox/model architecture in Compose.** Base API/worker images do not provision optional ML weights/Ollama, runner images or a safe production Docker execution control plane. Loopback Ollama inside an API container does not automatically reach a host daemon. Do not solve this by exposing an unauthenticated service or handing public workers unrestricted Docker control. The local opt-in profile is explicitly development-only.
3. **No deployed TLS/reverse proxy/forwarded-peer policy acceptance.** Secure-cookie/origin contracts pass locally. Peer-wide API rate limits can aggregate all users behind the frontend proxy; arbitrary forwarded headers must not be trusted. TLS, secrets, worker separation, certificates and deployed CSP require target-specific validation.
4. **Durability acceptance remains incomplete.** PostgreSQL-backed concurrent workers, actual Redis restart/volume loss, DB network interruption, full-host restart, encrypted external backups and separate-host/key recovery have not been certified here. Historical local DPAPI restore is user/key-bound and is not portable disaster recovery.
5. **Scaling limits are real.** Small global/per-owner queues, default SQLAlchemy pools, SQLite vector cache locking and process-local semaphores are useful local controls, not horizontal-scale design validation. Native Windows child memory is capped, but equivalent Linux application-worker/parser limits depend on deployment containment. Sustainable capacity/latency and combined semantic+LLM full-stack memory are unverified.
6. **Account and data lifecycle gaps.** No recovery/verification/password-management flows or comprehensive session/source retention automation. Logical project deletion does not purge already-produced process caches, numerical vector cache or operator backups. Operator policy and explicit deletion/retention semantics are required.
7. **Source-release hygiene still needs a maintainer decision.** An MIT application license exists, but no canonical Git metadata/remote or exact tracked release-tree review was available. Do not publish ignored profiles, source databases, downloaded model weights/datasets or the whole working folder. Verify third-party redistribution scope and configure a real private vulnerability-reporting destination. Existing source patterns/dependency scans do not replace that review.
8. **Reproducibility gaps.** CI's default pytest run skips optional live tests; PostgreSQL fixture URL and Redis test URL are not set there. A later migration/readiness step is not the integration suite. Optional model provisioning and pinned release image/OS dependency audits remain separate work. The old Python 3.8 benchmark runner is end-of-life reproducibility infrastructure, not an approved public production worker.

## Complete backend module review inventory

All **55 Python modules** under the runtime/core/legacy analyzer trees were source-reviewed. AST import/definition/line inventory and initial source hashes are in [inventory](benchmarks/backend-audit-inventory.json). This is source-review coverage, not a claim of 100% statement/branch/security coverage. CLI/operator scripts and deployment files were reviewed where they establish startup, credentials, test selection, containment, data acquisition and backup boundaries; privileged provisioning scripts were not executed.

| Module(s) | Review result and validation boundary |
| --- | --- |
| [api](../codepulse/api.py) | 9 declared API routes, lifespan guards, request budget, public fixture, legacy guards and middleware reviewed; unexpected-error defect. |
| [routes](../codepulse/routes.py) | 27 authenticated/auth endpoint declarations, ownership, quotas, sources, jobs, SSE, assistant, patches and repair reviewed; deletion/SSE/quota findings. |
| [security](../codepulse/security.py) | Hashes, sessions, origin validation, Redis/dev rate limiter; current contracts pass, lifecycle gaps remain. |
| [storage](../codepulse/storage.py) | All eight tables, foreign keys, sessions, SQLite WAL, PG engine and initial migration; real PG tests pass, no versioned upgrades. |
| [validation](../codepulse/validation.py) | Source/ZIP/path restrictions reviewed and tested; bounded no-extraction import. |
| [parsing](../codepulse/parsing.py) | Production/durable subprocess boundary, timeout, output validation and per-process gate reviewed; platform resource caveats. |
| [process_limits](../codepulse/process_limits.py) | Windows job containment and 1536 MiB job memory cap; actual process tests pass, not a Linux limit implementation. |
| [jobs](../codepulse/jobs.py) | Development analysis pool/semaphore and SQL result/cancellation guards; tests pass, restart marks work failed rather than durable fallback recovery. |
| [worker](../codepulse/worker.py) | SQL outbox, Redis admission/wake-up, fenced leases/reconcile, spawned child supervisor, deadlines, heartbeat and cleanup; fresh local runtime contracts pass. |
| [investigations](../codepulse/investigations.py) | Bounded local task registry and durable adapter; cancellation tests pass, deletion/logging defects remain. |
| [investigation_control](../codepulse/investigation_control.py) | Cooperative cancellation and deadline propagation tested; native operations still need hard parent boundaries. |
| [workflow](../codepulse/workflow.py) | Static observations, retrieval, allowlisted plan, bounded trace and extractive answer; real agent fixture passes. |
| [inference](../codepulse/inference.py) | Fixed loopback streaming Ollama, output/token/time limits and socket shutdown; real generation passes. |
| [integrations](../codepulse/integrations.py) | Public GitHub allowlist/bounded fetch; exact citation validation and extractive assistant reviewed; source tests pass, live GitHub not recertified. |
| [retrieval](../codepulse/retrieval.py) | Syntax chunks, lexical shortlist, CodeBERT reranking, graph boost, fallback and caches; real semantic test passes. |
| [embeddings](../codepulse/embeddings.py) | Local provisioned model fingerprinting, safe loading and CPU encoding; actual CodeBERT exercised. |
| [vector_store](../codepulse/vector_store.py) | Finite numerical storage, dimensions, WAL, bounded LRU and model deletion; tests and actual persistence pass. |
| [mcp_server](../codepulse/mcp_server.py) | Eight read-only stdio tools, no filesystem/shell execution; actual semantic MCP client passes. |
| [local_model](../codepulse/local_model.py) | Exact unique source-span edits, schema, Python syntax/signature/wrapper guards and provenance; actual fixture passes, general quality incomplete. |
| [repair](../codepulse/repair.py) | Bounded feedback/unchanged-test loop; mocked contract coverage, no current live iterative acceptance. |
| [verification](../codepulse/verification.py) | Approval, source/test protections, identical inventories and differential pass/fail comparison; real Docker fixture passes. |
| [sandbox](../codepulse/sandbox.py) | Immutable image/attestation, bounded Docker staging, runtime limits, report parsing and cleanup; current unit/integration tests pass. |
| [local_runtime](../codepulse/local_runtime.py) | Development-only opt-in profile, WSL keeper, offline provisioned services and attestation; current audit used equivalent keeper without rewriting profile. |
| [graph_model](../codepulse/graph_model.py) | Additional experimental message-passing prototype; no application callers or dedicated current acceptance found. Not the validated saved-checkpoint architecture. |
| [package initializer](../codepulse/__init__.py) | Empty runtime package marker; no independent behavior. |
| [engine](../codepulse_core/engine.py) | Static index/cache, before/after union, BFS paths, ranking, cycles and trusted CLI Git access; current engine/resolution tests pass. |
| [python_resolution](../codepulse_core/python_resolution.py) | AST collectors, lexical binding/aliases, inferred receivers/MRO and explicit unresolved evidence; tests pass within conservative scope. |
| [javascript](../codepulse_core/javascript.py) | JS/TS explicit functions/relative ES modules and count-only unresolved calls; partial language support. |
| [model](../codepulse_core/model.py) | In-memory conventional ranker and grouped metrics; fixture/evaluation tests pass; not imported-repository GNN ranking. |
| [gnn](../codepulse_core/gnn.py) | SAGE/GAT/GCN, validated numerical graph loader, split-aware experiments and safe checkpoints; tests and existing checkpoint inference pass. |
| [evaluation](../codepulse_core/evaluation.py) | Observed-label validation, repository/time splits and threshold/metrics; tests pass, no accuracy rerun claimed. |
| [prepare_dataset](../codepulse_core/prepare_dataset.py) | Supplied observed outcomes to numeric graphs/rows, unchanged-test filters and provenance; tests pass, inputs are not independently certified by conversion. |
| [compare_models](../codepulse_core/compare_models.py) | Shared partition/test identity checks for architectures; small synthetic comparison test only, benchmark not repeated. |
| [diagnose_ranker](../codepulse_core/diagnose_ranker.py) | Post-hoc controlled-fixture diagnostics; source-reviewed, not newly executed as a general accuracy experiment. |
| [repository_benchmark](../codepulse_core/repository_benchmark.py) | Static, no-execution public archive measurement; cached real Requests source probe reported separately, no network provenance recertification. |
| [demo](../codepulse_core/demo.py) | Host execution restricted to built-in arithmetic constants; current demo tests pass. Not an imported-source execution path. |
| [benchmark](../codepulse_core/benchmark.py) | Trusted fixture experiment CLI wrapper; not a trained production backend. No standalone benchmark repeated. |
| [core initializer](../codepulse_core/__init__.py) | Package documentation only. |
| [legacy analyze](../analyzer/analyze.py) | Function graph/risk wrapper; hardcoded standalone example path, superseded by current core. |
| [legacy function_analyzer](../analyzer/analysis/function_analyzer.py) | Regex import map and simple same-file/imported function resolution; catches/prints file failures, incomplete modern semantics. |
| [legacy function_impact](../analyzer/analysis/function_impact.py) | Reverse-graph BFS, set-order-dependent equal-path choice; source-reviewed, no dedicated suite coverage. |
| [legacy impact_analyzer](../analyzer/analysis/impact_analyzer.py) | Simple reverse reachability; source-reviewed, not active app engine. |
| [legacy import_resolver](../analyzer/analysis/import_resolver.py) | Unbounded path scan and basic import text resolution; not hardened public import boundary. |
| [legacy real_impact_test](../analyzer/analysis/real_impact_test.py) | File dependency/risk diagnostic example, not a real repository regression execution test; hardcoded paths and approximate counting. |
| [legacy repository_analyzer](../analyzer/analysis/repository_analyzer.py) | Simple file graph, printed skipped errors; not active API engine. |
| [legacy risk_scorer](../analyzer/analysis/risk_scorer.py) | Fixed heuristic levels, not learned/calibrated failure probabilities. |
| [legacy test_resolver](../analyzer/analysis/test_resolver.py) | Bare import/hardcoded module-scope demonstration; normal package import defect, not current pytest suite. |
| [legacy changed_functions](../analyzer/git/changed_functions.py) | Git diff/Tree-sitter function boundaries; no Git subprocess timeouts, simplistic nested/deleted function handling and hardcoded default. Current core uses different comparison logic. |
| [legacy git_changes](../analyzer/git/git_changes.py) | HEAD~1 file list, no timeout/initial-commit support; source-reviewed only. |
| [legacy dependency_graph](../analyzer/graph/dependency_graph.py) | Basic set-backed file graph helpers; no dedicated current acceptance. |
| [legacy function_graph](../analyzer/graph/function_graph.py) | Basic function graph/printing helpers; not current core graph implementation. |
| [legacy dependency_extractor](../analyzer/parser/dependency_extractor.py) | Simple JavaScript imports/functions/calls; superseded by current JS/TS indexer. |
| [legacy javascript_parser](../analyzer/parser/javascript_parser.py) | Tree-sitter parse/print demonstration; no application workflow. |
| [legacy python_dependency_extractor](../analyzer/parser/python_dependency_extractor.py) | Bare-name functions/calls, no qualified scopes/dynamic semantics; not current Python resolver. |
| [legacy repository_scanner](../analyzer/repository/repository_scanner.py) | Unbounded recursive source listing with no app import caps/exclusions; do not expose as an authenticated API replacement. |

## Endpoint and authorization coverage

The [endpoint catalogue](benchmarks/backend-audit-probes.json) records method, exact path, defining module/line and explicit `Depends(current_user)` for all **36** declarations. Nine application routes are health/readiness/demo/legacy endpoints; the router has 27 declarations, of which 25 explicitly require the current user and two are login/register.

- Health/readiness and the built-in demo are public. The demo executes only built-in trusted fixture source; it is not a fake imported-repository result. Demo computation is still subject to the peer-wide rate limit, not authenticated per-account admission.
- In production, middleware authenticates legacy import/GitHub/refs/analyze/explain routes. Legacy synchronous analysis/explanation then return 409 directing users to project jobs. Development intentionally exposes legacy conveniences and is not a public deployment profile.
- Project endpoints resolve ownership before returning stored records; snapshot/job/patch references are scoped to the project. Invalid source validation and some parsing happen before snapshot storage's project-ownership check, so an authenticated request to a nonexistent/foreign project can still consume parser work without disclosing the project.
- Both SSE routes recheck project/job ownership, but use the already authenticated user object. Long-lived stream session-revocation behavior and arbitrary mid-stream errors are not comprehensively tested.
- Expected 400/401/403/404/409/413/422/429/503 contracts exist. Broad 400/503 handlers sometimes collapse invalid input and infrastructure failures. An uncaught exception remains the reproduced plain-text 500 boundary above.
- MCP is a separate local stdio data tool surface, not these HTTP sessions. It does not read arbitrary repository paths or execute model-selected shell commands.

## Release decision

The passing suite supports **disclosed experimental source release**, subject to maintainer review of actual release files, license/redistribution scope and vulnerability-reporting contact. It does **not** support advertising a production-ready multi-tenant service, complete dependency resolution, production GNN ranking, reliable general AI repair, certified disaster recovery or scalable performance.

Before public service release: validate the separated runtime credentials against the deployed service architecture; validate PostgreSQL multi-worker and real Redis restart recovery; establish deployment TLS/proxy/isolation/backups/account operations; and measure sustained resource-limited real-repository workflows on appropriate hardware. The audit was read-only; this follow-up applies and verifies the code-level fixes above.
