# CORA A0 Baseline Evidence

**Captured:** 2026-09-18  
**Scope:** Local mock-mode baseline; no paid provider calls or external deployment  
**Result:** Verified

## Repository State

The repository is on `master` with no commits. Every workspace path is untracked and must be treated as user work:

```text
## No commits yet on master
?? .env.example
?? .github/
?? .gitignore
?? .vscode/
?? README.md
?? backend/
?? compose.yaml
?? deploy/
?? docs/
?? frontend/
```

`git diff --check` passed. No files were staged, committed, reset, reverted, or deleted.

## Toolchain

| Tool | Version |
|---|---|
| Python | 3.11.0 |
| Node.js | 24.18.0 |
| npm | 11.16.0 |
| Docker | 29.8.0 |
| Docker Compose | 5.5.1 |

## Executed Gates

| Gate | Command | Result |
|---|---|---|
| Worktree | `git status --short --branch` | Passed; no commits, all paths untracked |
| Whitespace | `git diff --check` | Passed |
| Migrations | `python -m alembic upgrade head` against temporary SQLite | Passed; `0003_context_optimization_control_loop (head)` |
| Backend | `python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90` | 159 passed; 91.95% coverage; 33.45s |
| Frozen evidence | `python -m scripts.generate_context_evidence --check` | Passed; no provider calls |
| Python dependencies | `python -m pip check` | Passed; no broken requirements |
| Frontend build/typecheck | `npm run build` | Passed; TypeScript and Vite; 3.72s |
| Frontend lint | `npm run lint` | Passed; Oxlint reported no issues |
| Frontend audit | `npm audit --omit=dev` | Passed; 0 vulnerabilities |
| Browser E2E | `npm run test:e2e` | 17 passed, 5 intentional skips; 30.0s |
| Compose | `docker compose config --quiet` | Passed |

The backend emitted one dependency warning:

```text
DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated;
use anyio.from_thread.BlockingPortal instead.
```

This warning originates in Starlette's test client, not CORA source.

## API and Trace Invariants

Existing tests establish:

- Every failed, retried, restored, and escalated attempt contributes to token, cost, and latency totals.
- Optimized-context grounding failure can restore original evidence and retry.
- Output truncation can trigger one bounded output-budget increase.
- Non-retryable provider failures escalate without a same-tier retry.
- High-risk and metadata-only requests bypass unsafe cache behavior.
- Failed and review-required runs do not report savings.
- Negative aggregate savings and individual loss cases remain visible.
- Mock metrics are labeled simulated demo data, and Copilot host-model use is excluded.
- Missing provider registration fails with a non-retryable structured provider error.

The browser suite exercised overview, routing escalation, context optimization,
benchmark methodology and loss disclosure, governance, judge demo, and failed-run
presentation. `frontend/test-results/.last-run.json` records `passed` with no failed
tests. Playwright retained no screenshots or traces because there were no failures.

## Frozen Evidence

- Routing corpus: `backend/data/benchmarks/cora-v1.json`.
- Context corpus: `backend/data/benchmarks/cora-context-v1.json`.
- Context result artifact: `backend/data/evidence/cora-context-evaluation-v1.json`.
- Simulated panel artifact: `backend/data/evidence/cora-simulated-panel-v1.json`.

All mock cost, token, quality, and latency values in these artifacts are simulated
demo data. They are not live provider measurements or authoritative invoices.

## Baseline Execution Note

The first attempted temporary-migration command contained an invalid PowerShell
backslash regular expression. Before exiting, Alembic applied the pending `0003`
migration to the configured default local database. That database was not reverted or
deleted because it is user data. The migration gate was then rerun correctly against
an isolated temporary database and passed from an empty schema through head.

## Independent Review

A read-only review found no Critical or High blocker for the local mock demo. Its
stale statements that Playwright had not run and that multi-provider dispatch lacked
contract coverage are superseded by the executed evidence above and
`backend/tests/test_provider_contract.py`.

Remaining production risks include incomplete webhook delivery, public deployment
bootstrap hardening, non-atomic distributed quotas/rate limits, process-local semantic
cache/reference state, and limited live-provider failure evidence. These do not block
A0 or A1 and remain assigned to later plan tasks.

## Reproduction

```powershell
Set-Location backend
$db = Join-Path $env:TEMP 'cora-migration-check.db'
$env:CORA_DATABASE_URL = "sqlite:///$($db.Replace('\','/'))"
.\.venv\Scripts\python.exe -m alembic upgrade head
Remove-Item Env:CORA_DATABASE_URL
Remove-Item $db -Force
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90
.\.venv\Scripts\python.exe -m scripts.generate_context_evidence --check
.\.venv\Scripts\python.exe -m pip check

Set-Location ..\frontend
npm run build
npm run lint
npm audit --omit=dev
npm run test:e2e

Set-Location ..
docker compose config --quiet
```