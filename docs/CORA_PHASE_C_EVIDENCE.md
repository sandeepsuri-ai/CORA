# CORA Phase C Integration Evidence

**Date:** 2026-09-18  
**Scope:** C1 through C5  
**Status:** Verified

## Delivered

| Task | Result |
|---|---|
| C1 | Typed Python sync/async SDK, cancellation, errors, SSE, PEP 561 wheel |
| C2 | Typed Node/browser Fetch SDK, AbortSignal/timeouts, incremental SSE |
| C3 | Supported Chat/Responses parameter and stream conformance; canonical MCP tools |
| C4 | Persistent tenant/project/version-scoped conservative semantic cache with current verification |
| C5 | Durable replay, metered shadow, salted A/B assignment, outcomes, stop/rollback, and UI |

Semantic reuse permits only exact hashed meaningful-token signatures after removing
the filler words `please`, `kindly`, and `thanks`; arbitrary high-overlap token
changes are rejected. Exact and semantic candidates pass current mandatory
verification before a zero-cost hit is returned. Rejections fall through to normal
generation and do not claim cache savings.

Experiment assignment keys are salted and hashed, committed before provider
execution, and unique per experiment epoch. Rollback rotates the private salt and
routes new and previously seen raw keys to the control arm without rewriting prior
evidence. Outcomes expose each attempt cost and the engine's all-attempt total.
No winner or statistical significance is inferred (`null`) from prototype samples.

## Final Verification

| Gate | Result |
|---|---|
| Backend | 308 passed; 0 failed; 0 skipped |
| Backend coverage | 91.52%; 6,310 statements, 535 missed |
| Backend warning | One upstream Starlette/AnyIO `BlockingPortal` deprecation warning |
| Python SDK | 9 passed; compileall clean |
| TypeScript SDK | Build clean; 8 passed; production audit 0 vulnerabilities |
| Frontend | Build and Oxlint clean; production audit 0 vulnerabilities |
| Playwright | 25 passed; 11 project-specific intentional skips; 0 failed |
| Migrations | Blank and staged-from-`0003` databases reached `0005` with expected schema |
| Frozen context evidence | Reproducibility check passed |
| Dependencies | `pip check` passed |
| Compose/whitespace | Configuration and `git diff --check` passed |

Desktop/mobile experiment screenshots were inspected. Lifecycle actions, arm
metrics, empty state, and mobile controls render without overlap or horizontal
overflow.

All provider metrics in this verification are simulated demo data from mock mode.
No live provider call was made. VS Code Copilot host-model usage is excluded from
CORA cost and savings claims.

## Independent Audit

The post-fix C4-C5 reviewer returned GO with zero Critical, High, or Medium
findings. Earlier observations led to rollback salt rotation, explicit per-attempt
cost evidence, corrupt-arm failure handling, mandatory-verifier confidence,
meaningful-token cache equivalence, and an eight-thread reservation test. Disputed
claims were directly tested: retention mode changes exact keys, and engine totals
already include every attempt.

## Residual Risks

- Live and multi-provider chaos/error coverage remains a production gate.
- SQLite is a prototype persistence layer; D1 owns PostgreSQL, encrypted object
  storage, concurrency hardening, and durable retained-content lifecycle.
- Webhook delivery workers/DLQ, distributed rate limiting, and certified retention
  enforcement remain D-phase work.
- Automated experiment significance, winner promotion, and learned routing remain D5.