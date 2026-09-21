# Database TLS and retention operations

Production posture is opt-in with `CORA_PRODUCTION_POSTURE=true`. It fails startup unless
`CORA_DATABASE_URL` selects PostgreSQL with `sslmode=verify-full`, its `sslrootcert` query
value exactly matches `CORA_DATABASE_TLS_CA_PATH`, and that CA file exists. Local development
keeps the current SQLite-compatible posture when the setting is false.

`compose.production.yaml` requires host paths for the PostgreSQL server certificate, private
key, and CA certificate. The server certificate must be valid for the `postgres` service DNS
name. No certificates are stored in this repository. Example backend URL:

```text
postgresql+psycopg://cora:<encoded-password>@postgres:5432/cora?sslmode=verify-full&sslrootcert=/run/secrets/postgres/ca.crt
```

Retention cleanup is scoped to one tenant and project. Preview is the default and performs no
writes; `--apply` is required for deletion:

```text
python -m scripts.run_retention_cleanup --tenant-id <tenant> --project-id <project>
python -m scripts.run_retention_cleanup --tenant-id <tenant> --project-id <project> --apply
```

Apply mode honors `legal_hold`, removes expired run records and their run inputs, attempts,
verification details, traces, plans, recovery details, token-attempt details, cache entries,
human-review content, experiment outcomes, replay records, reference metadata, and physical
reference objects. It preserves the canonical audit chain, usage meter, provider invoices,
and invoice items. Benchmark and outbound webhook data are outside this project-scoped
retention lifecycle. Every apply outcome, including legal-hold blocking and zero-deletion
repeats, is appended to the audit chain.