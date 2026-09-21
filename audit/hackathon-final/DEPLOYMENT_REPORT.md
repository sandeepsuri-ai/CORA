# CORA Hackathon Deployment Report

## Verdict

**Local demo deployment: PASS. Local production-profile drill: PASS. Managed cloud production: NOT PROVEN.**

## Demo Runtime

- Current source images rebuilt with Docker Compose.
- Backend and frontend are healthy.
- UI: http://localhost:5173
- API: http://localhost:8000
- Default mode is mock and displayed metrics are simulated demo data.

## Production-Profile Drill

An ephemeral CA and a server certificate with DNS SAN `postgres` were generated for an isolated local drill. Production Compose:

- staged certificate files through a portable directory bind;
- required PostgreSQL `sslmode=verify-full` and CA path;
- started PostgreSQL, backend, and frontend healthy;
- served backend readiness and frontend HTTP 200;
- ran backend/frontend non-root with read-only roots, no-new-privileges, and dropped capabilities.

## Backup And Restore

The backend image contains PostgreSQL client 17. `backup_postgres` produced a custom-format archive and validated it with `pg_restore --list`. `restore_postgres` restored it into a fresh `cora_restore` database over verified TLS. The restored database reported Alembic revision `0012_financial_audit_retention` and a `runs` table.

## SLO

| Profile | Requests / concurrency | Errors | p50 | p95 | 500 ms gate |
|---|---:|---:|---:|---:|---|
| SQLite convenience demo | 50 / 5 | 0% | 470.0 ms | 904.2 ms | FAIL |
| PostgreSQL production store | 50 / 5 | 0% | 405.1 ms | 472.8 ms | PASS |

The harness reuses bounded HTTP connections and reports client wall, API, simulated provider, and residual CORA/HTTP latency separately.

## Azure Posture

The checked-in Azure script is intentionally labeled demo and keeps the backend internal in mock mode. Azure provider mode fails closed because the script does not provision managed secrets, identity, durable PostgreSQL TLS, encrypted objects/KMS, private networking, or complete production topology. No external deployment was attempted.

## Remaining Deployment Risks

- No sustained load, multi-replica coordination, autoscale observation, failover, or chaos campaign.
- No in-flight graceful termination/duplicate-work test.
- No coordinated object/database RPO/RTO timing drill beyond one restore.
- No alert rules/destination test.
- No container CVE or SBOM attestation.
- Certificate rotation is documented but was not rehearsed.

## Decision

Use Compose mock mode for judging. Treat the local TLS profile as architecture/recovery evidence, not a claim of managed production readiness.