# Production Hardening Command Evidence

**Date:** 2026-09-19

| Check | Result |
| --- | --- |
| Full backend Pytest with coverage | 431 passed, 3 skipped; 91.84%; 151.17 s |
| Focused production controls | 24 passed |
| Python SDK | 9 passed |
| TypeScript SDK | Passed |
| Frontend build and Oxlint | Passed |
| Full Playwright | 32 passed, 8 intentional project skips; 2.1 min |
| Backend dependency consistency | `pip check` passed |
| Frontend and TypeScript SDK production audits | 0 vulnerabilities reported |
| Frozen evidence freshness | All five checks exited 0 |
| Production Compose render | Exit 0 with command-scoped placeholders |
| Azure deployment PowerShell parse | 0 syntax errors |
| GitHub workflow YAML parse | Passed |
| Alembic percent-encoded URL regression | Passed |
| Alembic upgrade/downgrade/re-upgrade | `0012 -> 0011 -> 0012`; passed |
| Production TLS stack | API/UI ready, exact migration head, webhook worker healthy |
| Authenticated uncached SLO | 50 requests at concurrency 5; 0 failures; p50 282.45 ms; p95 402.98 ms; gate passed |
| SQL round-trip profile | 24 statements versus 54 before hardening for the measured authenticated short-request path |
| Isolated stack cleanup | 0 containers and 0 volumes remained |

## Failed and Blocked Checks

- A one-core API/PostgreSQL configuration failed the unchanged SLO at p95 659.17 ms with 0% errors. The configurable production defaults were set to two cores; the repeated run passed at p95 402.98 ms.
- Before database round-trip remediation, a run failed at p95 1175.29 ms with 0% errors.
- Alembic initially rejected a URL-encoded strong password because ConfigParser interpreted `%` escapes. The migration environment now escapes percent signs; the regression and migration-cycle checks pass.
- Docker Scout could not run without Docker authentication, so no high/critical container-vulnerability result is claimed.
- This Docker installation does not include the `docker sbom` plugin, so no new image SBOM was generated.
- `pip-audit` is unavailable. `pip check` is dependency-consistency evidence, not a vulnerability scan.

Temporary TLS certificates and secrets were generated outside the repository and deleted. No validation containers or volumes remain. Mock provider metrics are simulated demo data; the SLO gate uses client-observed wall-clock latency.
