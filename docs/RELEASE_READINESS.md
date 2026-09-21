# Release Readiness

Evidence date: 2026-09-21

## Decision

**Hackathon demo: READY WITH LIMITATIONS.**

**Local production-posture deployment: READY.**

**Customer pilot or production release: PENDING EXTERNAL APPROVAL AND EVIDENCE.**

This is not a 100% readiness claim. The initial audit scored hackathon 82/100, production 34/100, and startup customer-pilot 41/100, with the verdict `NOT RELEASE READY`. Subsequent P0 remediation and final execution evidence close important defects but do not provide live economics, independent quality evidence, or comprehensive security scanning.

## Evidence ledger

| Area | Current evidence | Decision |
|---|---|---|
| Core control loop | Profile, optimize, route, verify, recover/escalate, and all-attempt accounting implemented | Ready for deterministic demo |
| Financial correctness | Python `Decimal`, SQL `Numeric(20, 8)`, eight-decimal USD quantization | P0 control implemented |
| Audit integrity | New events chained per scope; verifier reports tampering; historical rows marked `legacy-unverified` | P0 control implemented with legacy boundary |
| Retention | Executable dry-run/apply hard deletion; legal hold blocks deletion; financial/audit evidence preserved | P0 control implemented |
| Production database transport | Production posture requires PostgreSQL `sslmode=verify-full` and matching CA path | P0 control implemented |
| Optional plugins | B1-B5 runtime integrated; packages absent from default install; adapters disabled by default | Architecture ready, integrations not evidenced in benchmark |
| MCP | API-key or bearer-token environment auth implemented | Ready for configured demo/private use |
| Production drill | Resource-bounded TLS stack; API/UI ready; exact migration head; healthy webhook worker; PostgreSQL backup/restore at migration 0012 | Local topology passed; not HA/SLA evidence |
| Benchmark | Frozen v1.1.0, 18 fixtures; deterministic artifact; four actual local optimizer cases | Reproducible simulated demo evidence |
| Full-CORA claim | Simulated cost per verified success $0.00031287; maximum fixture regression 6% versus 2% gate | Aggregate savings claim suppressed |
| Experimental routing | 16 fixtures, 32 observations, 0% default canary | Not production |
| Exact-family route memory | Three deterministic failures plus verified stronger fallback; Bayesian break-even pruning; 30-day TTL; provider errors excluded; Azure mock verification on image `20260921094854` reduced the fourth path from 92 to 46 tokens and simulated cost from $0.00002695 to $0.0000196 | Deployed simulated demo control |
| Frontend | TypeScript build and Oxlint passed; Playwright 32 passed, 8 intentional project skips, no retries | UI gate passed; skips are not passes |
| SQLite SLO | 0 errors; p95 904.2 ms against 500 ms target | Failed |
| Production PostgreSQL SLO | 50 authenticated uncached requests, concurrency 5, 0 errors, p95 402.98 ms against 500 ms | Local gate passed; sustained capacity still unproven |
| Migration readiness | `/ready` requires exact Alembic head in production posture; migration 0013 upgrade/downgrade passed on SQLite and the Azure mock/demo App Service is ready on image `20260921094854` | PostgreSQL migration-0013 drill pending |
| Durable webhooks | Dedicated healthy Compose worker; lifecycle-owned App Service worker | Passed locally |
| Live evidence | No live provider calls, invoices, production users, or human ratings | Blocking economic/quality claims |
| Security scans | npm evidence available; multiple scanners unavailable; container result blocked | Limited, not release signoff |

All mock-mode cost, token, latency, quality, and savings metrics are **simulated demo data**. VS Code Copilot host-model usage is outside CORA provider telemetry and excluded from savings calculations.

## Release gates

### Passed for hackathon demonstration

- Focused one-click judge path with deterministic route and artifact evidence.
- Frontend build, Oxlint, and final browser matrix passed as recorded above.
- Frozen benchmark artifacts reproduce and disclose unfavorable cases.
- Clean production-posture TLS stack reached healthy services.
- Backup and destructive restore completed at migration 0012.
- P0 money, audit, retention, TLS, and MCP-auth controls are implemented.
- Full production Compose starts with bounded resources, exact migrations, healthy API/UI, and a healthy webhook worker.
- The latest authenticated uncached PostgreSQL smoke passes the local latency and error gates.

### Blocking customer pilot

- Repeat PostgreSQL latency/error SLOs under sustained and failure-injection load.
- Execute a complete security scan set, SBOM/license review, threat model, and remediation review.
- Run live, permissioned provider traffic with provider-reported usage and wall-clock latency.
- Add independent domain/human quality review and resolve the worst-fixture regression gate.
- Reconcile provider costs with invoices before asserting ROI.
- Repeat backup/restore, legal-hold/deletion, key rotation, rollback, and alert-response drills.
- Review and pin each optional adapter before enablement.

### Blocking production release

- Satisfy pilot gates on representative traffic over an agreed observation period.
- Establish monitored SLOs, incident ownership, capacity limits, and rollback criteria.
- Complete deployment-specific identity, network, secret, key-management, logging, privacy, and legal approval.
- Demonstrate tenant isolation and recovery under failure/load conditions appropriate to the release topology.
- Establish versioned release artifacts and independent approval evidence.

## Cross-check commands

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_superset_benchmark_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_routing_policy_evidence --check
.\.venv\Scripts\python.exe -m pytest

Set-Location ..\frontend
npm run build
npm run lint
npm run test:e2e

Set-Location ..
docker compose -f compose.yaml -f compose.production.yaml config --quiet
```

See [Deployment](DEPLOYMENT.md), [Known Limitations](KNOWN_LIMITATIONS.md), and [Startup Pilot](STARTUP_PILOT.md).