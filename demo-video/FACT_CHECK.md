# CORA Demo Video Fact Check

**Checked:** 2026-09-21
**Evidence boundary:** The financial, model, token, latency, and quality results are simulated demo data from frozen benchmark artifact `cora-superset-evaluation-v1` version 1.1.0. They are not live-provider invoices, customer-production evidence, or human ratings. VS Code Copilot host-model usage is excluded.

## Approval Table

| Video statement | Repository source | Verified value | Evidence type | Approved |
| --- | --- | ---: | --- | --- |
| CORA is an AI inference control plane that optimizes context, chooses an eligible model path, verifies results, and escalates or refuses when gates fail. | `docs/HACKATHON_SUBMISSION.md`; `backend/app/engine.py` | Implemented control loop | Implementation plus tests | Yes |
| CORA is for AI application developers, platform/infrastructure teams, multi-model operators, and organizations managing material inference cost with quality requirements. | `docs/HACKATHON_SUBMISSION.md`; `docs/STARTUP_PILOT.md` | Defined audience | Product positioning | Yes |
| CORA minimizes modeled cost per verified successful task, not tokens alone. | `docs/BENCHMARK_RESULTS.md`; artifact `metrics.objective` | `cost_per_verified_success` | Frozen simulated benchmark | Yes, with “modeled” |
| Full CORA achieved a 26.78% modeled reduction in cost per verified success versus large-original. | `backend/data/evidence/cora-superset-evaluation-v1.json`, `metrics.claimable_full_cora_vs_large_original_savings` | 26.78% | Frozen simulated benchmark, 18 fixtures | Yes, only with the full evidence label |
| The final result had zero maximum fixture quality regression. | Same artifact, `metrics.quality_regression_gate.observed_maximum_fixture_quality_regression` | 0% | Frozen simulated benchmark | Yes; say “final” or “after fallbacks” |
| Five lower-cost candidates missed the quality floor and triggered paid safe fallbacks. | Same artifact, `metrics.quality_guard` | 5 fallbacks; $0.006676 fallback cost | Frozen simulated benchmark | Yes |
| Candidate, verification, retry, escalation, and fallback costs remain in totals. | Same artifact, `metrics.component_costs`; `docs/HACKATHON_SUBMISSION.md` | Failed/retry/escalation cost $0.00191190; fallback cost $0.00667600 | Artifact plus implementation tests | Yes |
| The redundant JSON example moved from 459 to 288 context tokens. | Same artifact, `curated_scenario_evidence[0]` | 459 to 288; 171 fewer | Actual local optimizer execution; downstream model metrics simulated | Yes, with “frozen simulated benchmark example” visible |
| The JSON optimizer preserved the measured fixture quality after fallback. | Same artifact, `curated_scenario_evidence[0]` | 0.9867 versus 0.9867 | Simulated downstream quality | Yes, with simulated label |
| Judge Mode passed 20/20 consecutive recorded runs. | `audit/final-polish/FINAL_REPORT.md` | 20/20, zero retries | Archived final-polish browser evidence | Yes, if used as dated evidence; omit from narration |
| The final-polish backend gate passed 394 tests at 91.63% coverage. | `audit/final-polish/FINAL_REPORT.md` | 394 passed, 3 skipped; 91.63% | Archived final-polish test run | Yes, only as historical report evidence |
| The current backend suite passes. | Fresh `python -m pytest --cov=app` execution | 442 passed, 3 skipped; 92% coverage (8,607 statements, 702 missed) | Current local test execution | Yes; omit from narration |
| Frontend build and Oxlint pass. | Fresh `npm run lint`; `npm run build` | Passed; 2,427 modules transformed | Current local build validation | Yes |
| Current frontend browser suite passes. | Fresh `npm run test:e2e` | 34 passed, 8 intentional skips, 0 failures | Current local Microsoft Edge/Playwright validation | Yes; omit from narration |
| Python SDK passes 9/9. | Fresh SDK test execution with `PYTHONPATH=src` | 9/9 | Current local test execution | Yes; omit from narration |
| TypeScript SDK passes 8/8. | Fresh `npm test` | 8 passed, 0 failed/skipped | Current local test execution | Yes |
| The production-posture containers were healthy in final-polish validation. | `audit/final-polish/PERFORMANCE_REPORT.md`; `audit/COMMAND_EVIDENCE.md` | Backend/frontend/PostgreSQL healthy with TLS 1.3 | Archived local validation | Yes, as dated local evidence only |
| CORA exposes an OpenAI-compatible API, Python SDK, TypeScript SDK, MCP tools, and provider/plugin contracts. | `docs/HACKATHON_SUBMISSION.md`; implementation directories | Implemented | Repository implementation and tests | Yes; do not imply official Microsoft product integration |
| VAEG/learned routing is a completed product advantage. | `audit/novelty-implementation/FINAL_REPORT.md`; `research/vaeg/NOVELTY_GATE.md` | Promotion false; 0 decision differences and 0% improvement | Research-only experiment | **No** |
| CORA is customer-production ready. | `docs/KNOWN_LIMITATIONS.md`; `audit/final-polish/FINAL_REPORT.md` | Explicitly not established | Limitation | **No** |

## Reproduction Record

Run from the repository root with the existing environment:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_superset_benchmark_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_context_evidence --check
.\.venv\Scripts\python.exe -m pytest
```

Results reverified on 2026-09-21:

- Both frozen evidence checks exited successfully without changing the artifacts.
- Current backend suite: 442 passed, 3 skipped.
- Current backend coverage: 92% across 8,607 statements, with 702 missed.
- Current Python SDK: 9 passed.
- Artifact: 26.78% claimable modeled reduction; five paid fallbacks; 0% observed maximum fixture regression; 459 to 288 tokens for `sup-eval-redundant-json`.
- Current TypeScript SDK: 8 passed, 0 failed, 0 skipped.
- Current frontend: Oxlint and production build passed.
- Current frontend browser suite: 34 passed, 8 intentional skips, 0 failures.

## Required Spoken/Visible Qualification

Use this exact sentence before or with the headline result:

> On CORA's frozen simulated benchmark, the full system achieved a 26.78 percent modeled reduction in cost per verified success with zero final quality regression.

Keep one of these labels visible whenever benchmark values appear:

- `Frozen simulated benchmark`
- `Simulated demo data - not live-provider invoices or customer-production evidence`

## Prohibited Claims

- CORA guarantees savings.
- CORA saves every company 26.78%.
- The figures come from customer invoices or live providers.
- CORA is customer-production ready, security certified, patented, patent-pending, first, or proven at scale.
- VAEG or learned routing has passed promotion; it remains research-only and disabled by default.
- CORA is a Microsoft product or has an official Microsoft integration.

## Recording Decision

**Approved to record:** Yes, using deterministic Judge Mode and the frozen artifact, with all simulated-data labels visible. Do not show unfinished VAEG research as a completed feature. Do not use test-count claims in the two-minute narration.