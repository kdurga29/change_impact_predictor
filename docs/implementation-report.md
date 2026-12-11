# CodePulse delivery report

## Authentication and OAuth refinement — 2026-12-06

The authentication UI now uses recognizable Google, Microsoft and GitHub marks in a consistent vertical stack, with the redundant account label removed. Existing email/password registration and login, logout/session cookies, password visibility, and recovery-code reset remain in place. Provider availability now reports an API-check failure separately from providers that are simply unconfigured.

The backend adds optional provider-backed OAuth/OIDC flows using authorization code, PKCE, a signed short-lived state cookie, server-side token exchange/validation, and a persisted provider identity migration (schema version 4). Credentials and access tokens are not sent to the browser. Provider identity is not linked to an existing account without a verified provider email, and OAuth cannot bypass disabled production registration. No provider credentials were found or supplied, so real provider round trips are not certified; provider buttons remain unavailable until configured.

### Authentication route trace

The source route wiring is consistent: `api()` prefixes requests with `/api`, and the Next rewrite forwards `/api/:path*` to `CODEPULSE_API_URL` (default port 8000).

| UI action | Frontend path/action | Backend endpoint |
| --- | --- | --- |
| Sign in | `/login` form submit | `POST /api/auth/login` |
| Sign up | `/register` form submit | `POST /api/auth/register` |
| Forgot password | In-place recovery-code form on `/login` (not a separate URL route) | `POST /api/auth/recover` |
| Sign out | Workspace action | `POST /api/auth/logout` |
| Provider availability | Auth form initialization | `GET /api/auth/oauth/providers` |
| Google / Microsoft / GitHub | Provider button redirect | `GET /api/auth/oauth/{provider}/start`, then provider callback to `GET /api/auth/oauth/{provider}/callback` |

### Registration failure and port diagnosis

The actual browser registration error was **HTTP 403 `Request origin is not allowed.`** The current UI on `http://127.0.0.1:3001` submits to the correct `/api/auth/register` endpoint, but the development API's origin allowlist covered port 3000 and not the second local frontend port. The same restriction blocked login and recovery POSTs from 3001. The source fix permits only `localhost:3001` and `127.0.0.1:3001` in non-production; production continues to require the explicit HTTPS allowlist. `.env.example` now lists both local frontend ports.

The browser shows two different frontend builds: port 3000 is stale markup; port 3001 is the current auth UI. The running backend has healthy/readiness responses and the OAuth routes, but it still returns 403 for POSTs from 3001 after the source change, so it has not loaded the updated development-origin rule. Port 3000 is the configured allowlisted origin and passed the full browser auth flow. I did not stop/restart either process because free RAM was 623 MiB, below the 1,024-MiB guard.

The registration handler, session table, recovery-code flow and database are operational: readiness returned HTTP 200; invalid login returned the expected 401. Three synthetic `example.invalid` accounts now exist in the configured database: the two previously consented accounts were left untouched, and one additional account was authorized and created in the latest browser run. The latest run completed registration, session persistence, logout, login and final logout. One earlier synthetic account also completed recovery-code reset, new-password login and one-time-code rejection. No direct database deletion was performed.

| Validation | Actual result |
| --- | --- |
| Focused auth and ordered-migration regressions | **14 passed**: local 3001 origin allowlisting, rejection of attacker origins, OAuth route/configuration/state/PKCE checks for all providers, email session lifecycle, recovery/password controls, and migration upgrade. |
| TypeScript | **Passed**: `npm.cmd run typecheck` |
| Pylance syntax checks | **Passed**: no syntax errors in `codepulse/api.py` or the touched auth tests. |
| Browser registration / login / session / logout / password recovery | **Passed on port 3000**: registration 201; session and post-reload session 200; logout 401 afterward; login 200; recovery 200; login with new password 200; reused recovery code 401; final logout 401. |
| Latest authorized synthetic account | **Passed in live browser on port 3000**: registration 201; session after reload 200; logout 401; login 200; final logout 401. Credentials were not returned or recorded. |
| Port 3001 auth writes | **Still blocked in the running process**: registration, login and recovery POSTs return HTTP 403 origin rejection. The source-level origin fix passes tests but requires a safe API restart to take effect. |
| Browser route/readiness checks | `/login` and `/register` return 200; `/api/health` and `/api/ready` return 200; unauthenticated `/api/auth/me` returns 401. |
| Google/Microsoft/GitHub | Availability route returns 200 with all providers unavailable; each start route returns 503, not 404. Real provider credentials are not configured; callbacks were not completed. |
| Production build / service restart | Not run: free RAM was 623 MiB, below the 1,024-MiB guard. No services were started or stopped. |

After safe memory headroom is available, restart the API from the project virtual environment so the port-3001 development-origin change is active; confirm its owning process before stopping it. For the official preview, rebuild and start the frontend with `npm.cmd run build` then `npm.cmd run app`; use only one frontend on port 3000. Before enabling OAuth on an existing database, apply the ordered schema migration with the migration owner. Required provider variables and callback registration details are listed in `.env.example` and `docs/deployment.md`.

## Latest frontend correction pass — 2026-12-06

The latest review corrections are implemented directly in the existing frontend.

- The landing hero now uses a refined dark 3D dependency visualization with polished spherical nodes, visible dependency links, a highlighted central source node and pointer-driven camera/parallax movement.
- The three metadata items beneath the hero were removed completely.
- The previously empty middle informational section was rebuilt as three structured cards: changed source, dependency path and evidence review.
- The footer is now minimal: only the pulse-branded CodePulse name remains. The descriptive sentence and Features/Demo/Workspace footer links were removed.
- Authentication keeps the existing account integration and now presents a stronger pulse-branded sign-in/sign-up layout with Google, Microsoft and GitHub controls, password visibility, recovery-code reset, validation guidance, loading, provider-not-configured, error and success states.
- The product grid, typography, spacing and responsive breakpoints were adjusted to avoid overflow and preserve a dense, premium layout.

| Validation | Actual result |
| --- | --- |
| TypeScript | **Passed**: `npm.cmd run typecheck` |
| Production build | **Passed**: `npm.cmd run build` |
| Desktop preview | **Passed**: 1440 px landing and auth screenshots inspected |
| Tablet preview | **Passed**: 768 px overflow probe |
| Mobile preview | **Passed**: 390 px landing and auth screenshots inspected |
| Public-route overflow | **Passed**: `/`, `/features`, `/demo`, `/login`, `/register`, `/workspace` had no horizontal overflow |

## Premium frontend redesign — 2026-12-06

The frontend now uses a cohesive violet-and-white product system with restrained dark surfaces and a restrained pulse identity. The landing hero presents a dependency/impact graph instead of decorative 3D sculpture, and the page hierarchy, typography, spacing, cards, navigation and footer have been refined for desktop and mobile use.

The authentication experience now includes sign-in, sign-up, Google/Microsoft/GitHub controls, password visibility, field guidance, loading states, provider-not-configured feedback, recovery-code password reset, validation success, error alerts and success alerts. Social providers remain explicitly unconfigured unless the existing backend is later wired; no OAuth claims or credentials were added.

The workspace, project, import, graph, assistant, regression and fix surfaces retain their existing API behavior and receive the shared refined panel, form, table, button and responsive design system. The frontend production build completed successfully and the preview was inspected at 1440px, 768px and 390px. Playwright checks found no horizontal overflow across the landing, features, demo, login, register and workspace routes.

Validation:

| Validation | Actual result |
| --- | --- |
| TypeScript | **Passed**: `npm.cmd run typecheck` |
| Production build | **Passed**: `npm.cmd run build` |
| Desktop/mobile preview | **Passed**: landing and auth screenshots inspected at 1440 px and 390 px |
| Responsive overflow probe | **Passed**: no overflow at 1440 px, 768 px or 390 px across public routes |
| Social-provider UI | **Verified**: unavailable-provider feedback displayed safely without implying OAuth is connected |
| Browser E2E suite | **Deferred**: complete isolated-backend suite was not run in this frontend pass |

## Resume validation continuation — 2026-12-06

The continuation started with a bounded service probe. It measured **1,035 MiB free physical RAM and 4,898 MiB free commit headroom**; Ubuntu was stopped and Redis, Ollama, Docker and the configured API endpoints were not available. The probe made no credential read and reported only capability/status values.

A follow-up memory check before service startup measured **958 MiB free physical RAM and 4,735 MiB free commit headroom**. It breached the documented **1,024-MiB free physical RAM** startup guard, so no PostgreSQL cluster, Redis daemon, Docker/WSL guest or Ollama process was started. This intentionally stopped the resume sequence before the disposable PostgreSQL validation runner and before live AI execution.

Actual continuation outcome:

| Check | Actual result |
| --- | --- |
| PostgreSQL disposable test database | **Not started**: the follow-up memory guard fell below 1,024 MiB free physical RAM. The four pending PostgreSQL tests remain unrun. |
| Redis / Docker / Ollama sequential startup | **Not started**: the sequence stopped before the first service for the same memory-safety guard. |
| Restart recovery | **Not started**: no owned Redis/PostgreSQL/Docker runtime was launched. |
| Live AI functionality | **Not verified**: Ollama was not started and no model inference request was made. |
| Remaining integration tests | **Not run**: the live suite was not started; no synthetic passes or skips were recorded. |
| Source snapshots | **Retained**: no source snapshot deletion or cleanup was performed. |
| Frontend / publication / deployment | **Not modified or published**: no frontend build, deployment or publication step was run. |

This continuation produced no passing live integration result. Historical earlier passes remain explicitly historical and are not reclassified as current acceptance. The source retention decision remains open and pending explicit user policy.

## Backend runtime verification attempt — 2026-12-06

A fresh Windows memory snapshot reported **654 MiB free physical RAM** and **2,458 MiB commit headroom**; Ubuntu was stopped. The documented integration startup guard requires at least **1,024 MiB free RAM and 3,072 MiB commit headroom**, so WSL/Docker/AI services were not started. A subsequent credential-safe live connectivity probe was denied before execution. No passwords, URLs or secret values were printed.

After the direct probe was denied, the existing application endpoints were used without reading environment variables or credential values: `/api/health` and `/api/ready` both returned **HTTP 200**. Readiness therefore confirms that the configured database answered its query and required schema-version check. It does **not** identify the database dialect or prove PostgreSQL role permissions. The endpoint only pings Redis when Redis is configured, so HTTP 200 alone does not establish Redis availability.

The health endpoint reports an empty runtime profile, **execution disabled**, **semantic model unavailable**, and **local model unavailable**. No PostgreSQL/Redis/Docker startup, Compose rendering, role-permission check, restart-recovery test or complete live-integration suite was completed. The previous focused run remains **20 passed, 4 skipped**; those four PostgreSQL tests require `CODEPULSE_TEST_DATABASE_URL`, which was not configured in that run. Do not treat the earlier static Compose YAML check or historical live-service results as current acceptance. AI inference, semantic retrieval and isolated regression execution are not enabled/verified in the current runtime.

Retention-code inspection confirms cleanup for expired login/recovery credentials, terminal jobs/work items (7-day default) and patches (30-day default), in batches of 500. Source snapshots are deliberately preserved and have no age-based expiry. No source deletion policy was invented; choosing one requires an explicit product/data-retention decision. No cleanup data was deleted in this continuation.

## Backend audit remediation — 2026-12-06

The read-only audit below records the findings as they stood before this follow-up. The code-level findings were addressed or confirmed already fixed, and the task/deletion race is now fenced across the local registry and database commit.

| Validation | Actual result |
| --- | --- |
| Focused audit, quota, lifecycle and PostgreSQL test selection | **20 passed, 4 skipped, 0 failed**. The four skips are the two PostgreSQL quota tests and two existing PostgreSQL integration tests; `CODEPULSE_TEST_DATABASE_URL` was not configured. |
| Pylance syntax checks | **No syntax errors** in the modified runtime and test files. |
| Compose YAML and credential separation | **Parsed and checked**: migration uses `codepulse_migrate`; API/worker use `codepulse_app`; the database bootstrap account is separate. |
| Compose runtime/config command | Not run: Docker is not installed in this Windows environment. No services were started. |

Project deletion now holds the investigation registry fence while committing deletion and cancelling/removing local tasks; local registration uses the same fence after the database owner lock. Task completion/error handlers cannot overwrite terminal cancellation. Tests cover concurrent admission/deletion and a publisher racing deletion. Tests also cover sanitized route, middleware and database errors, security headers, immediate `timed_out` SSE closure, source-free logs, SQLite quota contention, retention and migrations. Quota serialization uses the existing SQLite writer reservation/PostgreSQL owner-row lock; PostgreSQL contention remains unverified because its test URL was unavailable.

The audit's reported exception, SSE, quota, logging and Compose credential defects were already corrected in the checked-out files, but the audit/checklist and probe narrative had not been refreshed. Focused tests now verify those behaviors. Authorized investigation progress may still contain source excerpts in API task views; logs do not, and the task/event registry is bounded. Broader capacity controls, age-based data cleanup, Redis/PostgreSQL fault recovery, TLS/proxy/isolation and external backup acceptance remain open.

The workspace has no Git metadata, so a baseline diff or exhaustive list of pre-existing uncommitted edits cannot be produced. I reviewed the current relevant backend, test, Compose and audit files directly. No frontend files, model weights, training results or dependencies were changed; the full suite was not repeated. Nothing was published or deployed.


## Final read-only backend audit ? 2026-12-06

**Complete Python suite: 117 passed, 0 failed, 0 errors, 0 skipped**, including live PostgreSQL, Redis, Ollama, Docker, CodeBERT/FAISS and semantic MCP. [Final feature classifications, 55-module review and release blockers](final-backend-audit.md), [actual suite results](benchmarks/backend-audit-suite.json).

At the read-only audit timestamp, three isolated probes reproduced defects in unexpected-error headers, deletion of active in-process investigations and analysis SSE timeout termination, and the report described privileged Compose runtime credentials. The current-code follow-up above resolves/tests the code-level findings and confirms separate Compose identities by YAML inspection; Docker runtime validation is unavailable. PostgreSQL multi-worker/Redis-daemon restart, deployed isolation, account operations and general repair quality remain release gaps. Health load passed 120 requests but p95 was 2326.231 ms. Minimum free RAM was 2 MiB and commit headroom 276 MiB. The already-running API reports AI/semantic/execution integrations unavailable; separately configured test success does not enable them.

Existing SAGE/GAT/GCN checkpoints performed real inference without benchmark retraining. Cached Requests source passed import/static analysis with unresolved calls reported. Final hashes show **163 fingerprinted code/frontend/test/script/configuration files unchanged**. No code/dependency/configuration changes, frontend redesign, publication or deployment occurred. Earlier sections remain dated evidence, not the latest audit verdict.

## Final runtime validation — 2026-12-06

**All six formerly skipped live tests passed: 6 passed, 0 failed, 0 errors, 0 skipped.** This closes those local runtime gates; it is not a new complete-suite run or production-deployment certification. The earlier 111-pass/6-skip result below remains dated evidence. No frontend code, model weights or training experiments were changed. Nothing was published or deployed.

### Recovery and resource use

The existing Ubuntu guest started normally in approximately 28 seconds. Docker, Redis and Ollama were already configured and became active; no disk repair, distribution reset, Windows restart or WSL configuration change was required. [Service/role checks](benchmarks/final-runtime-services.json) confirm Docker 29.1.3 with user namespaces/seccomp, Redis 7.0.15 PONG, healthy Ollama and the restricted PostgreSQL role. PostgreSQL still has 13 snapshots; superuser, database creation, role creation and public-schema CREATE privileges are all false. Fsync, synchronous commit and full-page writes are on. A temporary stdin keeper held WSL available during validation and was closed afterward; these are measured service results, not a new permanent Windows service. Keep an Ubuntu session open when reproducing the tests. No distro/service shutdown command was issued.

The host has 5989 MiB physical RAM. Before guest startup, free RAM was 531 MiB and commit headroom 3264 MiB; startup temporarily reduced these to 69/671 MiB. [Memory samples](benchmarks/final-runtime-memory.json) record further paging pressure and Windows automatically extending its commit limit. The guest reports 2830 MiB RAM and 1024 MiB swap. No host resource-exhaustion event was recorded during the checked interval; the Docker probe's deliberate, cgroup-confined OOM is a separate successful containment test. [Host events](benchmarks/final-runtime-host-events.json).

No frontend build, application server, CodeBERT or GNN process ran alongside live inference. Tests used fresh sequential processes and one-thread BLAS pools. Recorded minima were 2 MiB free physical RAM and 397 MiB commit headroom; Windows automatically increased its commit limit from 17681 to approximately 22606 MiB. No global memory settings were changed. An unrelated CPU training process appeared during later validation and was not started, stopped or changed here. Models were unloaded after inference. The full simultaneous frontend/CodeBERT/Ollama/worker stack is still not certified on this host; the existing startup memory guard remains unchanged.

### Actual live results

| Check | Actual result |
| --- | --- |
| Redis rate limit/TTL, expired lease/fencing, lost dispatch/persisted worker result | **3 passed**, real Redis database 15 and isolated SQL fixtures; no flush of unrelated keys. |
| Pinned Docker differential verification | **1 passed**, real baseline, changed and corrected runs. |
| Configured 1.5B model agentic investigation | **1 passed in 36.64 s**, actual generation, allowlisted actions and source citations. |
| Configured 1.5B model authenticated generated-patch workflow | **1 passed in 88.31 s**, real model candidate, approval enforcement and identical tests executed in Docker. |
| Additional owned-supervisor crash/restart and cancellation probe | **4 checks passed**: interrupted durable claim recovered on attempt two, stale publisher fenced, active cancellation published no result, supervisor accepted subsequent work. Real Redis with an isolated SQLite test store; not PostgreSQL multi-worker certification. |
| Fresh Docker containment | Passed UID/network/read-only/capability/cgroup checks, timeout, bounded container OOM and cleanup; attestation refreshed for the pinned modern runner. |
| Security/configuration contracts | **58 passed**, including origin/cookie controls, ownership, CSRF, archive/path limits, agent allowlists, grounding and approval/attestation gates. |

[Six-test aggregate](benchmarks/final-runtime-six-tests.json), [Redis JUnit](benchmarks/final-live-redis.xml), [Docker JUnit](benchmarks/final-live-docker.xml), [agent JUnit](benchmarks/final-live-agent-default.xml), [patch JUnit](benchmarks/final-live-patch-default.xml), [real agent evidence](benchmarks/final-runtime-agent-default-evidence.json), [actual patch/test outcomes](benchmarks/final-runtime-patch-evidence.json), [worker fault probe](benchmarks/final-runtime-worker-faults.json), [containment](benchmarks/final-runtime-sandbox.json), [security JUnit](benchmarks/final-runtime-security.xml).

The tests were unchanged. A validation-only observer recorded the actual candidate result/error without replacing generation or altering its return value. No AI response or Docker runner was mocked in these live checks. Controlled-fixture success does not establish general public-repository repair accuracy.

### Retained failures and efficient alternative

The first 1.5B cold smoke request reached its 60-second deadline. Its later real patch request succeeded within the application's existing 180-second budget; generation took 66.364 seconds, including 31.063 seconds loading and 49.112 seconds to first token. This is not a low-latency guarantee.

The already-installed 0.5B model completed basic inference and agentic investigation, but its patch test **failed**. A separate diagnostic found repeated unchanged edits and an unsupported division-by-zero explanation. Existing validation rejected that candidate; it was never certified. [Smoke results](benchmarks/final-runtime-inference.json), [small-model agent](benchmarks/final-runtime-agent-evidence.json), [failed patch](benchmarks/final-live-patch.xml), [diagnostic](benchmarks/final-runtime-patch-diagnostic.json). No prompt was hardcoded to manufacture benchmark success.

The demonstrated low-resource alternative is CLI-only staged validation: keep WSL available, disable embeddings for these six runtime tests, run Redis/Docker first, load one model for patch/agent checks, then unload it. The 0.5B model is a measured investigation alternative, not a validated repair replacement. [Reproduction and exact commands](verification.md#final-live-runtime-validation--2026-12-06).

### Security update and source-release status

The fresh Python advisory audit found **30 advisories in installed filelock 4.2.4**. Only that existing dependency was updated to **4.3.0**, and the optional/tested ML requirements now constrain it. Dependency compatibility and cross-process lock exclusion/release pass. Real local CodeBERT/FAISS retrieval also passed after the update (**1 passed in 162.74 s**); no training was repeated. The live six-test runs preceded this dependency update; the affected model-loading consumer was revalidated afterward.

The repeat Python audit reports **zero known advisories in auditable packages**, with the custom `torch 2.15.0+cpu` wheel explicitly unaudited because it is unavailable on PyPI. The production npm audit reports **zero known advisories**. [Original audit](benchmarks/final-runtime-python-audit.json), [post-update audit](benchmarks/final-runtime-python-audit-after.json), [file-lock check](benchmarks/final-runtime-filelock.json), [post-update semantic JUnit](benchmarks/final-runtime-semantic-after-audit.xml), [npm production audit](benchmarks/final-runtime-npm-audit.json). These do not certify vendor wheels, native libraries, container OS packages or the host kernel.

[Release-hygiene checks](benchmarks/final-runtime-release-hygiene.json) scanned 345 candidate source/configuration/documentation files with no matches for the recorded secret patterns; that is not exhaustive secret detection. Frontend source hashes are unchanged. Private profiles, source snapshots, databases, model weights and generated caches remain ignored. MIT licensing and contributing guidance exist. There is no Git metadata/canonical remote here, so an exact tracked-file release audit and private vulnerability-reporting destination remain maintainer actions before publication.

Local runtime acceptance supports an **experimental open-source release candidate**, with these disclosures. Public deployment remains unapproved: the Compose template still reuses its privileged initialization database identity and will fail the runtime-role guard; separate migration/runtime credentials are required. Local Redis has AOF disabled, and a real Redis-daemon restart was not performed; SQL remains the authoritative work store. PostgreSQL multi-worker failure testing, sustained concurrent load/memory tests, TLS/reverse proxy, deployment-image/OS review, external encrypted backup/key recovery, tenant isolation review and general AI accuracy remain unresolved. See [updated production review](production-readiness.md) and [security assessment](security.md).

## Earlier local delivery evidence

## Local delivery and remaining runtime gates — 2026-12-06

**The application runs at http://127.0.0.1:3000 with the correct API and persistent PostgreSQL. Full optional runtime acceptance remains blocked. Nothing was published or deployed.** Sections below “Earlier delivery evidence” retain historical measurements.

### Startup

The correct backend module is `codepulse.api:app`, from the repository root, with `.venv/Scripts/python.exe`. The reported `web_api` module does not exist. Python 3.13.3 is configured; `pip check` reports no broken requirements. Next.js is 16.4.6.

```powershell
# From C:/Users/dmbbs/Downloads/CodePulse:
npm.cmd run build
npm.cmd run app -- --postgres
# In a separate terminal:
npm.cmd run app:check
```

The [supervisor](../scripts/start-codepulse.mjs) launches the API and production frontend, checks readiness and the frontend proxy, refuses occupied foreign ports and duplicate supervisors, and stops only its own API/frontend children. A duplicate launch was actually rejected. Its PostgreSQL option [starts/reuses the existing prepared cluster](../scripts/start_local_postgres.py), without provisioning accounts or changing roles/data. [Startup checks](benchmarks/completion-startup.log) pass. Use `npm.cmd run app` for SQLite development, or `npm.cmd run app:dev` for Next development; stop the owning terminal before changing profiles. [Full startup/reproduction commands](verification.md).

### Frontend and reliability

The existing graphite/citron identity is preserved across authentication and all eight workspace sections. [Workspace changes](../src/components/workspace.tsx) distinguish hypothetical investigations from detected changes, correct the overview prompt, display recorded test-run counts, and add analysis polling fallback. [API errors](../src/lib/api.ts) preserve HTTP status so service failures are not presented as ordinary signed-out sessions.

[Shared styles](../src/app/redesign.css) refine typography, forms, project spacing, code comparisons, settings and mobile tables. Visual review exposed and corrected duplicate button outlines, cramped test names, excess project-header spacing and stale overview copy. The always-dark demo diff now has readable colors in both themes. A measured dark-mode hover problem was corrected; the browser suite checks the theme control's actual hovered contrast.

The [assistant](../src/components/source-assistant.tsx) has a live elapsed timer and a deadline on the event-stream path as well as polling; a silent stream cannot leave an endless loading indicator. Owned API cancellation remains intact. The [explorer](../src/components/explorer.tsx) and [3D scene](../src/components/graph-scene.tsx) center actual nodes, size the camera to the graph, clear stale selections and highlight only real edges on recorded paths. Search, filters, camera controls, labels, source references and the accessible dependency list remain. No repository nodes/edges were fabricated. The homepage remains a labeled illustration.

### Actual validation

| Check | Result |
| --- | --- |
| Python, deduplicated sequential coverage | **111 passed, 6 skipped, 0 failures, 0 errors**, 117 cases. Every test file was attempted; fresh isolated ML/PostgreSQL runs replace their initially deferred/skipped outcomes. |
| GNN unit checks | **5 passed**, synthetic fixtures; no benchmark training repeated. |
| Real CodeBERT/FAISS retrieval | **1 passed**, actual local weights and persistent vectors. |
| Semantic MCP client | **1 passed**, real stdio tools, rejection controls and persisted vectors. |
| PostgreSQL persistence | **2 passed** in an isolated temporary cluster; configured cluster also confirms schema version 1, restricted role and 13 preserved snapshots. |
| Dependencies / TypeScript / production build | Passed; build and native-library concurrency limited. |
| Production Chromium platform | **5 scenarios passed**, including authentication, ZIP import/comparison, source/history, candidate decisions/download, settings, trusted-fixture execution and accessibility. |
| Actual Requests browser workflow | **5 checks passed, zero page errors**: actual archive, live source retrieval, analysis, test pagination/export, preferences and strict CSP. Explicit source-only scope; no mocked AI. Its temporary project was deleted. |
| Responsive verification | Homepage, authentication, every workspace section, Features and analyzed Demo checked at **1920, 1440, 1280, 1024, 768, 390 and 360 px**. |

[Python aggregate](benchmarks/completion-summary.json), [initial sequential run](benchmarks/completion-python.json), [GNN](benchmarks/completion-ml-unit.xml), [CodeBERT/FAISS](benchmarks/completion-semantic.xml), [semantic MCP](benchmarks/completion-semantic-mcp.xml), [PostgreSQL](benchmarks/completion-postgres.json), [typecheck](benchmarks/completion-typecheck.log), [build](benchmarks/completion-build.log), [platform JUnit](benchmarks/completion-platform-browser.xml), [Requests checks](benchmarks/completion-requests-browser.json).

The six skips are the two durable Redis worker cases, shared Redis TTL/rate-limit case and three Ollama/Docker integration cases. Their existing opt-in guards were preserved. **These are not successful reruns of the six earlier failures/two teardown errors.** Actual agentic inference, generated-patch verification and live durable-worker recovery remain unverified. Independent SQL fencing, process containment, lifecycle and source-grounding contracts pass within the count above.

### Screenshots

Full-page [screenshots](screenshots/completion/) include [desktop overview](screenshots/completion/overview-1440.png), [tablet import](screenshots/completion/import-repository-768.png), [mobile Regression Lab](screenshots/completion/regression-lab-390.png), [dark Fix Studio](screenshots/completion/fix-studio-dark-1440.png), [dark mobile login](screenshots/completion/login-dark-360.png) and [3D impact](screenshots/completion/impact-3d.png). Contact sheets and individual full-size captures were visually reviewed, issues corrected and screenshots recaptured. Finite CSS transitions are disabled in screenshot capture to show settled themes; WebGL scenes actually render in Chromium.

### Services, memory and remaining limits

[Fresh checks](benchmarks/completion-services.json) confirm frontend/proxy/API readiness and restricted PostgreSQL. The running profile intentionally uses static analysis and source retrieval without loading embeddings/Ollama into its API; semantic functionality was validated separately above.

Ubuntu is **stopped**; Redis PING times out and Ollama is unreachable. Docker execution and live worker crash/restart/recovery/cancellation are not certified. On this 5989 MiB host, the final probe measured **844 MiB free RAM and 1943 MiB free commit headroom**. Starting the full WSL/model stack would risk another memory failure. No forced WSL recovery, disk changes, Windows restart, privileged account tools or unrelated-process termination occurred. Optional `--integrations` startup requires at least 1024 MiB free RAM and 3072 MiB commit headroom before attempting the existing local profile; healthy services, sandbox attestation and real inference still require separate acceptance.

Heavy validation ran sequentially. [The test runner](../scripts/validate_sequential.py) records memory before each batch and explicitly reports blocked ML batches. [The build launcher](../scripts/build-frontend.mjs) limits Node heap to 1024 MiB, native compiler threads to one and Next page workers to one.

[Frontend measurements](benchmarks/completion-frontend-performance.json) record actual homepage/demo canvases and two-second animation-frame samples. These headless samples **do not establish smooth 60-fps rendering, GPU performance or sustained capacity**. Lazy loading, bounded pixel ratios, offscreen pausing and reduced-motion behavior remain. Historical retrieval latency of 50.034 s cold / 2.752 s cached was not remeasured end to end; no AI latency gain or model superiority is claimed. Sustained load, healthy real inference and reliable public-repository AI repair remain open.

## Earlier delivery evidence

## Release-blocker continuation — 2026-12-03

**Release remains blocked. No publication or deployment occurred.** The frontend visual system has been comprehensively redesigned while routes, backend behavior, security controls, dependencies, model weights, and GNN training remain unchanged. Everything below the historical heading is evidence from December 2, not current runtime acceptance.

## Backend stabilization attempt — 2026-12-03

The requested service recovery and fresh full-suite run were **not safe to perform in this environment**. The host has 5.85 GiB visible physical memory, approximately 599 MiB free, 0 MiB reported by the Windows available-memory counter, and 14,284 MiB committed against a 16,773 MiB limit. The earlier WSL investigation recorded an unresolved Ubuntu VHD sharing lock after a resource-exhaustion disk-flush failure. I did not launch or restart WSL, Docker, Redis, or Ollama, and did not stop unrelated processes.

Bounded checks at 2026-12-03 06:04 UTC produced:

| Component | Actual result |
| --- | --- |
| Ubuntu / WSL | `WslService` is running; Ubuntu is listed stopped. Guest startup was not attempted because of memory pressure and the documented unresolved VHD lock. |
| Docker | `docker.exe` is not available on the Windows PATH and `com.docker.service` is not registered. No daemon or container health could be validated. |
| Redis | No listener on `127.0.0.1:6379`; unavailable. |
| Ollama | No listener on `127.0.0.1:11434`; unavailable. No inference was run. |
| PostgreSQL | Windows service `postgresql-x64-18` is running and `pg_isready` accepts connections on port 5432. CodePulse's configured port 55432 has no response, so the project database profile was not validated. |
| CodePulse API / workers | Port 8000 is owned by a Python process, but `/api/ready` returns 404; it is not valid CodePulse readiness evidence. Redis-backed durable worker execution/recovery could not be validated. |
| Frontend | `http://127.0.0.1:3000/` returns HTTP 200; it was left unchanged. |

The last measured complete optional suite remains **110 passed, 6 failed, 2 errors, 0 skipped**; it was not rerun under the current memory pressure. Its six failures are `tests/test_durable_worker.py::test_expired_lease_is_recovered_and_old_result_is_fenced`, `tests/test_durable_worker.py::test_real_worker_recovers_lost_dispatch_and_persists_result`, `tests/test_redis_runtime.py::test_actual_redis_shared_rate_limit_and_ttl`, `tests/test_runtime_integrations.py::test_actual_agentic_inference_uses_tools_and_citations`, `tests/test_runtime_integrations.py::test_actual_isolated_differential_verification`, and `tests/test_runtime_integrations.py::test_actual_authenticated_generated_patch_approval_and_tests`. Both errors are Redis-connection failures during teardown of the two durable-worker tests. The Redis, Ollama and Docker-dependent runtime gates therefore remain open; the recorded suite results are not fresh acceptance.

No application code, frontend files, model weights, or service configuration were changed. No training, publication, or deployment was performed. Current bounded service evidence is in [release-services.json](./benchmarks/release-services.json); the unresolved disk-lock measurements are in [wsl-disk-lock-diagnosis.md](./wsl-disk-lock-diagnosis.md).

## Frontend transformation — 2026-12-03

The public pages and authenticated workspace now share a graphite-and-citron design system with balanced typography, refined spacing, polished light/dark modes, responsive tablet/mobile layouts, reduced-motion support, scroll-reveal transitions, and interactive visual states. Existing frontend routes and API-backed workflows were retained; no dependency was added.

- Homepage and Features copy now prioritizes clear descriptions of repository impact and test evidence. The demo heading describes its actual subtotal fixture. Workspace navigation uses direct names for Change impact, AI Code Assistant, Regression Lab, Fix Studio, History, and Settings.
- The existing Three.js dependency explorer continues to use the selected analysis data. Graph labels pair concise function names with source-file locations, selecting a graph/list node exposes its source reference, and empty dependency results explain static-analysis limits. Existing search, filters, camera zoom/reset, and source actions remain.
- Removed a misleading homepage illustration selection control that was not implemented by its scene. Mouse-responsive camera motion and the pause/reduced-motion controls remain.
- Accessibility checks exposed low-contrast transient scroll animation and a low-contrast step marker. The animation now moves without fading text, and the light-theme accent has sufficient contrast. The site header no longer overlays long pages.

### Frontend validation

| Check | Result |
| --- | --- |
| TypeScript | Passed |
| Production build | Passed |
| Platform Playwright | **3 passed, 0 failed**, one worker |
| Accessibility | Axe checks passed on homepage light/dark, demo, and workspace flows |
| Responsive checks | No horizontal page overflow at 390 px and 768 px |
| Visual review | Desktop, tablet, mobile, dark mode, 3D impact, and workspace screenshots captured and inspected under `test-results/` |
| Local frontend | http://127.0.0.1:3000 |

The Playwright run used its isolated test API/database for platform workflows and shut those test services down afterward. The frontend development server started for this task responds at port 3000. A separate `uvicorn web_api:app` process was found listening on port 8000 during final validation; it was not started or modified here and was left untouched. No Ollama inference, Docker regression workload, GNN training, publishing, or deployment was started.

### Environment

Earlier checks reported Ubuntu as running while guest commands timed out. The later bounded check above found Ubuntu stopped, PostgreSQL responding only on host port 5432 (not CodePulse's configured 55432), and an HTTP 404 rather than readiness on port 8000. See the [latest service evidence](./benchmarks/release-services.json); no forced VM/disk manipulation occurred. The frontend remains available at http://127.0.0.1:3000. Retrieval-only results from prior checks do not establish current service health; **fresh real AI, Redis dispatch/recovery and Docker repair acceptance remain unverified**.

### Corrections

- Answers now use model-selected exact source passages instead of presenting unrestricted prose as source facts. Snapshot text and starting line are validated; invalid citations are rejected and empty support abstains. Uncertainty is explicit even if the model claims confidence. Explicit function focus takes precedence over generic matches. This narrows answers; it does not prove relevance, runtime behavior or general accuracy.
- The recorded incorrect tqdm candidate removed `enumerate(...)`. Structural checks now reject removed return wrappers and changed signatures/defaults. These checks address that regression, not arbitrary semantic bugs. The UI restricts repairs to **experimental suggestions with mandatory unchanged-test verification**; approval alone does not certify correctness.
- A bounded repair operation establishes actual baseline/changed outcomes, retrieves targeted evidence, tries at most two candidates and incorporates real failures/rejections. Explicit approval and attested Docker execution remain required. The durable `/projects/{id}/repairs` API requires a distinct baseline and identical selected tests. Its live public execution is blocked; unit contracts are not public repair evidence. [Historical model failures](./benchmarks/llm-patch-verification.json), [incorrect UI candidate](./benchmarks/public-repository-workspace.json), [independently verified reference](./benchmarks/recovered-tqdm-reference.json).
- Semantic reranking still considers at most 12 lexical candidates, now encoding at most 1000 characters around a lexical match. Full chunks remain available for evidence. Query vectors are separately cached; indexing has a two-entry content cache with copied outputs and source invalidation. Both investigation paths reuse retrieval. The supervised worker child persists across tasks to retain loaded libraries.
- Owned server-sent events stream progress and validated excerpts, with polling fallback. First-token, prompt and generation timings are recorded. No unchecked model prose is streamed as a fact.
- Redis dispatch now uses SQL-persisted payloads/results, admission limits, fenced leases, heartbeats, lost-dispatch reconciliation and at most three total worker attempts. Analysis, investigation and bounded repair use out-of-process work when configured. Production requires PostgreSQL/Redis and a worker heartbeat, and rejects legacy synchronous analysis/explanation paths. Development without Redis retains an explicit local fallback. **Live Redis restart, recovery, cancellation and multi-worker acceptance have not passed.**
- Native indexing on durable/production API paths has a hard 15-second process deadline. Windows worker children use a kill-on-supervisor-close Job Object with a 1536 MiB memory ceiling. Actual SQL fencing, child reuse and OS termination contracts pass independently of Redis.
- CSP has fresh per-request nonces, dynamic rendering, no unsafe-inline/unsafe-eval in production script policy, and preserved style attributes for existing animations. Browser checks confirm hydration, nonce rotation and blocked parser-inserted script. Public registration defaults to disabled in production. Source is capped at 64 MiB/account, candidates at 100/project, and completed tasks at seven days.

### PostgreSQL and recovery

Existing SQLite records were copied into persistent SCRAM-authenticated PostgreSQL 18; SQLite remains intact. The runtime role is not a superuser and cannot create databases, roles or schema objects. Fsync, synchronous commit and full-page writes are enabled. The ignored credential profile has current-user directory ACLs; reports contain no credentials. [Configuration/migration](./benchmarks/production-database.json).

A real dump was encrypted with current-user Windows DPAPI, decrypted and restored into a fresh temporary database in this project-owned cluster. Every table count/hash matched; temporary plaintext was removed. Encrypted backups are operator-managed and are not automatically pruned. This is not scheduled external backup/disaster-recovery certification; DPAPI recovery depends on the operator's Windows keys. [Encrypted restore](./benchmarks/production-encrypted-restore.json).

### Measurements

| Check | Actual result |
| --- | --- |
| Complete optional Python suite | **110 passed, 6 failed, 2 errors, 0 skipped**; all optional tests enabled |
| Final index/grounding/workflow contracts | 33 passed |
| SQL worker-child/fencing contracts | 2 passed |
| OS containment and bounded parser | 2 passed |
| Production configuration contracts after final restricted-role startup guard | 10 passed |
| Production platform Playwright | 3 passed |
| Actual Requests/PostgreSQL Playwright | 5 passed, zero page errors; explicit retrieval-only results, no mocked AI |
| Production build / TypeScript / touched diagnostics | Passed |
| Local API/PostgreSQL load | 120 requests, concurrency 8, all HTTP 200; p95 857.52 ms against a 1000 ms target |

[Complete suite](./benchmarks/release-complete-suite.json), [initial aggregate](./benchmarks/release-complete-suite-first.json), [focused contracts](./benchmarks/release-final-contracts.xml), [platform browser](./benchmarks/release-platform-browser.xml), [Requests browser](./benchmarks/release-repository-browser.json), [load](./benchmarks/release-load.json).

The final failures are the two durable Redis tests, shared Redis rate-limit/TTL test, actual agentic Ollama test, isolated Docker differential test and authenticated generated-patch workflow. Both teardown errors are Redis cleanup connection failures. The final GNN, semantic and MCP batches pass; no tests were skipped. The initial runtime MemoryError did not recur after isolating model loading. The aggregate includes pytest's two teardown error records; it is not a claim of 118 distinct test functions. Contract fixtures and synthetic GNN unit tests are not repeated benchmark training experiments or real AI accuracy evidence.

The full aggregate precedes the final restricted-role production startup guard; its [10 focused production contracts](./benchmarks/release-production-contracts.xml) were run afterward. The final real Requests browser run was repeated against the latest restarted API and again passed all five checks. The Compose template still needs separate deployment migration/runtime credentials; production startup rejects privileged runtime roles. Redis AOF/volume and worker template changes were not launched against the unavailable daemon.

Instrumented Requests retrieval measured **87.418 s cold / 4.246 s cached** before short windows, then **50.034 s / 2.752 s**. [Before](./benchmarks/release-retrieval-profile-before-window.json), [after](./benchmarks/release-retrieval-profile.json). These individual retrieval profiles are not controlled capacity comparisons or end-to-end AI timings. The final index cache was added afterward. No fresh improvement over the historical 81.155-second complete answer is claimed while Ollama is unavailable.

Failed load samples remain: [p95 7449.64 ms during ML](./benchmarks/release-load-during-ml.json) and [p95 2363.42 ms during browser activity](./benchmarks/release-load-before-explicit-loopback.json). The final probe constructs an explicit loopback client before timing, disabling system proxy discovery. No configured proxy was detected; these samples do not prove a causal application speedup. Sustained/inference/container load remains open.

### Release gates still open

1. Restore Ubuntu/Redis/Ollama/Docker; validate real source selection/uncertainty, bounded public repair, worker crash/restart/recovery/cancellation and the complete suite without failures/errors. The initial full run included MemoryError as well as unavailable services. The final run isolates CodeBERT from GNN/Ollama-only batches, retaining all semantic/MCP tests.
2. Complete sustained/inference/container load, multi-worker fault testing and native-memory stress validation. General AI accuracy is unproven; keep experimental/mandatory-verification restrictions.
3. Deployment-host immutable-image/OS review, dedicated-worker/tenant threat assessment, actual TLS/reverse proxy, external encrypted backup/key retention and disaster recovery. No deployment target, certificate or external backup destination was certified here.
4. Privileged account provisioning/recovery/session revocation: automatic approval review rejected adding create/reset/revoke tooling without explicit authorization. It was **not added or run**; approval was requested and remains pending. Public registration stays disabled by default in production.
5. Separate approval before publication/deployment.

[Checklist](../IMPLEMENTATION.md), [production review](./production-readiness.md), [startup/reproduction](./verification.md).

## Historical report — 2026-12-02

The following records completed manual workspace testing on 2026-12-02. It is retained as historical evidence, not fresh runtime certification.

## Reproduced Source Assistant failure

Playwright used the actual imported Requests source: 37 files, 691 indexed functions and 994 retrieval chunks. Clicking Investigate source produced only “Working…” and no trace after ten seconds. The original POST returned **HTTP 500 after 240.705 seconds**, with plain-text “Internal Server Error”. Next.js logged ECONNRESET / socket hang up. Ollama had not received generation during the observed initial wait. [Before request/response](./benchmarks/requests-assistant-before.json), [before screenshot](./benchmarks/requests-assistant-before.png).

The synchronous workflow encoded every missing repository chunk before inference, did not check its investigation deadline during that work, and repeated retrieval for explanation. It then depended on a long proxy request. The frontend expected every error to be JSON and displayed answers only inside raw trace details. Thus cold retrieval could outlast the proxy, with no usable progress or visible answer.

## Corrections

- Owned start/status/cancel endpoints use a bounded local investigation worker. The browser receives a task promptly and polls short requests instead of holding the proxy open for inference.
- Semantic retrieval indexes all source lexically, then reranks **at most 12 chunks** with actual CodeBERT/FAISS. The answer reuses that evidence. This is a bounded lexical shortlist, not full-repository semantic recall.
- An overall deadline covers analysis, retrieval, planning and explanation. Cancellation checks run between embedding batches; an active Ollama socket is closed on cancellation/deadline. Actual stage, retrieval and inference timings are logged.
- Source Assistant has a visible AI-answer panel, loading animation, elapsed time, stage progress, cancellation, time-limit choices and understandable failure messages. Entire repository is the default scope; function selection is optional. Answers persist when switching workspace tabs.
- Checkbox alignment uses a compact inline layout within the existing theme.
- Sparse graphs explain missing callers, outgoing calls and static limitations. No artificial dependency edges or risk probabilities are invented.
- Connected tests and unlinked tests are separated. Unlinked tests are collapsed by file and both lists paginate in groups of 20. Exported reports retain all tests.
- The UI explains that static ranking is intentional: saved ML/GNN checkpoints are small benchmark evaluation artifacts, not validated/promoted models for Requests or other imported repositories.
- Call coverage separates resolved internal calls, external libraries, built-ins, unresolved known-local targets and unknown/dynamic targets. Unknown receivers are not asserted to be missing internal dependencies.
- Non-JSON/network failures now produce readable errors. Existing long Fix Studio operations retain an appropriate request budget; Source Assistant uses its own short polling requests and investigation deadline.

## Actual validation

| Check | Result |
| --- | --- |
| Complete Python suite, all optional runtime flags enabled | **103 passed, 0 failed, 0 errors, 0 skipped** |
| Focused final workflow/deadline/cancellation contracts | **9 passed** |
| Production platform browser suite | **3 passed**, including accessibility, responsive layouts, demo and authenticated workflow |
| Real Requests workspace acceptance | **9 checks passed** |
| Fresh-cache Requests browser investigation | **Passed**; actual cited Ollama answer and completed model-selected action in **81.155 seconds** |
| Requests warm-cache measured investigation | Actual cited answer and completed agent in **99.570 seconds** |
| Public tqdm final workspace retest | **7 checks passed**; actual answer in 63.319 seconds and a real, unverified Fix Studio candidate |
| TypeScript, editor diagnostics and production build | Passed |

[Full suite](./benchmarks/workspace-complete-suite.json), [platform browser JUnit](./benchmarks/workspace-platform-browser.xml), [Requests workspace checks](./benchmarks/workspace-browser-validation.json), [fresh-cache browser checks](./benchmarks/requests-cold-browser.json), [fresh-cache provenance and 12 stored vectors](./benchmarks/assistant-cold-cache-state.json), [actual cold-cache answer](./benchmarks/requests-assistant-after.json), [cold runtime stages/inference logs](./benchmarks/assistant-cold-runtime.log), [warm answer](./benchmarks/requests-assistant-warm.json), [public repository workspace checks](./benchmarks/public-repository-workspace.json).

The Requests checks cover ZIP import, real repository-wide inference, checkbox geometry, progress, real cancellation and timeout, sparse analysis, pagination, export, source viewing, saved history, Regression Lab, actual GitHub branch/commit lookup and v2.32.3 import/comparison, preferences, mobile layout, persistence and sign-out. No AI response was mocked. Explicit transport/control stubs in unit tests are not used as AI acceptance evidence.

The cold test used a new vector-store file that did not exist before startup. It encoded 12 source chunks from scratch, used real local CodeBERT and Ollama, and completed with citations. Timings are individual measurements on this CPU host, not a latency guarantee. Earlier failed/intermediate runs are retained separately.

## Remaining limits and release gates

- Generated prose remains unverified. A measured public tqdm answer included an unsupported list-conversion detail. Citations prove that supplied locations were cited, not that every explanation is correct. General repair accuracy and model promotion remain unproven.
- The final guided Fix Studio request returned HTTP 201 with 125 real generated tokens, but its candidate incorrectly removed enumeration and remains unverified. The published tqdm revision pair changes selected tests. The UI correctly refuses to certify it under that inventory; no successful public-repository repair is claimed. Earlier independently verified reference-fix evidence remains separate from model output.
- Native embedding/parser work is cooperatively checked, not forcibly preempted. Cancellation closes upstream inference, but native work may take time to return. No hostile multi-tenant or hard parser-deadline certification follows.
- Investigation tasks are bounded, in-process and temporary; they do not survive server restart or coordinate multiple workers.
- Deployment-host image/OS review, TLS, strict CSP, sustained load, durable workers, retention and external disaster recovery remain open. Historical Python 3.8 benchmark infrastructure is not a production worker.

[Production review](./production-readiness.md), [checklist](../IMPLEMENTATION.md), [verification/startup commands](./verification.md). Local application startup remains the existing local-integration FastAPI command plus the Next.js standalone launcher. Publication/deployment still requires explicit user approval.



Final local service check: frontend and proxied/direct API health/readiness return HTTP 200; Docker 29.1.3, Redis PONG, Ollama models and PostgreSQL service are available. The existing SQLite application configuration is preserved. [Service evidence](./benchmarks/workspace-final-services.json). Open http://127.0.0.1:3000.

