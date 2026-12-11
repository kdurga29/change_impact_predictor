# CodePulse

CodePulse analyzes how source changes propagate through functions, dependencies, and tests. It supports repository snapshots, impact analysis, evidence-backed source retrieval, candidate patches, and isolated verification when an attested runner is provisioned.

## Architecture

- **Frontend:** Next.js 16 App Router, React 19, TypeScript, Three.js/React Three Fiber, Zustand.
- **Backend:** FastAPI, SQLAlchemy, SQLite for local development, PostgreSQL for production.
- **Authentication:** Kinde OIDC. The browser never supplies the backend identity; the Next.js server proxy injects the Kinde access token and FastAPI validates issuer, JWKS signature, RS256, audience, expiry, and subject.
- **Analysis:** deterministic Python/TypeScript dependency analysis, optional local CodeBERT/FAISS retrieval and Ollama inference, optional Redis workers, and an attested Docker runner for generated-test execution.
- **Repository integration:** public GitHub import is separate from authentication and treats imported source as data.

## Run locally

Use the existing project virtual environment and install dependencies once:

```powershell
.venv/Scripts/python.exe -m pip install -r requirements.txt
npm.cmd ci
```

Copy [.env.example](.env.example) to an ignored local environment file and provision Kinde values. The local Kinde application must allow:

- Callback: `http://127.0.0.1:3000/api/auth/kinde_callback`
- Post-login redirect: `http://127.0.0.1:3000/workspace`
- Post-logout redirect: `http://127.0.0.1:3000/login`
- API audience: `codepulse-api`
- Provider connection IDs: set `KINDE_GOOGLE_CONNECTION_ID`, `KINDE_GITHUB_CONNECTION_ID`, and `KINDE_MICROSOFT_CONNECTION_ID` from Kinde's configured connection tiles. These IDs are not secrets and are only used to bypass Kinde's provider-selection screen.

Start development:

```powershell
npm.cmd run app:dev
```

Open <http://127.0.0.1:3000>. The default local API uses SQLite and retrieval-only analysis; it does not execute imported source or load AI models. For a production-style local build:

```powershell
$env:CODEPULSE_NODE_MAX_OLD_SPACE_SIZE='4096'
npm.cmd run build
npm.cmd run app
```

Use `npm.cmd run app:check` to check an already-running API, readiness, and frontend proxy. PostgreSQL, Redis, Ollama, and Docker execution require separately provisioned local services and are not started implicitly by this documentation.

The default profile is the supported lightweight non-AI start. For the laptop-friendly on-demand AI profile:

```powershell
npm.cmd run app:light-ai
```

Run `npm.cmd run build` before the first launch. This starts FastAPI with SQLite and the standalone production Next.js frontend (no HMR), without a Redis worker, PostgreSQL, Docker or model weights loaded. It has a startup gate of **768 MiB free RAM and 2048 MiB commit headroom**. The first semantic retrieval loads the existing CodeBERT snapshot and FAISS index on demand; the transformer is released after that retrieval. The first explanation/agentic/patch request starts the provisioned loopback Ollama service only then and loads the configured Qwen model. A process-wide lock serializes CodeBERT and Qwen across the API, worker and MCP processes. Model quality settings remain unchanged (CodeBERT architecture/pooling, Qwen 4096 context); the light profile reduces CodeBERT batch size/native threads and Ollama threads, not model precision or retrieval scope. Qwen unloads after 10 idle seconds; an Ollama/WSL service started by this profile is stopped after 5 idle minutes.

Each weight load has a separate fail-closed gate: CodeBERT needs **1024 MiB free RAM / 2048 MiB commit headroom**; Qwen needs **1536 MiB / 3072 MiB**. Insufficient memory returns a bounded unavailable/fallback state without attempting the load. Capability checks do not start services or load models. MCP initializes only FAISS's native library; GNN and other native components remain request-driven. Docker-backed execution and the durable Redis worker are not enabled in light-AI; they remain in full-AI.

On an existing WSL installation, update the provisioned units once so Ubuntu does not start Ollama, Docker, and Redis on every guest boot. The script disables automatic startup but does not stop already-running services:

```powershell
wsl.exe -d Ubuntu -- bash -lc "cd /mnt/c/Users/dmbbs/Downloads/CodePulse && sudo bash scripts/configure-local-services.sh"
```

The full integration profile remains available for PostgreSQL, Redis, Ollama, Docker execution and the durable worker. Use it only when at least **1024 MiB free physical RAM** and **3072 MiB commit headroom** are available and the sandbox attestation is current:

To run the provisioned PostgreSQL + Redis + Ollama + Docker integration profile (WSL keepalive is managed by the app supervisor), use this only when at least **1024 MiB free physical RAM** and **3072 MiB commit headroom** are available and the sandbox attestation is current:

```powershell
npm.cmd run app:full-ai
```

The supervisor starts/reuses the prepared PostgreSQL cluster, starts only required WSL services that were not already active, and stops only services it started when the app exits. It refuses startup when the resource threshold or sandbox attestation is not met. Current service status and release blockers are in [FINAL_REPORT.md](FINAL_REPORT.md) and the [latest bounded service probe](docs/benchmarks/completion-services.json).

## Authentication and manual Kinde configuration

Google, Microsoft, GitHub, and email sign-in are provider configuration within Kinde. In **Settings -> Environment -> Authentication**, add/configure each connection, copy its **Connection ID**, and enable it for the CodePulse application under **Application -> View details -> Authentication**. For Google create a Google OAuth web client and enter its client ID/secret in Kinde; for Microsoft create an Entra app registration and client secret, then enter its client ID/secret/tenant in Kinde; for GitHub create the OAuth/connected-app credentials requested by Kinde and enter them in Kinde. Use the redirect URI displayed by Kinde for each provider. Configure email OTP/passwordless according to the tenant policy; the CodePulse email form passes `login_hint` to Kinde and does not handle credentials locally. Register HTTPS production URLs separately because `localhost` and `127.0.0.1` differ. In Kinde's API/audience configuration create/select `codepulse-api` and ensure tokens request it. CodePulse does not store provider secrets and does not use GitHub OAuth for repository imports.

After dashboard setup, save a real headed browser state for Playwright:

```powershell
$env:CODEPULSE_KINDE_STORAGE_STATE="$pwd\\.codepulse\\kinde-state.json"
npx.cmd playwright test tests/e2e/kinde-auth.setup.ts --headed --project=chromium
npm.cmd run test:e2e
```

See the official [Kinde callback URL](https://docs.kinde.com/get-started/connect/callback-urls/), [social sign-in](https://docs.kinde.com/authenticate/social-sign-in/add-social-sign-in/), and [GitHub connected app](https://docs.kinde.com/integrate/connected-apps/github-connected-app/) guides.

For production, register HTTPS callback/logout/origin URLs, provision `KINDE_*` variables through a secret manager, and set the exact `KINDE_AUDIENCE`. The access token must contain `sub`, `iss`, `aud`, `exp`, and a verified `email` claim for email-based ownership linking. These dashboard and secret-manager actions require operator access and cannot be completed from this repository.

## Verification

Run the local checks with the configured environments:

```powershell
npm.cmd run typecheck
$env:CODEPULSE_NODE_MAX_OLD_SPACE_SIZE='4096'; npm.cmd run build
.venv/Scripts/python.exe -m pytest -q
npm.cmd run test:e2e
```

The current measured results and release decision are in [FINAL_REPORT.md](FINAL_REPORT.md). Authenticated workspace tests require the operator-created Kinde storage state and are skipped when it is absent. To use an already-running CodePulse API/frontend without starting another Next dev server, run `$env:CODEPULSE_E2E_EXISTING='1'; npm.cmd run test:e2e`.

Latest continuation validation (2026-12-10): Python **136 passed, 17 skipped**; TypeScript/build passed; existing-server Playwright **4 passed, 4 skipped**; npm and Python audits found no known vulnerabilities. WSL mirrored networking now provides Windows `127.0.0.1` access to loopback-only Redis with the WSL/Windows firewalls enabled. PostgreSQL migrations 1–4 and the actual restricted-role workspace API flow pass. Redis/PostgreSQL worker and restart recovery passed **8/8** after capping spawned worker BLAS pools; the longest isolated Redis restart test took 164.863s. Ollama models and Docker security capabilities are present, but fresh inference/container execution was held back because physical RAM remains below 1 GiB. Real Kinde provider sign-in and authenticated Playwright still require dashboard configuration and a legitimate browser session; see [FINAL_REPORT.md](FINAL_REPORT.md).

The separate provider controls are enabled only when the corresponding Kinde connection IDs are configured. Their existence in the Kinde tenant is not confirmed until an interactive provider login succeeds. The protected workspace surfaces FastAPI authentication failures with safe reauthentication guidance; automated authenticated browser acceptance remains operator-controlled.

The controlled mutation benchmark is a small trusted fixture and is not real-world accuracy certification. Static analysis has known limits for reflection, dynamic imports, monkeypatching, inheritance dispatch, and ambiguous calls. AI-generated explanations and patches remain experimental until source evidence and unchanged-test verification pass.

## Documentation

- [Final release report](FINAL_REPORT.md)
- [Project handover](PROJECT_HANDOVER.md)
- [Architecture](docs/architecture.md)
- [Security assessment](docs/security.md)
- [Deployment guidance](docs/deployment.md)
- [Models and benchmarks](docs/models-and-benchmarks.md)
- [Verification log](docs/verification.md)
- [Environment template](.env.example)

## Security and data handling

Never commit `.env`, `.env.local`, access tokens, cookies, provider secrets, database files, model weights, or generated reports containing credentials. The repository `.gitignore` excludes these classes of files. Imported source is bounded and parsed without host execution; generated patch verification is disabled unless the configured Docker attestation is current and the runner image is pinned.

## Current AI runtime limitations

- AI inference, semantic retrieval, and Docker-backed patch verification are optional and local; they require separately provisioned Ollama/CodeBERT/FAISS assets and sufficient memory.
- The light-AI profile defers model loading and fails closed below its documented memory thresholds. Current validation verified model/service availability but did not freshly certify inference or sandbox execution under low-memory conditions.
- Explanations and generated patches are experimental. They must be checked against retrieved source evidence and unchanged-test results; static analysis does not fully model reflection, dynamic imports, monkeypatching, inheritance dispatch, or ambiguous calls.
- Real Kinde sign-in, production HTTPS/secret management, sustained-load recovery, and hostile-execution acceptance remain operator/deployment gates.
