# CORA Security Findings

## Verdict

**Security sign-off: FAIL for production/customer data.** Core tenant isolation and crypto are promising, but unresolved P0 controls and blocked scans prevent approval.

## Findings

### CORA-SEC-001 - P0 - Monetary records use binary floating point

`backend/app/database.py` maps usage, quota, provider invoice amounts, and reconciliation totals to SQL `Float` and Python `float`. D4 requires safe decimal arithmetic and explicit currencies. Binary rounding can create reconciliation and charging errors.

**Remediation:** use fixed precision `Numeric` plus Python `Decimal`; define rounding at ingestion/export; migrate existing values; test fractional-cent sums, duplicate invoices, refunds, and currency rejection.

### CORA-SEC-002 - P0 - Audit records are not tamper-resistant

`AuditEventRecord.details_json` is normal mutable text. `RunStore.audit` inserts rows but stores no previous digest, event signature, immutable sequence, or external append-only checkpoint. Database write access can alter or remove history without detection.

**Remediation:** add tenant-scoped hash chaining or signatures backed by an external key, monotonic sequence, verification tooling, and immutable export/WORM storage. Test alteration, deletion, reordering, and cross-tenant verification.

### CORA-SEC-003 - P0 - Retention deadline is not enforced

`ProjectComplianceRecord.auto_delete_days` is persisted and returned, but no scheduled lifecycle deletes run inputs, responses, replay records, cache records, audit records, invoices, or queue payloads. `EncryptedReferenceStore.purge_expired` covers reference TTL only. Legal hold blocks a settings change but does not govern a deletion worker.

**Remediation:** implement transactional lifecycle jobs per data class, legal-hold exclusions, deletion attestations, retries, and tenant-scoped negative tests.

### CORA-SEC-004 - P0 - PostgreSQL transport TLS is absent

`compose.production.yaml` uses `postgresql+psycopg://...@postgres:5432/cora` without `sslmode`, CA verification, or client/server certificate settings. Object payloads are encrypted at application level, but database metadata, tokens, billing, and audit traffic are plaintext on the Compose network.

**Remediation:** require verified TLS for production profiles and document certificate rotation. Keep local non-TLS explicitly non-production.

### CORA-SEC-005 - P1 - MCP cannot authenticate to production API

`backend/app/mcp_server.py::_request` sends no `Authorization` or `X-API-Key`. Production Compose requires API authentication; therefore canonical MCP tools cannot reach the production API.

**Remediation:** accept a secret via process environment/secure client configuration, inject one auth scheme, redact errors, and test real stdio lifecycle with valid/missing/revoked/wrong-scope credentials.

### CORA-SEC-006 - P1 - Azure deployment omits production security posture

`deploy/deploy-azure.ps1` creates external ingress but does not set API authentication, PostgreSQL, encrypted object/key storage, webhook signing, OIDC, secret references, private networking, or resource constraints. In Azure mode, application startup should fail because live mode requires auth/bootstrap settings; in mock mode it publishes an unauthenticated external API.

**Remediation:** replace with a production topology using managed identities/secrets, PostgreSQL TLS, object/KMS adapters, private ingress where appropriate, readiness revisions, and policy validation.

### CORA-SEC-007 - P1 - Optional security-sensitive adapters are unreachable

LLMLingua, LiteLLM, TruLens, Semantic Router, and OTLP are constructed only as disabled registrations by `backend/app/adapters/__init__.py::optional_plugin_registrations`. No settings or engine startup path enables them. Unit safety controls therefore do not establish production integration.

**Remediation:** wire only explicitly approved adapters; retain exact provider/host allowlists; expose readiness and data-egress metadata; add end-to-end timeout/fallback tests.

### CORA-SEC-008 - P2 - Security scanning is incomplete

Available npm production audits report zero vulnerabilities. Python CVE, static code, dedicated secret, SBOM, and unauthenticated local container scans were unavailable. Docker Scout required authentication and returned no result.

**Remediation:** add pinned CI tools and artifacts for `pip-audit` or equivalent, SAST, secret scanning, SBOM, license inventory, and container scanning; triage false positives separately.

## Verified Controls

- ChaCha20-Poly1305 envelope encryption with HKDF tenant/project derivation and object-bound AAD.
- Fail-closed tamper, wrong-scope, TTL, and deletion tests for encrypted references.
- OIDC issuer/audience/signature/required claim validation, algorithm allowlist, and HS256 minimum key length.
- Known tenant/project lookup prevents arbitrary token scope creation.
- Atomic PostgreSQL rate reservation passed 12-thread capacity test.
- Webhook signing key minimum, delivery-time DNS resolution, private/reserved address rejection, redirects disabled, HMAC signatures, deterministic idempotency keys, leases, retry, and DLQ tests.
- Cache tenant/project/version scope and mandatory re-verification.
- Production app containers run non-root, read-only, no-new-privileges, with all Linux capabilities dropped.
- CORS origins are configurable and methods/headers are bounded.

## False Positives Rejected

- JWT tenant/project claims are checked against a known project; UUID-only syntax would not add isolation.
- Rate limit reservation uses a conditional atomic SQL update plus unique insert/retry; concurrency tests pass on SQLite and PostgreSQL.
- Webhook signing is optional only when delivery is disabled; enabled delivery requires a 32-byte key.
- Active learned-policy lookup filters status `ACTIVE`; paused/rolled-back policies are not returned.
- Policy evidence SHA-256 is verified before promotion, quality regression is rechecked, and cache behavior includes active policy ID.

## Tool Limitations

No claim of “zero Python/container vulnerabilities” is made. Regex search found only test fixture secrets, but regex is not a replacement for entropy/history scanning. The repository has no commit history, so historical-secret scanning is impossible.