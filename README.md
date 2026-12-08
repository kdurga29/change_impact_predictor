# CodePulse

See how a code change travels through functions, dependencies and tests. Import source, compare snapshots, explore impact and review candidate corrections in one workspace.

The primary interface uses Next.js, React, TypeScript, Tailwind, Zustand and Three.js. FastAPI provides persistent projects, authenticated access, background analysis and source intelligence. Imported repositories use an explicit static baseline; optional local AI never changes original repositories.

## Run locally

Run these commands from the existing CodePulse directory. The backend import is `codepulse.api:app`; the obsolete `web_api` module does not exist. Use the project's Python environment.

```powershell
# First-time dependencies, only if missing:
.venv/Scripts/python.exe -m pip install -r requirements.txt
npm.cmd ci

# Build once, then launch the API and production frontend together:
npm.cmd run build
npm.cmd run app
```

Open http://127.0.0.1:3000. The API binds to http://127.0.0.1:8000 and the frontend proxies /api to it. The default development API uses SQLite and source retrieval; it does not load AI models or execute uploaded code.

On this machine, `npm.cmd run app -- --postgres` also starts or reuses the already-prepared project PostgreSQL cluster, preserving its data and restricted runtime role. It does not provision database accounts. `npm.cmd run app:dev` uses Next.js development mode instead of a production build. Use `npm.cmd run app:check` to check API readiness and frontend connectivity. Stop the owning startup terminal before switching profiles. A second startup invocation refuses to launch duplicate servers.

The supervisor stops only the API/frontend processes it started when you press Ctrl+C. The shared project database stays running. Keep builds, browser tests and model tests sequential on this 6 GiB host. Builds use one worker and a 1024 MiB Node heap limit.

Optional local AI, Redis workers and approved Docker execution use `npm.cmd run app -- --postgres --integrations` after WSL/services and the sandbox attestation are healthy. This option checks Windows memory headroom before loading the local profile. Current service limitations and actual evidence are in the [delivery report](docs/implementation-report.md).

Separate terminal commands remain supported:

```powershell
# Backend from the project root:
.venv/Scripts/python.exe run.py
# Equivalent ASGI entry point:
.venv/Scripts/python.exe -m uvicorn codepulse.api:app --host 127.0.0.1 --port 8000
# Frontend in another terminal:
npm.cmd run dev
```

## Verification and measured results

**Final runtime validation — December 6:** all six formerly skipped live Redis/Ollama/Docker cases now pass sequentially, with no failures/errors/skips. The configured 1.5B model completed real agentic investigation and approved, Docker-verified controlled-fixture repair. Fifty-eight security/configuration contracts pass. Filelock was updated to 4.3.0 after advisory findings; compatibility, locking and real CodeBERT/FAISS passed afterward. Auditable Python and npm-production findings are zero, with an explicit custom torch CPU-wheel coverage gap. Frontend source is unchanged. This is an experimental source-release candidate, not concurrent-load/public-production certification or permission to publish. See the [current report](docs/implementation-report.md), [security/deployment limits](docs/production-readiness.md) and [sequential runtime reproduction](docs/verification.md#final-live-runtime-validation--2026-12-06). Earlier full-suite and service results below remain historical.

Run `python -m pytest -q` with the configured virtual environment, `npm run typecheck`, `npm run build` and `npm run test:e2e`. Install Chromium once with `npx playwright install chromium`. See the [verification log](docs/verification.md) for actual results and remaining unverified integrations.

The controlled mutation experiment has 90 observations. Held-out learned average precision is 0.5222 versus 0.6063 for the static baseline; both recover all observed failing fixture tests at a half-test budget. This is a small trusted fixture, not real-world evidence of predictive quality.

The [same-archive Requests audit](docs/benchmarks/requests-audit.json) records 36 files, 667 functions, 776 edges and 1,532 unresolved calls, improving on the original 209 edges / 2,181 unresolved. It does not execute Requests or supply regression labels.

Actual Docker-only BugsInPy replay produced eight usable paired graphs and 191 function observations. GraphSAGE/GAT/GCN trained for 80 epochs and were compared with conventional ML and static analysis on identical held-out data. The held-out set contains only 15 observations and one failure; no general superiority is claimed. Genuine CodeBERT/FAISS retrieval, Ollama CPU inference, Redis, PostgreSQL and model-generated controlled-fixture patch verification have actual runtime evidence. Public-repository repair failures and current runtime limitations are retained in [engineering validation](docs/engineering-validation.md).

After local services and attestation are healthy, `.venv/Scripts/python.exe run.py --local-integrations` enables the installed free local profile. See [model/runtime setup](docs/models-and-benchmarks.md). The existing server is not restarted automatically.

The [expanded measured comparison](docs/benchmarks/training-seed-comparison.json) covers six train/validation/test repository assignments and three predeclared training seeds, including 54 actual 80-epoch GNN fits. It reuses the same 191 observations and establishes no statistical superiority; no training experiments were repeated after recovery. The [current delivery report](docs/implementation-report.md) records **103 passing Python tests, zero failures/skips, three passing platform browser scenarios, nine real Requests checks, seven public tqdm checks and a successful cold-cache AI investigation**. Ubuntu, Docker, Redis and Ollama are recovered. The published tqdm reference fix passes unchanged Docker tests, while both fresh model-generated repairs failed. [Production-readiness checks](docs/production-readiness.md) include fresh audits, configuration-only Compose validation and an actual PostgreSQL restore; deployment-host gates remain open.

## Documentation

- [Implementation checklist](IMPLEMENTATION.md) and [delivery report](docs/implementation-report.md)
- [Architecture and technical design](docs/architecture.md)
- [Setup, services, hardware and deployment](docs/deployment.md)
- [Models, dataset preparation and benchmarks](docs/models-and-benchmarks.md)
- [Security assessment and deployment gates](docs/security.md)
- [MCP server and client verification](docs/mcp.md)
- [Contributing](CONTRIBUTING.md) and [MIT license](LICENSE)
- [Environment template](.env.example)

PostgreSQL and Redis are required for production; local development can use SQLite. Docker Compose, migration and CI configurations are included. Optional Sentence Transformers/FAISS, Ollama and PyTorch Geometric integrations require separately provisioned dependencies, weights and evaluation data. Core analysis works without paid AI services.

**Historical December 3 release status: blocked.** The latest full optional suite is **110 passed, 6 failed, 2 errors, 0 skipped**; real Redis/Ollama/Docker checks fail while Ubuntu is unresponsive. PostgreSQL migration/restricted-role/encrypted local restore pass, as do three platform browser scenarios and five actual Requests/PostgreSQL checks with explicit retrieval-only results. AI answers now use validated source quotations; repairs remain experimental with mandatory unchanged-test verification. Durable-worker code and SQL/OS contracts exist, but live Redis fault acceptance remains open. See the [current delivery report](docs/implementation-report.md) and [current checklist](IMPLEMENTATION.md); earlier counts above are historical.

This upgrade is not a certification of public production readiness. Deployment-host security/recovery/load, live durable-worker acceptance and reliable real-world model repair remain open gates. Nothing has been published or deployed. The supplied workspace has no Git metadata or canonical GitHub remote; publication requires explicit approval.

