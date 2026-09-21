# CORA Command Evidence

All commands ran locally on Windows on 2026-09-18. Secrets used for production Compose were generated in-process and are not recorded. Durations marked “not captured” were not inferred.

| # | Working directory | Command | Exit | Duration | Result |
|---:|---|---|---:|---:|---|
| 1 | repository root | `git status --short --branch` | 0 | not captured | No commits on `master`; all workspace files untracked. `git diff` cannot protect or compare them. |
| 2 | `backend` | `python -m pytest --cov=app --cov-report=term-missing --cov-report=json:../audit-temp-coverage.json --cov-fail-under=90` via first audit runner | 2 | 88.77 s | Failed without usable stdout/artifact. Not hidden. |
| 3 | `backend` | identical backend command, direct terminal | 0 | 97.76 s | 326 passed, 2 skipped, 1 warning; 90.74% coverage. Skips were the two PostgreSQL tests because env was unset. |
| 4 | `backend` | `python -m pip check` | 0 | not captured | No broken requirements. |
| 5 | `backend` | `python -m compileall -q app scripts` | 0 | not captured | No diagnostics. |
| 6 | `backend` | `python -m scripts.generate_context_evidence --check` | 0 | not captured | Frozen context evidence current. |
| 7 | `sdk/python` | `python -m pytest` before SDK installation | 2 | 0.41 s | Collection error: `ModuleNotFoundError: cora_sdk`. Records onboarding requirement for src-layout install. |
| 8 | temp venv | wheel install with `--no-deps`, then import | 1 | not captured | Expected missing `httpx`; no product pass claimed. |
| 9 | temp venv | build wheel; install wheel plus declared dependencies under `backend/constraints.txt`; `python -m pytest tests` | 0 | test 0.12 s | Wheel contains package and `py.typed`; 9 passed. Temporary environment removed. |
| 10 | `sdk/typescript` | `npm test` | 0 | 204.7 ms test runner | TypeScript build passed; 8 passed, 0 failed/skipped/todo. |
| 11 | `sdk/typescript` | `npm audit --omit=dev` | 0 | not captured | 0 vulnerabilities. |
| 12 | `frontend` | `npm run build` | 0 | 4.48 s | TypeScript project build and Vite production bundle passed. |
| 13 | `frontend` | `npm run lint` | 0 | not captured | Oxlint passed. |
| 14 | `frontend` | `npm audit --omit=dev` | 0 | not captured | 0 vulnerabilities. |
| 15 | `frontend` | `npm run test:e2e` | 1 | 47.1 s | 21 passed, 11 intentional project skips, 2 failed, no retries. A7 proof and C5 experiment lifecycle timed out. Traces retained under `frontend/test-results`. |
| 16 | `frontend` | `npx playwright test e2e/a7-demo.spec.ts e2e/c5-experiments.spec.ts --project=desktop-edge --workers=1` | 0 | 14.6 s | 2 passed, 1 project skip. Original failure remains classified as parallel flake. |
| 17 | root/backend | first PostgreSQL Compose start followed immediately by Alembic | 1 | not captured | Startup race: host connection closed before DB readiness. Audit stack retained for retry. |
| 18 | `backend` | Alembic head plus `pytest tests/test_postgresql_persistence.py -v` after Compose health | 0 | tests 2.33 s | Fresh PostgreSQL 17 migrated through 0011; 2 passed, including 12-thread rate limit. Audit stack/volume removed. |
| 19 | `backend` | SQLite upgrade to 0010, head, current, downgrade to 0010, re-upgrade head | 0 | not captured | Previous-version, downgrade, and re-upgrade sequence passed in temporary DB. |
| 20 | `backend` | invoke frozen superset evaluation twice on separate temp DBs | 0 | not captured | Results identical; SHA-256 `ca49d8b37ded8172ad1811fdeca6a8575063b310a519a0dee2384e4f488cea82`. |
| 21 | `backend` | `python -m scripts.run_slo_smoke --requests 50 --concurrency 5 --p95-ms 500 --max-error-rate 0.01` | 1 | not captured | 50 requests, 0 failures, p50 593.7 ms, p95 1090.6 ms. |
| 22 | root | base/PostgreSQL/production `docker compose ... config --quiet` with required generated values | 0 | not captured | All parse. Missing required production values fail closed by design. |
| 23 | root | `docker compose -f compose.yaml -f compose.production.yaml build` | 0 | 80.6 s | Both images built. |
| 24 | root | production `docker compose ... up -d --wait --wait-timeout 90` | 1 | 61.1 s | PostgreSQL/backend healthy; frontend unhealthy. Backend readiness=`ready`; host frontend returned 200. |
| 25 | production backend container | `python -m scripts.backup_postgres /tmp/audit.dump` | 1 | not captured | `FileNotFoundError: pg_dump`. |
| 26 | root | Docker inspect production containers | 0 | not captured | Backend user `cora`; frontend user `101`; both read-only roots and `cap_drop=[ALL]`; frontend unhealthy. |
| 27 | root | Docker Scout Critical/High scan on local backend/frontend images | 1 each | not captured | BLOCKED by Docker authentication; no vulnerability result. |
| 28 | root | scanner inventory | 0 | not captured | `pip-audit`, Bandit, Semgrep, Trivy, Grype, Syft, Gitleaks, detect-secrets unavailable; Docker Scout v1.24.0 available but blocked. |
| 29 | workspace search | credential/private-key regex scan | 0 | not captured | Only explicit test fixture secrets found; no production-shaped key pattern matched. This is not equivalent to a dedicated secret scan. |
| 30 | root | `docker compose -p cora-demo-final -f compose.yaml up -d` after production audit | 0 | 12.4 s to backend healthy | Existing demo volume preserved and stack restored; frontend health defect remains. |
| 31 | root | PowerShell AST parse of `deploy/deploy-azure.ps1`; tool lookup | 0 | not captured | Script has 0 parse errors; Azure CLI is available; host `pg_dump` and `pg_restore` are unavailable. No external deployment was attempted. |

## Warnings And Execution Defects

- Backend warning: Starlette test client uses deprecated `anyio.abc.BlockingPortal` alias.
- A combined SDK helper accidentally shadowed PowerShell's automatic `$args`, invoked Python interactively, and was terminated. Its invalid path/output was not used as product evidence.
- The first PostgreSQL attempt demonstrates that starting only a service and immediately connecting is not equivalent to waiting for health.
- Playwright retries are configured to zero; the full failure is therefore visible. The later serial run is reported only as flake classification.
- Playwright updated the pre-existing untracked `frontend/test-results` directory. With no commit or baseline copy, restoring its prior contents is unsafe; it was preserved and reported rather than deleted.

## Missing Commands

No repository command exists for backend lint/static typing, OpenAPI-to-SDK drift, Python CVE scan, SBOM generation, secret scan, Kubernetes validation, chaos, graceful shutdown, alert delivery, or live provider conformance. These are gaps, not passes.

## Required Scenario Coverage

`audit/artifacts/e2e-scenario-matrix.json` maps all 17 required scenarios to exact executed tests or gaps: 8 executed end-to-end/integration scenarios, 5 partial unit-or-incomplete scenarios, and 4 missing scenarios. Streaming cancellation, retry/escalation invoice reconciliation, learned-router hard-constraint override, and in-flight deployment restart were not proven.