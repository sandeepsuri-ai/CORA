# CORA Hackathon Security Report

## Verdict

**PASS for a local labeled hackathon demonstration. PARTIAL for production.**

## Closed P0 Controls

- **Money:** `backend/app/money.py`, SQL `Numeric(20,8)`, `Decimal`, finite-value checks, explicit USD quantum and rounding. Billing/invoice tests prove exact storage and reconciliation boundaries.
- **Audit integrity:** canonical SHA-256 event chain, per-scope sequence/head, legacy-unverified labels, tamper/delete/reorder tests, 64-event concurrency test, and read/append serialization.
- **Retention:** executable dry-run/apply hard-deletion job, legal hold, tenant/project scope, encrypted-object-first deletion, idempotency, and retained minimal billing/audit evidence.
- **Database transport:** production posture requires PostgreSQL `sslmode=verify-full` and matching CA file. Local ephemeral CA/server certificate drill passed.

## Additional Verified Controls

- MCP accepts either `CORA_API_KEY` or `CORA_BEARER_TOKEN`, rejects ambiguous configuration, forwards credentials, and redacts transport errors.
- OIDC issuer/audience/required claim validation, HS256 key minimum, and algorithm allowlist remain tested.
- PostgreSQL rate reservation remains atomic under concurrency.
- Webhook key length, HMAC, idempotency, delivery-time DNS checks, no redirects, leases, retries, and DLQ remain tested.
- Encrypted objects use ChaCha20-Poly1305 with scoped HKDF derivation and AAD; tamper/wrong-scope/TTL/deletion tests pass.
- Optional plugin settings reject unsafe hosts/endpoints; integrations remain default-off.
- Production app containers are non-root, read-only, no-new-privileges, and drop all capabilities.
- Nginx adds CSP, frame, content-type, referrer, permission, and HSTS headers.
- Regex review found only explicit test placeholders; no production-shaped secret was found. This is not a dedicated secret scan.

## Residual Risks

1. Audit chains are tamper-evident only relative to their local head; no externally signed/WORM anchor exists.
2. The retention executable must be scheduled and monitored by operators; the repository does not include a managed scheduler service.
3. Local SQLite and mock demo are intentionally unauthenticated; production posture requires authentication.
4. Optional external package code and live egress were not exercised.
5. No complete Python/container CVE, SAST, SBOM/license, or historical secret scan was obtained.
6. Azure production identity/network/KMS/database topology is not deployed or attested.
7. No chaos, key outage, disk-full, network partition, or in-flight termination campaign was run.

## False Positives Rejected

Earlier audit claims that JWT scope was unvalidated, rate limiting was non-atomic, webhook signing was optional when enabled, paused policies remained active, and cache policy versioning was absent were contradicted by controlling code and focused tests.

## Recommendation

Use the current build only for local hackathon demonstration or further isolated evaluation. Require external security scanning, immutable audit anchoring, managed scheduling, live identity/provider testing, and operational threat review before customer data.