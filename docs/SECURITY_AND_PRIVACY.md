# Security and Privacy

Mock-mode metrics, where referenced, are simulated demo data. VS Code Copilot host-model usage is outside CORA provider telemetry and excluded from savings calculations.

## Implemented controls

### Authentication and scope

- API keys and bearer tokens are supported; live provider modes require API authentication.
- MCP forwards either `CORA_API_KEY` as `X-API-Key` or `CORA_BEARER_TOKEN` as an authorization bearer token. Configuring both is rejected.
- Tenant/project checks, role-aware operations, quotas, routing policies, rate limits, and explicit allowed hosts are present.
- OIDC configuration supports issuer, audience, signature/claim validation, and an HS256/RS256 algorithm allowlist. It is optional and deployment-specific.

### Transport and storage

- Production startup requires PostgreSQL with `sslmode=verify-full`, a matching `sslrootcert`, and a readable configured CA file.
- The production Compose stack uses `server.crt`, `server.key`, and `ca.crt`; the private key is copied with mode 0600.
- Production references use encrypted local object storage with a 32-byte master key and key-version metadata.
- Backend and frontend containers run with read-only roots, no new privileges, and all Linux capabilities dropped; writable paths are explicit volumes/tmpfs.

### Integrity and money

- Monetary calculations use `Decimal`, quantize USD to eight decimal places, and persist financial fields as `Numeric(20, 8)`.
- New audit events form per-scope SHA-256 chains with sequence numbers and previous digests.
- Chain verification reports pre-migration records as `legacy-unverified`. Legacy evidence is never described as cryptographically verified.

### Retention

- The retention command supports dry-run and apply modes.
- Apply performs hard deletion of expired run content, exact/semantic cache entries, references, replays, reviews, and experiment assignments within one tenant/project scope.
- Legal hold blocks deletion.
- Audit events, usage meter records, provider invoices, and invoice items are preserved as compliance/financial evidence.

## Operational evidence

The clean production TLS stack reached healthy frontend and backend services. PostgreSQL backup and destructive restore completed successfully at migration 0012. This is a single exercised drill, not evidence of geographic redundancy, continuous recovery, or a guaranteed RPO/RTO.

## Scan boundary

Security scanning remains limited:

- Frontend and TypeScript SDK production dependency audits reported zero known npm vulnerabilities in the captured scan.
- A regex credential search found no production-shaped credentials, but it is not entropy or repository-history scanning.
- `pip-audit`, Bandit, Semgrep, Trivy, Grype, Syft, Gitleaks, and detect-secrets were unavailable in the captured environment.
- Docker Scout image scanning was blocked by Docker authentication, so no critical/high container result is available.

These results are not a penetration test, SBOM review, certification, or security signoff.

## Residual risks

- No live-provider red-team or prompt-injection evaluation has been completed.
- Optional adapter packages are absent by default and need separate dependency, license, egress, and model-artifact review before enablement.
- `pii_redacted` uses bounded pattern matching and can miss sensitive data.
- Encryption key rotation, external secret management, multi-region recovery, sustained load, and alert-response exercises need pilot-specific evidence.
- The local PostgreSQL production profile passed a 50-request, concurrency-5 SLO smoke; sustained load, failover, and chaos remain unmeasured.

See [Deployment](DEPLOYMENT.md), [Responsible AI](RESPONSIBLE_AI.md), and [Known Limitations](KNOWN_LIMITATIONS.md).