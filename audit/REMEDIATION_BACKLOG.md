# CORA Remediation Backlog

No production code was changed during this audit. Owners and deadlines below are recommended release controls.

| Priority | ID | Remediation | Owner | Target | Exit evidence |
|---|---|---|---|---|---|
| P0 | R-001 | Replace monetary `Float` fields/calculations with fixed precision `Decimal`/SQL `Numeric`; define USD rounding | Billing/backend | Before any pilot data | Migration tests on SQLite/PostgreSQL; fractional-cent, duplicate, retry/escalation/shadow reconciliation |
| P0 | R-002 | Add tenant-scoped tamper-evident audit chain/signature and immutable external checkpoint | Security/platform | Before any pilot | Alter/delete/reorder/cross-tenant negative tests and verifier command |
| P0 | R-003 | Enforce `auto_delete_days` across retained data with legal-hold-aware lifecycle and attestations | Privacy/platform | Before any pilot | Clock-controlled deletion, retry, hold, and tenant-isolation tests |
| P0 | R-004 | Require verified PostgreSQL TLS in production and document certificate rotation | Platform/security | Before production network | TLS-positive, invalid-CA, hostname mismatch, and plaintext-denied tests |
| P1 | R-005 | Fix frontend container health probe/listener compatibility | Frontend/platform | 2 days | `docker compose ... up --wait` exits 0 repeatedly |
| P1 | R-006 | Make backup/restore executable from documented operator/runtime environment; run coordinated DB/object restore drill | SRE | 1 week | Real dump, restore to fresh stack, integrity checks, measured RPO/RTO |
| P1 | R-007 | Meet or revise the 500 ms mock SLO after profiling; add stable load gate | Performance/backend | 1 week | Three 50x5 runs under threshold with raw reports |
| P1 | R-008 | Replace Azure demo script with production-equivalent secure topology | Cloud/platform | 2 weeks | Dry-run/template validation and isolated clean deployment with auth/TLS/storage/readiness/resources |
| P1 | R-009 | Add MCP credential forwarding and real stdio lifecycle/auth/cancellation tests | Protocol/backend | 1 week | Valid/missing/revoked/wrong-scope tests against authenticated API |
| P1 | R-010 | Integrate or relabel B1-B5; add explicit opt-in settings, engine registration, readiness, and E2E failure tests | Architecture | Before claiming Phase B | One enabled adapter at a time; missing/timeout/egress/quality tests through public API |
| P1 | R-011 | Remove Playwright parallel shared-state/timing flake | QA/frontend | 3 days | Five consecutive full no-retry runs, no failures, skips justified |
| P1 | R-012 | Persist immutable experiment dataset/prompt/policy/model/version provenance and stress assignment idempotency | Experimentation | 1 week | Concurrent same-key test and complete provenance schema assertions |
| P1 | R-013 | Implement actual learned-policy lifecycle or rename D5 scope to governed static strategy promotion | ML/platform | Before learned-routing claim | Versioned train/validation/holdout, calibration, canary, approval, hard-constraint and rollback evidence |
| P2 | R-014 | Add CI Python CVE, SAST, secret, SBOM/license, and container image scans | Security/release | 1 week | Zero untriaged Critical/High issues; signed retained artifacts |
| P2 | R-015 | Define SDK retry/backoff semantics and cancellation during retry | SDK | Next SDK minor | Deterministic sync/async/TS retry tests and docs |
| P2 | R-016 | Add TypeScript packed-install and browser consumer tests; add OpenAPI drift check for both SDKs | SDK/QA | Next SDK minor | Clean tarball install, Playwright browser import, schema-diff gate |
| P2 | R-017 | Add webhook receiver contract fixtures, replay window guidance, bounded queue retention, and metrics | Platform | Before webhook pilot | Invalid/duplicate/out-of-order signature fixture tests and queue SLOs |
| P2 | R-018 | Add graceful shutdown, restart-in-flight, provider outage, DB outage, disk/key failure, queue backpressure, and alert tests | SRE/QA | Before production | Chaos reports with no silent loss/double billing and verified alerts |
| P2 | R-019 | Pin immutable image releases and create baseline Git commit/tag plus CI provenance | Release engineering | Immediate | Clean status, signed tag/build attestations, traceable command artifacts |
| P2 | R-020 | Execute reviewed Headroom worker and any selected adapters against frozen corpus; capture versions/licenses/SBOM | Benchmark/legal | Before comparison claim | Isolated deterministic report with explicit third-party provenance |

## Release Sequence

1. R-001 through R-004.
2. R-005 through R-013.
3. R-014 through R-020.
4. Full clean re-audit with no blocked required validation.

A limited local mock demo can continue during remediation with simulated-data labels and no production/security/billing claims.