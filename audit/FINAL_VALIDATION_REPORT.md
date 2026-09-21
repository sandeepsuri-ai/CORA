# CORA Final Validation Report

**Audit date:** 2026-09-18  
**Overall verdict:** **NOT RELEASE READY**

## Readiness Scores

| Dimension | Score | Evidence-based deduction |
|---|---:|---|
| Hackathon readiness | 82/100 | Core mock workflow, deterministic benchmark, build, and focused browser flows work. Deducted for the configured full Playwright failure, unhealthy frontend container, and failed mock SLO. |
| Production readiness | 34/100 | PostgreSQL, encryption, auth, queues, migrations, and hardened app containers exist. Mandatory deductions for mutable audit records, float money, missing retention deletion, no PostgreSQL TLS, broken backup command, failed health/SLO gates, and blocked security scans. |
| Startup/customer-pilot readiness | 41/100 | The control-loop thesis is demonstrable, but no live-provider or independently invoiced ROI evidence exists; Phase B adapters are unreachable; authenticated MCP and the Azure production topology are incomplete. |

## Phase Summary

| Phase | PASS | PARTIAL | FAIL | BLOCKED | Summary |
|---|---:|---:|---:|---:|---|
| A | 4 | 5 | 0 | 0 | Core contracts, built-ins, and frozen benchmark are credible; baseline anchoring, joint cache planning, reference transport parity, and browser stability are incomplete. |
| B | 0 | 0 | 5 | 1 | B1-B5 are isolated adapter implementations with no production enablement/wiring. B6 cannot be executed because Headroom is absent. |
| C | 1 | 4 | 0 | 0 | Persistent cache passes; SDK retry contracts, browser package proof, MCP auth, disconnect cancellation, and experiment provenance remain incomplete. |
| D | 0 | 4 | 2 | 0 | Substantial foundations exist, but D4 billing integrity and D6 deployment/SLO acceptance fail. |

**Totals:** PASS 5, PARTIAL 13, FAIL 7, BLOCKED 1, NOT APPLICABLE 0 (26 items).

## Test And Build Summary

- Backend authoritative rerun: 326 passed, 2 PostgreSQL-only skipped, 0 failed, 90.74% coverage, 97.76 s. The first audit runner invocation exited 2 without output; the identical direct rerun passed and both attempts are recorded.
- PostgreSQL 17: clean migration through `0011_policy_evidence_integrity`; 2/2 production-only tests passed, including 12-thread atomic rate reservation.
- SQLite migrations: previous revision to head, downgrade one revision, and re-upgrade all passed.
- Python SDK: direct checkout test collection failed before installation; clean constrained wheel install passed 9 tests and included `py.typed`.
- TypeScript SDK: build and 8/8 tests passed; production npm audit found 0 vulnerabilities.
- Frontend: TypeScript/Vite build and Oxlint passed; production npm audit found 0 vulnerabilities.
- Playwright full gate: 21 passed, 11 intentional project skips, 2 failed, 0 retries. Focused serial retry: 2 passed, 1 project skip. This is a reported flake, not a clean full-suite pass.
- Production images built. Production `compose up --wait` failed because frontend remained unhealthy; backend readiness and host frontend HTTP 200 still worked.
- Mock SLO: 50 requests, concurrency 5, 0 failures, p50 593.7 ms, p95 1090.6 ms; failed the 500 ms p95 gate.

## Top P0/P1 Findings

1. **P0 Billing integrity:** invoice and usage money use SQL `Float`/Python `float`, contrary to D4's decimal-money criterion (`backend/app/database.py`, `ProviderInvoiceItemRecord.amount_usd`, reconciliation sums).
2. **P0 Audit integrity:** `AuditEventRecord` is ordinary mutable database text with no chain, signature, immutable sink, or verification (`RunStore.audit`).
3. **P0 Retention/privacy:** `ProjectComplianceRecord.auto_delete_days` is stored but no lifecycle worker deletes run, replay, cache, audit, or invoice data; legal hold only blocks retention-mode changes.
4. **P0 Transport security:** production PostgreSQL URL has no TLS mode/cert configuration (`compose.production.yaml`).
5. **P1 Integration:** B1-B5 are returned only as disabled registrations by `optional_plugin_registrations()`; no settings or engine path enables them.
6. **P1 MCP production path:** `backend/app/mcp_server.py::_request` forwards no API key or bearer token, so authenticated production API calls fail.
7. **P1 Deployment:** production frontend healthcheck fails continuously; clean `compose up --wait` exits 1.
8. **P1 Recovery:** documented backup fails in the shipped backend image because `pg_dump` is absent.
9. **P1 Performance:** documented 500 ms p95 mock SLO failed at 1090.6 ms.
10. **P1 Azure template:** `deploy/deploy-azure.ps1` deploys external ingress without production auth, PostgreSQL, encrypted objects, webhook secrets, readiness gating, or resource limits.

## Benchmark And Savings Verdict

The frozen superset benchmark is reproducible as deterministic **simulated demo data**. Two isolated runs were identical (SHA-256 `ca49d8b37ded8172ad1811fdeca6a8575063b310a519a0dee2384e4f488cea82`). Large-original and full-CORA each passed 8/13; estimated costs were $0.00359800 and $0.00356905 respectively, about 0.8% simulated improvement. Compression produced no token or outcome change. Eight loss cases were disclosed. This is not live-provider, customer, human-rated, or invoice-verified savings evidence.

## Security And Tenant-Isolation Verdict

Tenant/project query scoping, encrypted object tamper detection, OIDC claim validation, webhook URL controls, cache versioning, and atomic PostgreSQL rate limiting have meaningful negative tests. No hard-coded production credential pattern was found by repository regex inspection. Security sign-off still fails because of P0 audit/retention/TLS issues and because Python CVE, static security, dedicated secret, SBOM, and container CVE scans were unavailable or blocked. Docker Scout required authentication and returned no vulnerability result.

## Deployment And Rollback Verdict

Container builds, PostgreSQL migrations, non-root users, read-only roots, dropped capabilities, readiness, and application rollback concepts exist. Deployment is not releasable: frontend health fails, backup is not executable from the documented runtime, restore was not exercised, Azure does not reproduce production Compose controls, no resource limits/disruption policy exist, and no in-flight restart/chaos or alerting evidence exists.

## Features Not Truly Integrated

- LLMLingua, LiteLLM, TruLens, Semantic Router, and OTLP are tested adapter classes but unreachable from normal engine/settings configuration.
- Headroom is isolated correctly but not installed or executed.
- Learned routing is governed strategy promotion, not a demonstrated trained/calibrated model with versioned train/validation/holdout datasets or canarying.
- `auto_delete_days` is metadata, not an enforced lifecycle.
- Backup/restore are wrappers around tools missing from the backend image.

## Claims Not Reproduced

- The plan's “Phases A-D verified” checkpoint is contradicted by current full Playwright, SLO, production health, and backup results.
- No live Azure/OpenAI quality, cost, cancellation, or outage evidence was available.
- No authoritative provider invoice or customer savings claim was reproduced.
- No clean Azure deployment, graceful in-flight restart, chaos test, restore drill, or alert delivery was reproduced.
- No authenticated MCP lifecycle was reproduced.
- No container/Python CVE clean bill of health was obtained.

## Prioritized Remediation

See `audit/REMEDIATION_BACKLOG.md`. P0 work must precede any customer data or billing. P1 work must precede a pilot. Phase B should be relabeled experimental until adapters have explicit configuration, engine wiring, and end-to-end tests.

## Artifacts Created

- `audit/FINAL_VALIDATION_REPORT.md`
- `audit/PLAN_ACCEPTANCE_MATRIX.md`
- `audit/COMMAND_EVIDENCE.md`
- `audit/SECURITY_FINDINGS.md`
- `audit/BENCHMARK_REPRODUCIBILITY.md`
- `audit/DEPLOYMENT_READINESS.md`
- `audit/STARTUP_READINESS.md`
- `audit/REMEDIATION_BACKLOG.md`
- `audit/artifacts/validation-summary.json`
- `audit/artifacts/benchmark-summary.json`
- `audit/artifacts/e2e-scenario-matrix.json`
- `audit/artifacts/security-scan-summary.json`

## Release Decision

**NO-GO for production or customer pilot.** A local mock hackathon demonstration may continue with explicit simulated-data labels. Re-audit after all P0 findings and the P1 production/auth/integration gates are closed; do not change the verdict based only on unit-test count.