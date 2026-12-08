# Production-readiness review

## Current review — 2026-12-06

**Focused local runtime acceptance passes. Public deployment remains unapproved; nothing was published or deployed.** Earlier reviews below are historical. [Current report](implementation-report.md), [six live tests](benchmarks/final-runtime-six-tests.json), [fresh service/role checks](benchmarks/final-runtime-services.json).

- Six formerly skipped Redis/Ollama/Docker tests passed sequentially with the configured 1.5B model and real pinned execution. This is not a new complete-suite run or an accuracy benchmark.
- An additional real Redis/isolated SQLite probe passed supervisor interruption/restart, stale-result fencing, active cancellation and subsequent work. PostgreSQL multi-worker and real Redis-daemon restart behavior remain unverified.
- Fresh modern-runner containment passes UID/user-namespace/seccomp, no-network/read-only/capability and resource restrictions, timeout, bounded cgroup OOM and cleanup. It is not an exhaustive escape/hostile-tenant audit.
- Fifty-eight security/configuration contracts pass. Actual PostgreSQL superuser/database-create/role-create/public-schema-CREATE privileges are false. Fsync/synchronous commit/full-page writes are on; 13 snapshots remain preserved.
- Auditing found 30 advisories in existing filelock 4.2.4. It was updated to 4.3.0 and constrained in optional/tested requirements. Cross-process locking, pip compatibility and actual CodeBERT/FAISS retrieval pass afterward. Fresh auditable Python and npm-production findings are zero. The custom torch CPU wheel remains unaudited; native libraries, host/container OS and kernels are outside these scans.
- Secret-pattern scan: 345 candidate source/configuration/documentation files, no recorded matches. This is not exhaustive detection. Private source, profiles, databases, weights and caches remain ignored. Frontend hashes are unchanged. There is no Git metadata/canonical remote, so the eventual tracked release tree and private vulnerability-reporting destination still need maintainer review.

### Deployment limitations

1. **Compose credentials are separated in the current template, but runtime acceptance is outstanding.** YAML inspection confirms `codepulse_migrate` is used by the migration service and `codepulse_app` by API/worker, with the bootstrap identity confined to database initialization. The Compose CLI is unavailable in this environment, so configuration rendering and service startup were not tested. Do not treat source inspection as deployment approval.
2. Local Redis reports `appendonly=no`. Job payloads/results are authoritative in SQL and lost-dispatch/lease recovery passes, but a real Redis-daemon restart and volume recovery were not tested. Compose AOF settings are configuration, not evidence of this service's durability.
3. This 5989 MiB host required staged CLI checks without concurrent UI/CodeBERT/inference workloads. The 60-second cold model smoke timed out; the successful patch scenario took 88.31 seconds. Sustained/concurrent load, memory stress and general latency remain open. Keep the startup memory guards; an unrelated CPU training process was observed and not changed.
4. No deployed TLS/reverse proxy/certificate, forwarded-peer policy, immutable-image/OS audit, hostile-tenant review, or external encrypted backup/key-recovery destination was certified. Historical local encrypted restore is not external disaster recovery evidence.
5. Repairs remain experimental. The 0.5B model investigated source but produced a rejected no-op repair with an unsupported explanation. Configured 1.5B fixture success does not establish reliable public-repository repair. GNN benchmark/model-promotion limits remain.
6. This supports an **experimental source-release candidate**, with disclosures. Publication is not authorized here. Review the exact release files, third-party model/data redistribution scope and private reporting channel before publishing; never publish the whole working directory with ignored private data.

Evidence: [security](benchmarks/final-runtime-security.xml), [containment](benchmarks/final-runtime-sandbox.json), [worker faults](benchmarks/final-runtime-worker-faults.json), [original Python audit](benchmarks/final-runtime-python-audit.json), [post-update audit](benchmarks/final-runtime-python-audit-after.json), [npm audit](benchmarks/final-runtime-npm-audit.json), [hygiene](benchmarks/final-runtime-release-hygiene.json), [memory](benchmarks/final-runtime-memory.json).

## Historical reviews — through December 3

**December 3: release blocked; public production readiness remains incomplete and unapproved. Nothing was published or deployed.** Earlier results below are historical. [Current report](./implementation-report.md), [service checks](./benchmarks/release-services.json).

## Current gate review — 2026-12-03

Source answers use validated exact excerpts with explicit uncertainty. Experimental repair suggestions require unchanged-test verification. Structural guards reject recorded tqdm enumeration loss; bounded feedback-based repair is implemented. Real post-change AI/public repair acceptance is blocked by Ubuntu/Ollama/Docker. Passing contracts do not certify model quality.

Redis-dispatched SQL work, fenced leases, recovery/retry, cancellation and supervised process deadlines are implemented. SQL/OS contracts pass; live Redis recovery/cancellation/multi-worker acceptance is blocked. Production requires durable workers and a heartbeat. Native API indexing is process-bounded. Development fallback is not production evidence.

Persistent local PostgreSQL uses SCRAM and a restricted runtime role. Migrated data and SQLite rollback remain intact. Real encrypted DPAPI dump/decrypt/restore matches every table hash. Key dependence, scheduled external retention and separate-host recovery remain open. [Database](./benchmarks/production-database.json), [restore](./benchmarks/production-encrypted-restore.json).

Nonced production script CSP passes hydration, nonce-rotation and inline-HTML-injection checks. Platform Playwright passes three scenarios; actual Requests/PostgreSQL passes five without fake AI. Source/candidate/task quotas are bounded and public registration defaults off. Account administration was rejected by automatic approval review and was not added/run; explicit authorization remains pending.

The fixed-loopback local probe returns 120 HTTP 200 responses at concurrency eight, p95 857.52 ms. Earlier samples exceeded one second and are retained. This is not sustained/inference/container or multi-tenant capacity certification. Instrumented retrieval measured 50.034 s cold / 2.752 s cached before the final index cache; full AI latency remains unverified.

Open gates: responsive services and a failure-free optional suite, real AI/repair/worker fault acceptance, sustained load/native-memory stress, deployment-host immutable-image/OS review, actual TLS/reverse proxy, tenant/worker threat assessment and external encrypted backup/key recovery/disaster recovery. No deployment target/certificate/external destination was certified here.

The existing Compose template still shares its database initialization account with migration/API settings. Do not deploy it as a least-privilege configuration. Production startup now rejects superuser/CREATEDB/CREATEROLE/schema-CREATE runtime roles. The prepared local PostgreSQL profile passes those restrictions; a deployed Compose environment still needs separate owner/runtime credentials and live validation. Redis AOF/volume and a separate worker are configured in the template, but were not started or validated against the unavailable daemon.

Final complete optional suite: **110 passed, 6 failed, 2 errors, 0 skipped**. Failures are real Redis/Ollama/Docker contracts; both teardown errors are Redis cleanup failures. GNN, semantic and MCP batches pass. The earlier MemoryError did not recur after model-loading isolation. [Final aggregate](./benchmarks/release-complete-suite.json).

## Historical acceptance — 2026-12-02

## Fresh measured checks after WSL recovery

| Check | Actual result |
| --- | --- |
| Complete Python suite, all optional flags enabled | **103 passed, 0 failed, 0 errors, 0 skipped** |
| Four formerly failing live tests | **4 passed** focused; also pass in full suite |
| Production platform browser suite | **3 passed, 0 failed, 0 skipped** |
| Actual AI production-browser workflow | **1 passed**, real local model/Redis/Docker; 243.13-second scenario |
| Docker / Redis / Ollama | Healthy and reachable; model digest matches prior provisioning |
| Both pinned Docker runner images | Fresh isolation, timeout, OOM and cleanup probes pass |
| TypeScript / installed dependency compatibility | Pass |
| npm production and full audits | Zero known advisories |
| Python installed-package advisory audit | Zero known advisories for auditable packages; custom torch CPU wheel skipped |
| PostgreSQL application-data dump/restore | Pass; source/results/candidates/schema and persisted authorization verified |
| Existing Compose configuration | Pass with fixture settings; Compose 2.40.3 installed; no stack started |
| Startup commands | Development frontend, standalone production frontend and FastAPI/local profile checked locally |

Raw evidence: [complete suite](./benchmarks/workspace-complete-suite.json), [focused tests](./benchmarks/recovered-four-live.xml), [AI browser](./benchmarks/recovered-browser-browser.xml), [platform browser](./benchmarks/recovered-platform-browser.xml), [actual AI workflow](./benchmarks/browser-runtime.json), [modern containment](./benchmarks/recovered-sandbox-modern.json), [benchmark containment](./benchmarks/recovered-sandbox-benchmark.json), [services](./benchmarks/recovered-services.json), [restore](./benchmarks/recovered-postgres-backup-restore.json), [Compose configuration](./benchmarks/recovered-compose-validation.json).

[Production npm audit](./benchmarks/recovered-npm-audit.json), [full npm audit](./benchmarks/recovered-npm-full-audit.json), [Python audit](./benchmarks/recovered-python-audit.json), [pip compatibility](./benchmarks/recovered-pip-check.log) and [typecheck](./benchmarks/recovered-typecheck.log) retain actual output. Python audited 114 package entries and skipped torch 2.15.0+cpu, which is unavailable on PyPI. The previous [base-version torch query](./benchmarks/torch-base-advisory-audit.json) is historical evidence, not an audit of the installed vendor CPU wheel. Interpreter, native libraries, host OS, kernel and container OS packages remain outside these dependency-audit claims. No advisories were suppressed.

The existing production-origin and secure-cookie contracts pass within the complete suite. The fresh temporary PostgreSQL restore took 14.96 seconds, preserved authorization and data, and did not modify the original service/databases. It is local restore evidence, not deployment recovery certification.

## Repair and operational limits

Both fresh guided tqdm model attempts failed unchanged regression tests. Separately, the published minimal forwarding fix passes baseline/buggy/corrected Docker verification with unchanged tests and signature. [Actual model failures](./benchmarks/llm-patch-verification.json), [reference verification](./benchmarks/recovered-tqdm-reference.json). Controlled API/browser fixture success does not establish reliable public-repository model repair.

WSL's historical disk-sharing blocker is resolved in this environment. Acceptance commands keep the guest alive; cold guest startup is now awaited before Docker attestation. Both initial connection failures and successful retries are retained. Inference/browser/semantic workloads were run sequentially on this roughly 6 GB host. These measurements are not capacity or sustained-load certification. The enabled Ollama service currently runs as the unprivileged durga account with a 2200 MiB memory limit and 512 MiB swap limit; migration to the proposed dedicated account was not performed.

## Remaining production gates

- Deployment-host immutable application image/container OS scans, TLS/reverse proxy and strict CSP.
- Sustained load, quotas, abuse operations, account recovery, source retention and encrypted external backup retention/disaster recovery.
- Durable out-of-process workers and enforceable parser deadlines; current jobs are in-process with cooperative cancellation.
- Multi-tenant threat review. Local containment probes are not an exhaustive kernel/container escape audit.
- The pinned historical Python 3.8 benchmark image is end-of-life reproducibility infrastructure, isolated without network, and is not approved as a public production worker.
- Reliable general-purpose model repair and statistically supported model quality. Existing training evidence reuses 191 observations from three projects; no experiments were repeated or model promoted here.
- Explicit user approval before any publication or deployment.

Compose configuration validation did not build or launch an application stack. Local production-mode frontend testing is not a production deployment. See [delivery report](./implementation-report.md) and [startup commands](./verification.md).


## Manual workspace release review (2026-12-02)

After the reported Source Assistant failure, the complete optional suite passes 103 tests with no failures/errors/skips. Three production platform browser scenarios, nine actual Requests workspace checks, seven public tqdm checks and a cold-cache Requests model/agent investigation pass. Source Assistant now uses bounded asynchronous tasks, visible progress, cancellation, readable timeout/errors and explicit answer presentation. Retrieval reranks at most 12 lexical candidates semantically; this deliberately limits semantic recall to control CPU latency. [Actual delivery evidence](./implementation-report.md).

Release approval remains open. A real tqdm answer hallucinated a list conversion; the final real UI model candidate incorrectly removed enumeration. Neither is certified correct. The imported pair changes selected tests and verification refused execution as designed. In-process investigation state does not survive restart or support multiple workers. Native parsing/encoding cancellation remains cooperative. Existing deployment-host, load, security, durability and model-quality gates above remain applicable. No dependency installation, repeated benchmark training, publication or deployment was performed in this correction pass.
