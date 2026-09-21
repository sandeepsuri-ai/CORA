# CORA Production Runbook

## Service Objectives

- API availability target: 99.9% monthly, excluding declared maintenance.
- Mock-mode `/api/v1/agent/run` p95 target: 500 ms at the documented smoke load.
- Error-rate target: below 1% for valid requests.
- Recovery objectives: RPO 15 minutes and RTO 60 minutes for PostgreSQL and objects.

## Deployment

Production Compose requires:

- `CORA_POSTGRES_TLS_DIR` containing `server.crt`, `server.key`, and `ca.crt`, with the server certificate valid for DNS name `postgres`;
- `CORA_POSTGRES_PASSWORD` and a URL-escaped copy in `CORA_DATABASE_URL`;
- `CORA_DATABASE_URL` using `sslmode=verify-full` and `sslrootcert=/run/secrets/postgres/ca.crt`;
- a random base64-encoded 32-byte `CORA_ENCRYPTION_MASTER_KEY`;
- a random `CORA_BOOTSTRAP_API_KEY` of at least 24 characters;
- a random `CORA_WEBHOOK_SIGNING_KEY` of at least 32 bytes;
- deployment-specific `CORA_ALLOWED_HOSTS` and `CORA_CORS_ORIGINS`.

Keep VAEG in `legacy` mode. Render and start with:

```powershell
docker compose -f compose.yaml -f compose.production.yaml config --quiet
docker compose -f compose.yaml -f compose.production.yaml up -d --build --wait
```

The API, frontend, and webhook worker run non-root. Production defaults bound API and PostgreSQL to two CPUs, bound memory/PIDs, rotate container logs, and use graceful stop periods; override `CORA_*_LIMIT` values only with measured capacity evidence. `/api/v1/live` checks the process. `/api/v1/ready` checks database connectivity, exact Alembic head, provider readiness, encrypted reference storage, and the embedded worker when enabled. The dedicated Compose worker has an independent heartbeat healthcheck. Do not send traffic until all services are healthy.

## Validation And Rollback

Run `python -m scripts.run_slo_smoke --api-key <key>` from `backend`. Roll back application images
when p95 or error-rate thresholds fail, verified success declines, billing diverges,
or cache/review queue correctness alarms fire. Database migrations are additive;
restore PostgreSQL and encrypted object snapshots together to preserve references.

The local release check uses 50 uncached requests at concurrency 5 with p95 no greater than 500 ms and error rate no greater than 1%. This smoke is not a substitute for sustained target-environment capacity and failure-injection testing.

The backend image includes PostgreSQL client 17 and validates custom archives after
creation and before restore. Write backups to its persistent data volume:

```powershell
docker compose -f compose.yaml -f compose.production.yaml exec backend python -m scripts.backup_postgres /data/backups/cora.dump
docker compose -f compose.yaml -f compose.production.yaml exec backend python -m scripts.restore_postgres /data/backups/cora.dump --confirm
```

Restore only during a declared maintenance window. Snapshot the encrypted object
volume in the same backup window; the database metadata and object snapshot must
share the same recovery timestamp. Run restore and reference-integrity smoke checks
at least quarterly.

## Key Rotation

Add the old and new key versions to the production key provider, switch the current
version for new writes, verify old-object reads, re-encrypt in bounded batches, then
retire the old version only after object counts and restore checks reconcile.