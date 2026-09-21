# CORA Remediation and Evidence Report

**Date:** 2026-09-17  
**Baseline:** [CORA_REVIEW_REPORT.md](CORA_REVIEW_REPORT.md)  
**Live or paid calls:** None  
**Assessment rule:** Scores reflect observed evidence. They are not set to 10 by assertion.

## Executive outcome

CORA is now a **Strong hackathon MVP** in local mock mode and remains a
**Prototype** as a startup foundation. The confirmed tenant-isolation, retention,
failed-result presentation, route-cost, sparse-history, failed-call accounting,
benchmark leakage, and CI/reproducibility defects have been remediated and tested.

The work was split across three independent read-only agent reviews before
implementation: security/privacy, routing/evaluation science, and UX/delivery.
Their proposals were integrated only after focused tests could falsify each change.

CORA is not honestly 10/10 yet. The locked evaluation simulation now reports a
cost loss rather than being tuned to win. Real ROI, independent quality preservation,
and production reliability still require authorized workloads and live evidence.

## Implemented remediation

### Security and privacy

- Quota and policy reads/writes now verify tenant ownership in
  [database.py](../backend/app/database.py) and [main.py](../backend/app/main.py).
- Two-tenant tests prove cross-tenant admins receive 404 for all four operations.
- `metadata_only` now redacts the actual persisted `_prompt_preview` key in
  [privacy.py](../backend/app/privacy.py).
- Restricted retention is applied before exact and semantic cache writes in
  [engine.py](../backend/app/engine.py), preventing unredacted PII cache content.
- Azure mode cannot silently fall back to mock. Live provider modes require API
  authentication and a bootstrap key of at least 24 characters in
  [settings.py](../backend/app/settings.py).
- The bootstrap API key is stored only as a SHA-256 hash through
  `RunStore.ensure_bootstrap_api_key`.

### Routing and agent behavior

- Route scoring recursively prices the complete remaining escalation suffix.
- Pass probabilities blend versioned priors with configured model history, quality
  threshold, and risk.
- Persisted task/risk/tier outcomes update routing only after 20 samples, avoiding
  sparse-history overfitting.
- Benchmarks explicitly use versioned priors rather than accumulated demo history,
  preserving reproducibility.
- Request-scoped `required_terms` and `prohibited_terms` create customer-defined
  deterministic verification policy. Failed policy checks participate in normal
  escalation.
- Unresolved high-risk attempts terminate as `REVIEW_REQUIRED` with no answer or
  savings comparison, creating an explicit human-review boundary.

### Economics and telemetry

- Provider-error attempts reserve estimated input tokens and cost instead of
  recording zero. `token_source` and `cost_source` expose provenance.
- Failed runs have no baseline comparison and cannot claim savings.
- Successful-run baselines use observed final-output volume rather than a fixed
  80/180-token output estimate.
- Dashboard aggregates retain all actual attempt cost but compare only against
  successful-run baselines. Cost per success therefore includes failure overhead.
- The benchmark metric is named `quality_adjusted_savings`, not
  `verified_savings`.

### Evaluation integrity

- Evaluator configuration now controls which results are emitted; unknown evaluator
  names fail configuration loading.
- Fixed tier rubric scores are available only in simulation mode.
- Live generative routing without an independent evaluator fails closed instead of
  presenting a simulated score as measured quality.
- Mock exact-answer outcomes use a stable fixture/model hash and configured tier
  probability. `expected_route` is no longer consumed to generate correctness.
- API benchmark requests default to the 16 locked evaluation fixtures. Development
  and all-fixture modes remain explicit options.
- Locked cases are not tuned after seeing the result.

### UX and presentation

- Failed and review-required runs show `No verified response` with failure styling.
- Savings UI is absent when no verified result exists.
- Headline labels distinguish estimated successful-run economics, token-volume
  change, and evaluated quality.
- Benchmark and judge views say `Deterministic scenario simulation`, show the active
  dataset split, and label quality as simulated.
- The judge E2E test waits for both completed proof results rather than static footer
  text.
- A controlled-failure E2E test enforces no verified/savings presentation.
- A keyboard skip link and alert semantics were added.

### Delivery and reproducibility

- [ci.yml](../.github/workflows/ci.yml) gates migration, at least 90% backend
  coverage, frontend build/lint/audit, Edge E2E, and Compose parsing.
- [constraints.txt](../backend/constraints.txt) pins the full installed backend
  dependency closure; pip dry-run resolution succeeds.
- Playwright uses dedicated ports and a unique temporary database per invocation,
  eliminating order-dependent adaptive-routing tests.
- Vite splits chart, React, icon, and application code. The build no longer emits a
  large-chunk warning.

## Current validation

| Check | Result |
|---|---|
| Backend focused security/cache | 11 passed |
| Routing/accounting/intelligence | 19 passed |
| Evaluator/config/live benchmark | 14 passed |
| Benchmark/API/agent integrity | 19 passed |
| Customer verifier/review/API | 22 passed |
| Live fail-closed configuration | 22 passed |
| Complete backend with coverage | **92 passed, 92.11% coverage** |
| Frontend production build | Pass; largest chunk 381.53 kB, no warning |
| Oxlint | Pass; zero warnings or errors |
| Complete Playwright matrix | **14 passed, 4 intentional project skips** |
| Pinned constraints dry run | Pass; no install performed |
| Docker Compose parsing | Pass |
| Docker runtime | Blocked; Docker Desktop Linux engine pipe was unavailable during final validation |
| GitHub-hosted CI | Workflow created, not executed because the repository has no commit/remote evidence |

## Locked evaluation result

The API default is now the 16 locked evaluation scenarios:

| Strategy | Success | Simulated quality | Cost | Tokens | Latency | Escalation |
|---|---:|---:|---:|---:|---:|---:|
| Large only | 100% | 99.50% | $0.00465480 | 1,110 | 650.00 ms | 0% |
| Small only | 18.75% | 40.70% | $0.00023685 | 556 | 67.50 ms | 0% |
| Static | 43.75% | 83.76% | $0.00332405 | 2,235 | 282.50 ms | 0% |
| CORA | 100% | 98.96% | $0.00512205 | 3,023 | 503.75 ms | 62.50% |

Quality retention is 99.46%, but raw cost savings are **-10.04%** and
quality-adjusted savings are **-9.98%**. There are four loss cases and two direct
large cases.

This result falsifies the current simulated savings hypothesis. It is retained
because a benchmark that is required to favor CORA is not evidence. The next science
task is to improve routing using development cases or independent training data,
freeze the policy, and evaluate once on untouched cases.

## Blinded simulated LLM proxy panel

Four independent subagents reviewed anonymous A/B outputs under enterprise-owner,
applied-science, responsible-AI, and enterprise-buyer personas. Strategy identities
were held in a separate sealed key until all 128 ratings were complete. These are
LLM proxies acting as simulated reviewers, **not human annotations**.

| Measure | Result |
|---|---:|
| Proxy annotators | 4 |
| Human annotators | 0 |
| Live/paid provider calls | 0 / 0 |
| Candidate rating units | 32 |
| Individual ratings | 128 |
| Fleiss' kappa, binary pass | 0.6952 |
| Pairwise binary agreement | 89.58% |
| Large-only strict-majority passes | 12/16 (75%) |
| CORA strict-majority passes | 12/16 (75%) |
| Large-only mean proxy quality | 82.53% |
| CORA mean proxy quality | 82.16% |
| Large-only cost / majority pass | $0.00038790 |
| CORA cost / majority pass | $0.00042684 |
| Proxy quality retention | 99.55% |
| Panel-adjusted simulated savings | **-9.99%** |

The panel catches defects hidden by the built-in mock rubric, especially unusable
rewriting outputs and disagreement on summarization and unsupported ad claims. Both
generated invoice totals reconcile exactly to telemetry, but this is a consistency
test only: the invoice is generated from the same simulated usage, is not independent,
and is not provider billing evidence.

Versioned ratings are stored in
[cora-simulated-panel-v1.json](../backend/data/evidence/cora-simulated-panel-v1.json),
aggregation is implemented in [simulated_study.py](../backend/app/simulated_study.py),
and the API/UI/MCP surfaces preserve all simulation labels.

## Evidence-based hackathon rescore

| Criterion | Before | Current | Why it is not 10 yet |
|---|---:|---:|---|
| Problem importance | 9 | **9** | No permissioned customer workload or invoice-reconciled ROI. |
| Innovation | 7 | **9** | Customer verifier-driven escalation and review boundaries are implemented, but differentiation is not validated against gateways on real traffic. |
| Technical execution | 8 | **9** | 92 tests, CI, reproducibility, security fixes, and clean builds; hosted CI and Docker runtime remain unobserved. |
| Agentic behavior | 7 | **9** | Recursive closed loop plus outcome adaptation; no production calibration or online promotion controls. |
| AI/token-waste alignment | 8 | **9** | Honest output baselines and failed-call reservations; no invoice reconciliation. |
| Demonstrable impact | 6 | **7** | A blinded multi-proxy study now measures agreement and cost per majority pass, but it still shows a cost loss and has no live evidence. |
| Quality preservation | 5 | **8** | Four blinded proxy perspectives expose rubric defects with substantial agreement; there are still zero human ratings and no independent live study. |
| Reliability | 7 | **8** | Better accounting, deterministic E2E, CI definition; no Docker rehearsal, load test, or provider fault campaign. |
| Responsible AI | 6 | **9** | Retention fixes, fail-closed live posture, review state, and a strict safety proxy are implemented; no real human review-resolution workflow or formal threat model. |
| User experience | 8 | **9** | Failure semantics and accessibility basics fixed; no external usability/accessibility study. |
| Presentation clarity | 8 | **9** | Simulation and split labels are explicit, including negative results; live/demo story still lacks real evidence. |
| Microsoft-wide applicability | 8 | **9** | Azure/MCP/OpenAI boundaries and customer policy are concrete; no Foundry comparison deployment or internal adoption evidence. |

## What would qualify for 10/10

1. Obtain written permission for a real, non-confidential workload and IP usage.
2. Pre-register success, quality, cost, latency, and loss-case metrics.
3. Create human-reviewed references with blinded dual annotation and adjudication.
4. Freeze routing/evaluators using development data only.
5. Run large-only, small-only, static, Foundry Model Router, and CORA on untouched
   evaluation traffic with multiple repetitions.
6. Reconcile provider request IDs and token usage against invoices; include failed,
   verifier, retry, and escalation calls.
7. Publish confidence intervals, quality deltas, negative savings, and raw per-case
   artifacts that contain no customer data.
8. Execute CI, two clean Docker rehearsals, provider fault injection, accessibility
   audit, and a defined load test.
9. Complete threat modeling, cross-tenant authorization testing for every endpoint,
   and external security review.
10. Demonstrate the result with a design partner or Microsoft workload owner who can
    confirm the business outcome and integration value.

## Remaining engineering priorities

1. Improve the development-only routing policy, then evaluate once on untouched
   locked cases; do not tune against the current loss.
2. Add a durable human-review queue, assignment, resolution, and audit workflow for
   `REVIEW_REQUIRED` runs.
3. Add provider request IDs, authoritative usage import, atomic budget reservation,
   and invoice reconciliation.
4. Complete OpenAI compatibility with verified-streaming semantics, cancellation,
   standard errors, and tool-schema validation.
5. Replace SQLite and process-local state with PostgreSQL/shared state before any
   multi-instance pilot; add rate limits, OIDC, immutable audit export, and load tests.

## Final recommendation

**Hackathon: GO as a Strong hackathon MVP**, demonstrating the real loop and the
negative locked result honestly. Lead with customer-specific verification and
governance, not a savings percentage.

**Startup pilot: NO-GO; maturity remains Prototype.** A permissioned shadow study can
begin after legal/IP clearance, human evaluation design, and authoritative metering.
Do not allow CORA to make production routing decisions until that evidence exists.
