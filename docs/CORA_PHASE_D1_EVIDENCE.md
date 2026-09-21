# CORA Phase D1 Integration Evidence

**Date:** 2026-09-18  
**Scope:** Encrypted durable references and PostgreSQL persistence  
**Status:** Verified

## Delivered

- Provider-neutral key, AEAD envelope, object-backend, and reference-store contracts.
- ChaCha20-Poly1305 with HKDF-SHA256 tenant/project derivation and object-bound AAD.
- Versioned key provider supporting old-key reads and current-key writes.
- Atomic local encrypted object files with hashed scope paths and no plaintext payloads.
- Tenant/project/run-scoped restore, TTL, tamper rejection, purge, and idempotent delete.
- Durable `reference_objects` metadata through Alembic revision `0006`.
- Fail-closed `encrypted_local` selection requiring a base64 32-byte master key.
- PostgreSQL 17 Compose override and direct Psycopg 3 support.

## Verification

| Gate | Result |
|---|---|
| D1 focused tests | 29 passed |
| SQLite migration | `0006_encrypted_reference_objects (head)` |
| PostgreSQL migration | `0006_encrypted_reference_objects (head)` |
| PostgreSQL integration | 1 passed against PostgreSQL 17 |
| Dependencies | `pip check` passed |
| Compose | Base + PostgreSQL override valid |
| Independent audit | GO; zero Critical/High findings |

No cloud KMS or Azure Blob credentials were used. The verified local encrypted
backend proves the provider-neutral contract and cryptographic lifecycle; managed
key and blob adapters remain deployment-specific D6 work. Mock provider metrics
remain simulated demo data, and Copilot host-model usage is excluded.

## Residual Risks

- Key rotation procedure and batch re-encryption need an operational runbook.
- Local files are suitable for private deployment, not a distributed object service.
- Background hard-delete/retention workers are owned by D2-D3.