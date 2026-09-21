# CORA Final Polish Plan

**Created:** 2026-09-19  
**Starting scores:** Hackathon 95/100, production 72/100, customer pilot 68/100  
**Rule:** Keep the 2% quality gate, every unfavorable fixture, all-attempt accounting, and simulated-data labels.

## Baseline

- No `AGENTS.md` applies; `.github/copilot-instructions.md` remains authoritative.
- Git has no commits and every workspace file is untracked. Existing content is user work and must not be reverted.
- Critical baseline gate passed: benchmark/core/security/backend target suite, frontend build/lint, and focused Judge/CORA Playwright (12 passed, 2 intentional skips).
- Current full evidence: 392 backend tests, 91.52% coverage; PostgreSQL tests pass; Python SDK 9; TypeScript SDK 8; Playwright 44 passes/56 project-condition skips, zero failures/retries; PostgreSQL p95 472.8 ms; healthy demo containers.
- Pre-polish visual baseline is the verified 19-image set under `audit/hackathon-final/artifacts/screenshots`. Two attempts to duplicate all screens under `audit/final-polish/baseline-screenshots` timed out in Playwright screenshot/font handling; no app error was observed.

## Exact Quality-Regression Diagnosis

Five evaluation fixtures miss the full-system relative-quality claim floor by 6%:

- `sup-eval-positive-compression`
- `sup-eval-redundant-json`
- `sup-eval-redundant-log`
- `sup-eval-redundant-tool`
- `sup-eval-redundant-conversation`

All are low-risk summarization with fixture `quality_threshold=0.75`. Large-original and large-compressed quality are 0.9867. Compression-only quality delta is 0.0. Full CORA selects `mock-small`, scores 0.9267, and correctly passes the task contract, but fails the separate preregistered 2% relative-to-large claim floor.

Therefore:

- The regression is **not destructive compression**.
- The regression is **not escalation penalty**; full CORA stops on the first small attempt.
- The quality gate and aggregation are behaving correctly.
- The missing behavior is a generic claim-eligible relative-quality policy that safely escalates after a contract-valid but claim-ineligible cheaper result.

## Implementation Decision

For full-system benchmark evaluation only, evaluate the candidate result against a preregistered large-original quality floor. When the candidate misses the 2% floor:

1. Retain and account for the cheaper attempt.
2. Record a quality-preservation rejection with reason and threshold.
3. Execute the safe large-tier fallback using the same accepted context representation.
4. Include fallback generation, verification, failed-attempt, and latency costs.
5. Mark compression accepted/refused independently from route-quality fallback.
6. Permit the aggregate claim only if every mandatory fixture passes or is safely refused/fallback-executed.

This does not alter customer request thresholds, fixture labels, model rubric scores, or the 2% gate. It does not hide any unfavorable case. It tests whether a full-system claim remains economically positive after paying for its quality guardrail.

## File Ownership

| Agent | Exclusive ownership | Shared contract requests |
|---|---|---|
| Benchmark/quality | `backend/app/optimization_benchmark.py`, superset generator/artifact, superset tests | None unless engine lacks an additive execution primitive |
| Visual system | `frontend/src/index.css`, new `frontend/src/styles/**`, logo/assets | No data contracts |
| Judge Mode | `frontend/src/JudgeDemo.tsx`, Judge CSS, Judge E2E | Uses existing run/evidence endpoints |
| Dashboard/viz | `frontend/src/App.tsx`, `App.css`, optional new `components/**`, API types | Additive benchmark fields only if needed |
| Accessibility | E2E accessibility/viewport tests; review-only fixes coordinated through owning frontend agent | No independent edits to shared CSS/TSX |
| Performance/release | Vite config, package scripts, release tests/audit artifacts | No retry enabling; no source behavior changes without lead review |
| Lead | shared backend API/engine/schemas, integration conflicts, final validation, docs/audit | Final authority |

No two implementation agents edit the same file concurrently.

## Execution Waves

### Wave 1 - Quality Policy

- Add full-system quality-floor fallback in the benchmark runner.
- Add per-fixture decision evidence: candidate quality, floor, rejection, fallback route, fallback cost, final quality.
- Add regression tests for all five prior tail cases and every existing unfavorable stratum.
- Regenerate benchmark evidence only after focused tests pass.

Exit: no mandatory fixture exceeds 2%, or it is explicitly refused and safely executed; costs include rejected attempts and fallback.

### Wave 2 - Product Structure And Design

Parallel non-overlapping slices:

- Visual tokens and reusable presentational primitives.
- Judge Mode five-act control surface, progress, reset, optional pause/step controls, trace timeline.
- Dashboard executive metrics, contribution decomposition, frontier, filters, trace explorer, and ROI calculator from actual data/user inputs.

Exit: build/lint and focused component/E2E checks.

### Wave 3 - Accessibility And Performance

- Semantic chart alternatives and tables.
- Text labels for status/tier indicators; no color-only information.
- Form validation, focus behavior, link affordances, keyboard-only Judge Mode, reduced-motion proof.
- Lazy-load chart-heavy views if measurable and safe.
- Preserve Judge proof <=892 ms target where environment variance allows.
- Reduce Playwright project-condition skips only when one test can meaningfully cover multiple viewports without multiplying stateful work.

Exit: five-view visual inspection, no console/network errors, keyboard/reduced-motion tests.

### Wave 4 - Final Verification

- Full backend coverage and PostgreSQL tests.
- SDKs, frontend build/lint/audit, Playwright zero retries.
- Benchmark freshness/reproduction and quality decision.
- Production Compose clean start, TLS, backup/restore, SLO.
- Judge Mode 10 consecutive runs with every duration/failure.
- Create all `audit/final-polish/**` reports and update required docs.

## Website Product Direction

One excellent accessible theme, not two incomplete themes:

- Near-black/navy control-plane foundation.
- Cyan/blue intelligence accent.
- Green only for verified/eligible value.
- Amber for uncertainty, escalation, and claim containment.
- Red only for failed execution.
- Display metrics in legible display numerals; monospace reserved for IDs, hashes, and code.
- Responsive information density with semantic tables or accessible table alternatives.
- Motion explains stage transitions and is interruptible/reduced-motion compatible.

## Judge Mode Acceptance

Five acts fit a 1280x720 presentation flow:

1. Problem and baseline.
2. Actual trace-driven CORA decision.
3. Baseline/CORA evidence and all-attempt costs.
4. Quality-risk refusal or fallback as a trust feature.
5. Claimable impact, reproducibility, integrations, and limitations.

Controls: Run, reset, optional pause/resume, step selection, visible progress. No success values hard-coded in React.

## Claim Decision

Permit the full-CORA simulated claim only when:

- all mandatory fixtures remain within 2%, or a generic policy rejects the candidate and executes a safe fallback;
- every attempt and guardrail cost is included;
- failures remain in denominators;
- evidence checks reproduce exactly;
- confidence intervals and evidence type remain visible.

Otherwise keep suppression and make it central to the trust story.

## Non-Goals

- No live-provider or customer claim.
- No threshold weakening or fixture removal.
- No external dependency installed without review.
- No frontend rewrite.
- No automatic 100/100 score.
- No broad production architecture change for visual polish.
