# CORA Phase A Integration Evidence

**Date:** 2026-09-18  
**Scope:** A0 through A8  
**Status:** Verified

## Completed Tasks

| Task | Result |
|---|---|
| A0 | Reproducible baseline documented in `CORA_BASELINE_EVIDENCE.md` |
| A1 | Provider contract and registry extracted |
| A2 | Plugin contracts, manifests, no-ops, and deterministic registry |
| A3 | Built-in optimizer, verifier, router-feature, and reference-store registrations |
| A4 | Full expected-path candidate graph and cost decomposition |
| A5 | Scoped selective references with TTL, deletion, and tamper detection |
| A6 | Frozen six-arm superset benchmark protocol and unfavorable corpus |
| A7 | Deterministic API-backed judge proof |
| A8 | Typed frontend API client and decision evidence UI |

## Sub-Agent Ownership

| Wave | Task | Owned paths |
|---|---|---|
| 2 | A2 | `backend/app/plugins/`, `test_plugin_contracts.py` |
| 3 | A3 | optimizers, verification, intelligence, reference store, `test_builtin_plugins.py` |
| 4 | A4 | execution planning, benchmark metrics, `test_joint_planning.py` |
| 4 | A5 | reference store, optimizer base, `test_reference_store_hardening.py` |
| 4 | A6 | benchmark datasets, optimization benchmark, `test_superset_benchmark.py` |
| 5 | A7 | JudgeDemo files and `a7-demo.spec.ts` |
| 5 | A8 | frontend API, App files, and `a8-ui.spec.ts` |

Shared files including `engine.py`, schemas, transports, settings, documentation,
and integration tests remained primary-orchestrator owned.

## Final Verification

| Gate | Result |
|---|---|
| Backend | 203 passed; 92.75% coverage; 34.36s |
| Backend warning | One upstream Starlette/AnyIO deprecation warning |
| Six scenario suite | 47 focused tests passed |
| Frozen benchmark | Determinism test passed twice independently |
| Frozen evidence | Reproducibility check passed |
| Python dependencies | `pip check` passed |
| Frontend build/typecheck | Passed |
| Oxlint | Passed, no issues |
| npm production audit | 0 vulnerabilities |
| Playwright | 23 passed, 9 intentional project skips, 0 failed |
| Compose | Configuration valid |
| Whitespace | `git diff --check` passed |

All results are local mock-mode evidence. Mock costs, token counts, latency, and
quality are simulated demo data. No paid provider call or external deployment was
performed.

## Required Scenarios

1. Repetitive context optimizes and verified work can stay on the small model.
2. Information-loss attribution restores original context and retries.
3. Semantic verification failure escalates to a stronger model.
4. Exact/high-risk/no-benefit content bypasses optimization with a reason.
5. Negative savings remain visible and are not quality-adjusted toward zero.
6. Missing optional plugins return degraded readiness and no-op fallbacks preserve valid work.

The judge page directly demonstrates scenarios 1, 3, 4, 5, and 6-related
provenance. Its frozen response currently has no information-loss failure, so it
states that scenario 2 is not observed rather than fabricating an event. Scenario 2
is executable and covered in the backend recovery suite.

## Independent Audit

The independent reviewer found two actionable blockers:

- Cross-origin authenticated PUT requests were excluded by CORS.
- OpenAI chat `temperature` was accepted but not propagated.

Both were fixed. CORS now permits current GET/POST/PUT routes and Authorization,
Content-Type, and X-API-Key headers. Temperature now flows through
`RunConstraints` into Azure and generic OpenAI-compatible provider payloads.
Focused CORS/OpenAI/provider/governance tests passed, followed by the final
203-test backend gate.

The review's frontend-type and fixture-count observations were stale: the extracted
`RunResult` already includes execution plan, recovery, cost, and provenance fields;
the new superset corpus intentionally contains 17 fixtures (4 development and 13
evaluation), while the original routing corpus remains 24 fixtures.

## Residual Risks

- Webhook delivery, distributed rate limits, live-provider chaos coverage, and
  durable encrypted storage remain later-phase work.
- Streaming error/backpressure and full JSON Schema conformance remain Phase C.
- The local reference store is process-local and not encrypted at rest.
- Browser tests intentionally skip duplicate assertions by project; desktop/mobile
  coverage is explicit in each skip reason.