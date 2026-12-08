# Security assessment

Status: focused local runtime acceptance passes. Public production approval is **not established**.

Latest measured review, December 6: [production readiness](./production-readiness.md). Six formerly skipped live Redis/Ollama/Docker cases and 58 security/configuration contracts pass, with refreshed modern-runner containment. Filelock was updated from 4.2.4 to 4.3.0 after 30 dependency advisories; locking, compatibility and actual semantic loading pass afterward. Fresh auditable Python and npm-production findings are zero, with explicit custom CPU-wheel/native/OS coverage gaps. This is not a fresh full-suite or deployment-browser certification. Controlled-fixture repair success does not supersede historical public tqdm failures. [Current evidence and retained failures](./implementation-report.md).

## Implemented controls

Source dictionaries use relative paths, extension allowlists and UTF-8 text. ZIP imports are parsed in memory, with 12 MB compressed, 20 MB source, 500 KB per file, 2,000 source files and 8,000 entry limits. Every HTTP body is bounded at 24 MB before JSON decoding. Non-source files are not retained. Absolute paths, Windows drive/stream syntax, traversal, backslashes, source symlinks and duplicate archive source names are rejected. Nothing is extracted into original repositories.

GitHub import uses exact HTTPS hosts, bounded reads and timeouts, validated owner/repository/revision components, and rejects redirects. No URL supplies an arbitrary network host. Local inference uses the fixed loopback Ollama endpoint. Model provisioning is an operator action; embedding requests never enable remote code or download weights.

Accounts use salted scrypt hashes. Session tokens have 256 bits of randomness, only SHA-256 token digests are stored, and sessions expire after 24 hours. Cookies are HttpOnly and SameSite Strict; production cookies require HTTPS. JSON requests and an explicit origin allowlist protect state-changing browser requests. Account/project endpoints authorize every record. Production also requires authentication for legacy import/analysis/source endpoints. The standalone demonstration contains no private source.

Production requires PostgreSQL, Redis and explicit origins. Redis rate limiting fails closed if unavailable. Development uses bounded in-process buckets. Passwords, tokens, source and model prompts are not request-log fields. Request IDs correlate structured access records. Source is rendered as React text, without HTML injection. There is no model-to-shell interface. Model explanations and candidate patches are always unverified unless a separate verification result exists.

## Execution gate

Authenticated verification requires candidate approval and a current local attestation bound to sandbox-policy hash, daemon ID and immutable image ID. A flag alone cannot enable execution. Actual baseline/changed/corrected runs must have identical nonempty unchanged-test inventories, a passing baseline, a reproduced regression and passing corrected tests. Tests/conftest files cannot be patched. Outcomes and model provenance are persisted.

The WSL Linux daemon uses user namespace remapping and seccomp. Containers run UID 65532, no network, read-only source/root, all capabilities dropped, no-new-privileges, bounded private scratch and CPU/RAM/process/file/output/time limits, without a Docker socket. The trusted runner imports before repository code; reports transfer through bounded attached output, not writable host mounts. Defused XML merges distinct setup/call/teardown phases conservatively. Both images passed actual probes including OOM enforcement, timeouts and cleanup. [Probe evidence](./benchmarks/sandbox-modern-runtime.json).

These probes are not an exhaustive kernel-escape audit or hostile multi-tenant certification. Repository tests can forge their own outcomes. Verification establishes only selected tests in the recorded environment. Downloaded repository code never runs directly on the host.

## Outstanding production gates

1. Test deployment-host Compose, external backup retention and disaster recovery. A real local PostgreSQL application-data dump/restore passed in a temporary cluster; local Redis/worker checks do not certify Redis-daemon persistent-volume recovery. No deployment or remote CI is certified.
2. Perform dedicated-worker kernel/runtime and adversarial isolation review. Current probes use user namespace remapping, not a claim of a rootless daemon. Keep public application workers away from privileged Docker control.
3. Complete PostgreSQL multi-worker and real Redis-daemon restart/failure acceptance. Durable SQL-backed dispatch, fenced leases, supervised process deadlines and cancellation exist; local Redis/isolated-SQLite fault checks pass. The in-process development fallback is not equivalent durability evidence.
4. Add account recovery, email verification, session management/revocation UI, abuse monitoring, user storage quotas and retention automation. Evaluate a stronger password KDF cost for deployment hardware.
5. Review reverse-proxy trust and rate limits under real traffic. The API currently limits the actual connecting peer; do not trust arbitrary forwarded headers. A frontend proxy means that peer-wide limits are shared by users.
6. Verify the existing nonced production CSP and proxy/secret policy on the deployment host. Local nonce rotation and inline-injection rejection have prior browser evidence; they do not certify a future TLS/reverse-proxy deployment.
7. Audit deployment-image OS/runtime contents and perform a threat-model review. Fresh npm/Python advisory checks and updated optional dependencies are recorded in the readiness review; they do not certify binaries, kernels or the application as a whole.

Prompt text can still manipulate a local model's prose. The control boundary is that model output cannot execute tools or modify originals; citations and reasoning require human review. Test outcomes supplied by an imported repository can themselves be dishonest. A successful sandboxed pytest run would demonstrate that selected tests passed under that environment, not that a patch is universally correct.
