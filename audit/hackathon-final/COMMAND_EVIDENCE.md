# CORA Hackathon Command Evidence

All executions were local on Windows. Failed attempts are retained below.

| Gate | Result |
|---|---|
| Full backend, first final run | 391 passed, 1 stale dataset-version assertion failed, 3 skipped; 91.57% coverage |
| Updated focused Headroom metadata assertion | Passed; execution remained disabled and isolated |
| Full backend, authoritative rerun | **392 passed, 3 skipped, 0 failed; 91.52% coverage; 112.67 s** |
| Backend dependencies / compile | `pip check` and `compileall` passed |
| Evidence freshness | Context artifact initially stale after engine change; canonical regeneration passed. That changed a routing input hash, so routing evidence was regenerated. Final context, superset, and routing checks pass. |
| SQLite migration lifecycle | Upgrade 0011 -> head, downgrade to 0011, re-upgrade head passed; final `0012_financial_audit_retention` |
| PostgreSQL | Fresh 12-migration upgrade passed; 2/2 persistence/concurrency tests passed |
| Python SDK | Clean temporary wheel install, package/`py.typed` check, 9 tests passed |
| TypeScript SDK | Build + 8 tests passed; `npm pack --dry-run`; audit 0 vulnerabilities |
| Frontend source build | Normal `dist` rebuild later hit OneDrive `EPERM`; identical TypeScript/Vite build to temporary output passed in 1.21 s; Oxlint and npm audit passed |
| Playwright first expanded run | 15 passed, 56 skipped, 29 stale-role failures; selectors corrected to accessible `tab` roles |
| Playwright second run | 42 passed, 56 skipped, 2 ordering failures |
| Playwright third run | 43 passed, 56 skipped, 1 Judge cache collision |
| Focused Judge rerun | 8 passed, 2 intentional skips |
| Final Playwright | **44 passed, 56 intentional cross-project skips, 0 failed, 0 retries; 2.2 min** |
| Initial production Compose audit | TLS-init file bind race on Windows; changed to directory bind |
| Production runtime | Certificate-backed TLS stack: PostgreSQL/backend/frontend healthy; non-root/read-only app containers; `cap_drop=ALL` |
| Backup/restore | `pg_dump` custom archive validated; restore to fresh `cora_restore`; Alembic head 0012 and `runs` table verified |
| Original SLO baseline | SQLite p95 1090.6 ms, 0 errors; failed 500 ms target |
| Current fresh SQLite SLO | p95 904.2 ms, p50 470.0 ms, 0 errors; failed target |
| Current PostgreSQL SLO | **p95 472.8 ms, p50 405.1 ms, 0 errors; passed 500 ms target** |
| Judge Mode repeat | 940 ms, 839 ms, 854 ms; six fresh run IDs; each run had small pass and two-failure-to-pass escalation |
| Visual/browser network | Five sizes: no measured overflow, console errors, or failed API responses; 40 primary-tab/viewport artifact attempt partially stalled, followed by successful per-tab desktop and responsive core captures |
| Compose demo | Current-source images rebuilt; backend and frontend healthy at ports 8000/5173 |
| Whitespace/diagnostics | `git diff --check` and workspace diagnostics passed |

One focused evidence API run inherited `CORA_DATABASE_URL` from a removed PostgreSQL test stack and failed collection with a connection timeout. After clearing only those test environment variables, routing freshness plus seven routing/API tests passed. This was execution-environment contamination, not hidden.

## Intentional Skips

The 56 Playwright skips are project-condition skips: stateful behavior is asserted once on the intended desktop/mobile project, while a dedicated visual contract runs across all five projects. Backend skips are environment-specific integration tests; PostgreSQL tests were run separately and passed. One backup-tool availability skip was superseded by the successful container backup/restore drill.

## Tooling Limitations

- Docker Scout required authentication and returned no CVE result.
- `pip-audit`, Bandit, Semgrep, Trivy, Grype, Syft, Gitleaks, and detect-secrets were unavailable and not installed.
- The repository has no commits and all files are untracked; Git cannot prove pre/post provenance.
- OneDrive held ignored `frontend/dist/index.html`; source production build was validated to a temporary output instead.
- Two browser bulk screenshot operations stalled on large full-page/animation capture. Smaller deterministic captures and E2E completed.
