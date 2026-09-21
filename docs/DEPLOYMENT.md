# Deployment

## Local demo

### Backend

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev]"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Frontend

In a second terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open `http://localhost:5173`; the focused judge route is `http://localhost:5173/demo`. The API readiness endpoint is `http://127.0.0.1:8000/api/v1/ready`.

Mock mode is the default and uses no provider credentials. Every mock cost, token, latency, and quality value is simulated demo data. VS Code Copilot host-model usage is outside CORA provider telemetry and is excluded from savings calculations.

### Local Docker demo

```powershell
docker compose up --build --wait
```

The dashboard is exposed on port 5173 and the API on port 8000 unless `CORA_FRONTEND_PORT` or `CORA_BACKEND_PORT` overrides them.

## MCP authentication

The MCP process reads its API URL from `CORA_API_URL`. For an authenticated API, set exactly one credential before starting the MCP process:

```powershell
$env:CORA_API_KEY = "<project-api-key>"
$env:CORA_BEARER_TOKEN = "<oidc-bearer-token>" # Alternative; do not set both.
```

Setting both is rejected. The reported benchmark still excludes VS Code Copilot host-model usage.

## Production TLS stack

Production uses the base and production overlays. Do not include `compose.postgres.yaml`,
which publishes a development database port and supplies a development password default.

```powershell
docker compose -f compose.yaml -f compose.production.yaml up --build --wait
```

### Required certificate files

Set `CORA_POSTGRES_TLS_DIR` to a directory containing:

- `server.crt`: PostgreSQL server certificate valid for hostname `postgres`.
- `server.key`: matching private key.
- `ca.crt`: CA certificate used to issue and verify `server.crt`.

The init service copies the private key with mode 0600. CORA will not start in production posture unless the database URL uses `sslmode=verify-full` and its `sslrootcert` exactly matches `CORA_DATABASE_TLS_CA_PATH` (`/run/secrets/postgres/ca.crt` in Compose).

### Required variables

```powershell
$env:CORA_POSTGRES_TLS_DIR = "C:\secure\cora-postgres-tls"
$env:CORA_POSTGRES_PASSWORD = "<strong-postgres-password>"
$env:CORA_DATABASE_URL = "postgresql+psycopg://cora:<url-encoded-password>@postgres:5432/cora?sslmode=verify-full&sslrootcert=/run/secrets/postgres/ca.crt"
$env:CORA_ENCRYPTION_MASTER_KEY = "<base64-encoded-32-byte-key>"
$env:CORA_BOOTSTRAP_API_KEY = "<random-value-at-least-24-characters>"
$env:CORA_WEBHOOK_SIGNING_KEY = "<random-value-at-least-32-bytes>"
$env:CORA_ALLOWED_HOSTS = "<frontend-host>,<api-host>"
$env:CORA_CORS_ORIGINS = "https://<frontend-host>"
```

Do not commit these values. The production overlay also sets:

```text
CORA_PRODUCTION_POSTURE=true
CORA_DATABASE_TLS_CA_PATH=/run/secrets/postgres/ca.crt
CORA_REFERENCE_STORAGE_BACKEND=encrypted_local
CORA_ENCRYPTED_OBJECT_PATH=/data/objects
CORA_REQUIRE_API_KEY=true
CORA_VAEG_MODE=legacy
```

Production posture requires explicit allowed hosts/origins and `CORA_DEBUG=false`. Compose runs webhook delivery in its dedicated worker service; the API consumer is disabled there to avoid duplicate polling. Single-container App Service runs the lifecycle-owned API worker.

### Optional live provider variables

Live Azure mode was not exercised for the submission. If enabled, it additionally requires `CORA_MODE=azure`, `CORA_AZURE_ENDPOINT`, `CORA_AZURE_API_KEY`, and small/medium/large deployment names. Live mode fails closed when provider or API-auth settings are incomplete.

## Backup and restore

The backend image includes PostgreSQL 17 `pg_dump` and `pg_restore`. With the TLS stack running:

```powershell
docker compose -f compose.yaml -f compose.production.yaml exec backend `
  python -m scripts.backup_postgres /data/backups/cora.dump

docker compose -f compose.yaml -f compose.production.yaml cp `
  backend:/data/backups/cora.dump .\cora.dump
```

Restore is destructive and requires `--confirm`:

```powershell
docker compose -f compose.yaml -f compose.production.yaml cp `
  .\cora.dump backend:/data/backups/cora.dump

docker compose -f compose.yaml -f compose.production.yaml exec backend `
  python -m scripts.restore_postgres /data/backups/cora.dump --confirm

docker compose -f compose.yaml -f compose.production.yaml exec backend `
  python -m alembic current
```

The final clean drill completed backup and restore with the database at migration 0012 and both frontend and backend healthy. Rehearse this procedure with deployment-specific RPO/RTO criteria; one drill is not an availability guarantee.

## Validation status

Frontend build and Oxlint passed. Latest Playwright execution reported 32 passes and 8 intentional project skips with no retries. The resource-bounded TLS/PostgreSQL profile passed 50 authenticated uncached requests at concurrency 5 with 0 errors and p95 402.98 ms against 500 ms. SQLite remains the convenience demo profile, not the production concurrency target.