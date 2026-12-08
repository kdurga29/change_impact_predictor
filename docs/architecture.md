# Architecture and technical design

CodePulse is a modular monolith: a Next.js frontend and a FastAPI backend share one product repository. The analysis engine consumes bounded source dictionaries and never imports target modules. This keeps uploads separate from the trusted demonstration, which executes only the bundled arithmetic fixture.

```mermaid
flowchart LR
  UI[Next.js workspace] --> API[FastAPI / ownership and budgets]
  API --> DB[(PostgreSQL / SQLite development)]
  API --> RATE[(Redis production rate limits)]
  API --> IMPORT[GitHub archive / in-memory ZIP parser]
  API --> JOB[Bounded analysis executor]
  JOB --> AST[Python AST / JS and TS Tree-sitter]
  AST --> GRAPH[Call graph / impact / cycles]
  GRAPH --> DB
  API --> RETRIEVE[Syntax chunks / keyword / optional FAISS]
  RETRIEVE --> LOCAL[Optional local embeddings and Ollama]
  MCP[Stdio MCP client] --> CORE[Validated source-only tools]
  CORE --> AST
```

## Boundaries

- `codepulse_core/engine.py`: function indexing, import resolution, snapshot comparison, reverse reachability and NetworkX strongly connected components. Deleted functions retain historical edges conservatively.
- `codepulse_core/javascript.py`: explicit JS/TS functions, methods, arrow-function assignments and relative ES module imports. It does not claim complete language resolution or discover callback-style Jest tests.
- `codepulse/validation.py`: shared source/path/ZIP limits; no archive extraction. Unsupported non-source entries are ignored. Source symlinks, path traversal, encrypted source and duplicate entries are rejected.
- `codepulse/storage.py`: SQLAlchemy models and initial additive migration. PostgreSQL is required in production. SQLite is a development fallback. `schema_version` records the initial migration; later schema changes need explicit new migrations.
- `codepulse/security.py`: scrypt passwords, hashed opaque session identifiers, HttpOnly/SameSite cookies and Redis-backed production rate limiting. Credentials never enter model context.
- `codepulse/routes.py`: ownership-scoped project/snapshot/job/patch APIs. Cross-account requests return 404. Source is addressed by snapshot identifiers, never arbitrary host paths.
- `codepulse/jobs.py` and `codepulse/worker.py`: explicit in-process development fallback, or Redis-dispatched work with SQL-persisted payloads/results, fenced leases, reconciliation, bounded retries and supervised child processes. Production requires PostgreSQL, Redis and a healthy durable worker. Cancellation prevents late result publication; indexing/worker children have process deadlines and Windows memory containment. SQL/process contracts pass, while live Redis crash/restart/recovery acceptance remains open. See the current delivery report for measured limits.
- `codepulse/retrieval.py`: syntax-aware function chunks with line references and bounded content-addressed embedding cache. Optional local Sentence Transformers and FAISS provide semantic retrieval; keyword ranking is the explicit fallback. Numerical vectors persist in a bounded SQLite store keyed by model-artifact and chunk digests; the FAISS search index is rebuilt from the requested source. Tenant-specific persistent FAISS indexes are not implemented. Treat derived vectors as sensitive data; project deletion currently does not purge the shared embedding cache.
- `codepulse/workflow.py`: bounded four-step analysis/retrieval/recommendation/explanation trace. It is a controlled investigation workflow, not a general autonomous shell agent. The default workflow keeps four steps. An opt-in agentic mode permits a local model to select up to four allowlisted read-only source/dependency/test actions; the full plan is validated before actions. No model can invoke shell commands or arbitrary host filesystem tools.
- `codepulse/local_model.py`: local Ollama candidate generation with structured output validation and Python syntax parsing. Model responses remain unverified hypotheses. The user separately approves or rejects candidates; approval never writes to original repositories.
- `codepulse/mcp_server.py`: official stdio MCP with eight read-only tools, validated source inputs and actual semantic persistence checks. It does not load user sessions or serve private saved projects to arbitrary clients.
- `codepulse/sandbox.py`: pinned-image Docker runner gated by a fresh policy/daemon/image-bound attestation. Both images passed refreshed Linux containment probes after WSL recovery. The authenticated verifier requires candidate approval and unchanged selected tests across baseline/changed/corrected snapshots; actual API and AI-browser acceptance pass. See the delivery report. Probes do not certify hostile multi-tenant public execution.

## Storage and lifecycle

Users own projects; projects own immutable source snapshots, analysis jobs and candidate patches. Foreign keys cascade live-record deletion. Projects are limited to 20 per account and snapshots to 20 per project. Analysis history currently returns the latest 100 jobs; automated job/patch expiry and account deletion are not implemented. Operators must set storage quotas, backup retention and secure media disposal. Database deletion is not a claim of cryptographic erasure from backups.

## UI and graph

The React frontend uses TypeScript, Tailwind, a shadcn-compatible Radix button, Zustand preferences, GSAP pointer response and Motion. Three.js/React Three Fiber/Drei are dynamically loaded for actual analysis graphs. Node position is a deterministic function of graph distance, and edges come exclusively from resolved calls. Filtering/searching changes the visible subgraph; rendering is capped at 120 nodes. The dependency list includes every matching affected node and provides keyboard-accessible source selection. Graph animation respects reduced-motion preferences. The landing illustration is a labeled preview of the built-in checkout fixture.

## Limits that matter

Python dynamic imports, monkeypatches, reflection, inheritance dispatch, fixture injection, module-level side effects and ambiguous instance calls can be unresolved. Static reachability does not prove failure, and an unlinked test may fail. Module-level edits appear in file changes even if no function body changes. JS/TS support is intentionally narrower. Scores are not calibrated probabilities. No deployment should claim a trained production GNN or secure public execution based on the included code alone.
