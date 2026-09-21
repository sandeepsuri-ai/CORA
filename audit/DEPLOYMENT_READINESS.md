# CORA Deployment Readiness

## Verdict

**NOT READY for production deployment.** Local mock demonstration is usable by URL, but the production health gate, SLO, backup path, and intended Azure topology fail acceptance.

## Verified

- Base, PostgreSQL, and production Compose files parse when required values are supplied.
- Backend and frontend images build from the current workspace.
- Fresh PostgreSQL 17 applies all migrations through `0011_policy_evidence_integrity`.
- Production backend reaches `ready`; PostgreSQL is healthy.
- Backend user is `cora`; frontend user is `101`.
- Both application containers use read-only roots, no-new-privileges, and `cap_drop: ALL`.
- Host requests to the production frontend return HTTP 200.
- SQLite previous-version upgrade, one-revision downgrade, and re-upgrade pass.

## Failed Gates

### Frontend health

Production `docker compose ... up -d --wait --wait-timeout 90` exits 1. The frontend healthcheck accumulates failures: `wget: can't connect to remote host: Connection refused`. Host HTTP still returns 200, indicating probe address/listener mismatch. This blocks automated rollout and dependency health.

### SLO

Documented mock target is p95 <= 500 ms. The audit's 50-request/concurrency-5 run had 0 errors but p50 593.7 ms and p95 1090.6 ms. The command exited 1.

### Backup/restore

Running the documented backup module inside the shipped production backend exits 1 because `pg_dump` is absent. Tests verify only argument guards; no real backup artifact or restore drill was completed. The RPO/RTO values therefore lack executable evidence.

### Azure topology

`deploy/deploy-azure.ps1` is a convenience demo deployment, not parity with production Compose. It omits PostgreSQL, encrypted objects/KMS, API bootstrap/OIDC settings, webhook signing, secret references, private networking, migration job semantics, readiness revision gating, resource sizing, and alerting. Azure mode should fail application posture validation; mock mode exposes an unauthenticated external API.

PowerShell AST parsing found zero syntax errors and Azure CLI is available. No external deployment was attempted because the audit forbids external infrastructure changes without approval. Syntax validity does not resolve the semantic topology gaps above.

## Missing Operational Evidence

- Resource requests/limits and CPU/memory-based autoscaling.
- Disruption budget, rolling migration coordination, startup probe, and graceful drain.
- In-flight request restart and duplicate-work behavior.
- PostgreSQL/object coordinated snapshot and successful restore.
- A documented operator environment containing `pg_dump` and `pg_restore`; neither the backend image nor the host has them.
- Database failover, provider outage, queue backpressure, disk-full, network partition, and key-unavailability chaos.
- Alert rules/destinations for availability, p95, verification quality, billing divergence, cache precision, queue depth, and restore failure.
- Authenticated production MCP lifecycle.
- Container CVE/SBOM clean result.
- Kubernetes manifests are absent; Azure script semantic validation was source-only because no external deployment was permitted.

## Rollback Assessment

Application rollback triggers are documented, migrations are additive, and learned-policy rollback is tested. Operational rollback is incomplete because image digests/releases are not pinned in deployment templates, backup is broken in the runtime, restore is untested, and database/object coordinated recovery has no automation.

## Required Release Gate

A clean environment following only documented instructions must: build, migrate, become healthy under `--wait`, authenticate all transports, pass p95/error SLO, create and restore a coordinated backup, survive controlled termination, and emit tested alerts. CORA does not currently meet that gate.