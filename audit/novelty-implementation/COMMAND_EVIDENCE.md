# Novelty Implementation Command Evidence

**Execution date:** 2026-09-19  
**Environment:** Windows; Python 3.11 project environment; Node/Vite/Playwright project toolchain; isolated Docker Compose project `cora-novelty-validation`.

The repository has an unborn `master`, no commit or `HEAD`, and untracked source files. This record therefore cannot cite an immutable commit. Generated artifacts use canonical hashes instead.

| Validation | Result |
| --- | --- |
| `python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90` | 420 passed, 3 skipped; 91.76% coverage; 129.81 s |
| Security and tenant focused tests | 47 passed |
| PostgreSQL correctness tests | 2 passed |
| Python SDK tests | 9 passed |
| TypeScript SDK tests | 8 passed |
| Frontend build | Passed |
| Frontend Oxlint | Passed |
| Full Playwright matrix | 31 passed, 4 intentional project skips; zero retries; 2.0 min |
| `judge-final-polish.spec.ts`, desktop Edge, `--repeat-each=20` | 80/80 checks passed; zero retries; 4.7 min |
| `python -m scripts.measure_vaeg_planner` | 360 samples; p50 0.4292 ms; p95 1.0243 ms; max 1.7074 ms; gate passed |
| `python -m scripts.generate_context_evidence --check` | Exit 0; 2.534 s |
| `python -m scripts.generate_superset_benchmark_evidence --check` | Exit 0; 3.592 s |
| `python -m scripts.generate_routing_policy_evidence --check` | Exit 0; 0.231 s |
| `python -m scripts.generate_vaeg_evidence --check` | Exit 0; 1.364 s |
| `python -m scripts.generate_vaeg_end_to_end_evidence --check` | Exit 0; 4.000 s |
| `python -m pip check` | No broken requirements |
| Frontend `npm audit --omit=dev` | 0 vulnerabilities |
| TypeScript SDK `npm audit --omit=dev` | 0 vulnerabilities |
| Alembic upgrade/downgrade/re-upgrade on fresh SQLite | `0012` -> `0011` -> `0012`; passed; temporary DB removed |
| Isolated PostgreSQL SLO at novelty freeze | Failed: p95 730.71 ms; 2% errors; later superseded operationally by the production-hardening run at p95 402.98 ms and 0% errors |
| Compose teardown | Exit 0; no `cora-novelty-validation` containers or volumes remained |

## Command Corrections and Boundaries

- An initial command named nonexistent module `scripts.generate_vaeg_mechanics_evidence`; it exited 1. The correct module is `scripts.generate_vaeg_evidence`, which subsequently passed.
- One migration attempt constructed the SQLite URL with an invalid PowerShell regex replacement. It reached an unrelated legacy database and failed to locate revision `0003_context_optimization_control_loop`; no migration was applied and the temporary path was removed. The corrected isolated `.Replace()` command passed the complete cycle.
- A prior migration test inherited `CORA_DATABASE_URL`; a clean-environment rerun passed. Environment contamination is not counted as product failure.
- Production TLS deployment was not run because `CORA_POSTGRES_TLS_DIR` material was unavailable.
- No repository-configured backend formatter, standalone linter, or static type-check command exists. Pylance found no diagnostics in the changed planner, graph, experiment, engine, or settings files; workspace severity-4 unused hints pre-existed.
- Every mock-mode cost, token, latency, quality, and savings metric is simulated demo data. VS Code Copilot host-model usage is excluded.
