# Command Evidence

**Environment:** Windows, Python 3.11, Docker Desktop 29.8.0, Compose 5.5.1, Microsoft Edge Playwright.

| Area | Command summary | Result |
|---|---|---|
| Backend full gate | `python -m pytest --cov=app ... --cov-fail-under=90` from `backend` | 394 passed, 3 skipped, 91.63%, 117.33 s |
| Mandatory backend matrix | 14 named pytest nodes | 20 expanded tests passed, no skips/failures |
| Evidence chain | context → superset → routing generation and `--check` | Final dependency-ordered regeneration added deterministic recovery schema fields; all three checks passed |
| Post-refresh artifact tests | superset, evidence API, and routing-model tests | 22 passed, 0 skipped/failed; primary benchmark values unchanged |
| Frontend build | `npm run build` | Passed in 1.50 s; route budgets passed |
| Frontend lint | `npm run lint` | Passed; zero warnings/errors |
| Browser suite | `npm run test:e2e` | 31 passed, 4 skipped, 0 failed/retried, 2.2 min |
| Viewport matrix | `playwright test e2e/viewport-polish.spec.ts` | 5 passed, 0 failed/retried; 65 screenshots |
| Judge reliability batch 1 | one proof test, `--repeat-each=10 --retries=0` | 10/10 passed; 106.242 s aggregate |
| Judge reliability batch 2 | same test with JSON report | 10/10 passed; individual durations captured; 0 retries |
| Python SDK first invocation | backend Python, SDK tests without package path | Failed collection: `ModuleNotFoundError: cora_sdk` |
| Python SDK corrected invocation | SDK `src` on `PYTHONPATH` | 9 passed |
| TypeScript SDK | `npm test` | build passed; 8 passed, 0 failed |
| PostgreSQL focused tests | persistence plus backup scripts | 7 passed, 1 environment-specific skip |
| Production Compose | isolated project, TLS overlays, `up --build --wait` | Passed in 135.78 s; all services healthy |
| Health endpoints | `/live`, `/ready`, frontend root | HTTP 200 / 200 / 200 |
| PostgreSQL TLS | backend-container `psql` over application URL | `TLSv1.3`, `TLS_AES_256_GCM_SHA384` |
| Migration | `python -m alembic current` | `0012_financial_audit_retention (head)` |
| Uncached SLO | 50 requests, concurrency 5, p95 500 ms | Failed: p50 847.98 ms, p95 987.16 ms, 0 errors |
| Exact-cache SLO repeat | same command after identical requests | Passed: p50 367.77 ms, p95 451.75 ms, 0 errors; not uncached evidence |
| Backup/restore | image scripts against isolated PostgreSQL | Backup 0, restore 0, post-restore readiness 200, migration 0012 |
| Container posture | `docker inspect` | non-root, read-only, `cap_drop=ALL`, no-new-privileges |
| Frontend npm audit | `npm audit --omit=dev` | 0 vulnerabilities |
| TypeScript SDK npm audit | `npm audit --omit=dev` | 0 vulnerabilities |
| Python/security scanners | availability check | `pip-audit`, Bandit, Trivy, and Gitleaks unavailable |
| Editor diagnostics | changed backend/frontend surfaces | No errors reported |
| Whitespace | `git diff --check` | Passed; repository has no tracked baseline and all files remain untracked |

## Browser Skips

The four final skips are mobile-specific assertions scheduled in the desktop-only behavioral project. Mobile, tablet, and wide rendering are instead executed by the single cross-project viewport matrix. Retries remain zero and workers remain one to keep stateful proof flows deterministic.

## Deployment Cleanup

The isolated `cora-final-polish-production` containers, volumes, network, and ephemeral certificates were removed after evidence capture. The pre-existing `cora-demo-final` local demo was not stopped or modified.