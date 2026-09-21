# CORA Phase D Integration Evidence

**Date:** 2026-09-18  
**Scope:** D1 through D6  
**Status:** Verified

## Delivered

| Task | Result |
|---|---|
| D1 | Versioned AEAD encrypted references, local object backend, PostgreSQL, deletion/TTL/concurrency |
| D2 | Optional OIDC JWT, API-key RBAC, atomic request windows, residency policy, legal hold |
| D3 | Signed idempotent webhook deliveries, leases, bounded retry/DLQ, human review queue |
| D4 | Idempotent tenant-scoped provider invoice import and run reconciliation |
| D5 | Experiment-evidenced immutable routing policies, integrity digest, promotion/drift/rollback |
| D6 | Non-root/read-only containers, production Compose, autoscale parameters, probes, backup/restore, SLO runner |

## Final Verification

| Gate | Result |
|---|---|
| Backend collection | 328 tests |
| Backend local suite | 326 passed; 2 PostgreSQL-only skips; 0 failed |
| PostgreSQL-only suite | 2 passed separately, including concurrent rate reservation |
| Backend coverage | 90.73%; 7,073 statements, 656 missed |
| Python SDK | 9 passed; compileall clean |
| TypeScript SDK | 8 passed; production audit 0 vulnerabilities |
| Frontend | Build and Oxlint clean; production audit 0 vulnerabilities |
| Playwright | 23 passed; 11 intentional project skips; 0 failed |
| SQLite migrations | `0011_policy_evidence_integrity (head)` |
| PostgreSQL migrations | `0011_policy_evidence_integrity (head)` |
| Container builds | Backend and frontend images built successfully |
| Production runtime | Frontend 200; backend ready; authenticated run completed; encrypted storage true |
| Container posture | Application containers non-root, read-only root, `cap_drop: ALL` |
| SLO smoke | 20/20 completed; 0% errors; p95 413 ms against 1,000 ms gate |

The SLO and provider results above use deterministic local mock mode and are
simulated demo data, except wall-clock HTTP latency and container health, which are
locally measured. No live model provider was called. Imported provider invoices
remain distinct from CORA estimates. VS Code Copilot host-model usage is excluded.

## Security Review

Independent D2-D6 audits identified and drove fixes for OIDC key entropy, delivery-
time webhook DNS validation, required signing/encryption secrets, invoice run scope,
learned-policy evidence integrity, automatic drift pause, cache invalidation and
policy coupling, rollback assignment state, correct p95 calculation, readiness,
container security contexts, and backup/restore commands. The final closure audit
returned GO; its two pre-pilot findings were subsequently fixed.

## Operational Boundary

- The local encrypted object backend is production-oriented for private single-node
  deployment; managed KMS/blob adapters remain environment-specific integrations.
- OIDC uses configured static verification material; managed JWKS discovery and
  rotation remain operational extensions.
- PostgreSQL and encrypted object snapshots must be restored to a common timestamp.
- Public deployments still require platform firewalls, managed secrets, DNS/TLS,
  monitoring, and recurring chaos/restore exercises.