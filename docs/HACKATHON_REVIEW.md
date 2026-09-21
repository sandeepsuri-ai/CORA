# CORA Hackathon Review

**Review date:** 2026-09-18  
**Reviewer posture:** Senior software architect, applied scientist, product designer, and Microsoft Hackathon judge  
**Application code changed:** Yes, approved context-optimization plan implemented  
**Paid model calls or deployments:** None  
**Evidence basis:** Current source and configuration, 155 passing backend tests, three migrations, TypeScript production build, Oxlint, npm audit, 22 Playwright project cases, frozen four-arm evidence, isolated mock workflows, and desktop/mobile browser inspection.

No paid model calls were made. All mock-mode metrics are simulated demo data. Costs, tokens, latency, model quality, panel ratings, and benchmark outcomes under mock mode are not provider measurements. VS Code Copilot host-model use is outside CORA telemetry and is not included in savings.

## Context optimization implementation update

The approved deterministic context-optimization control loop is implemented. CORA
profiles original content, inspects compression safety, generates and ranks complete
execution plans, applies provider-neutral optimizers, propagates explicit output and
reasoning budgets, verifies against immutable original evidence, attributes failures,
and executes only approved bounded recovery actions through one global cost/latency/
attempt ledger.

The frozen `cora-context-v1` corpus contains 8 development and 16 evaluation fixtures.
Its four arms are large-original, large-compressed, CORA-original, and full CORA. The
reproducible 64-row artifact is `backend/data/evidence/cora-context-evaluation-v1.json`;
all values are labeled simulated demo data. Context references are tenant/project
scoped, retention-aware, TTL-bound, and audited without logging content or reference
IDs. Image input is bounded by decoded bytes and pixels before loading.

Current gates: 155 backend tests pass at 92.00% line coverage; frontend build and Oxlint pass; Playwright has
17 passes and 5 intentional project skips; Alembic reaches
`0003_context_optimization_control_loop`; the backend wheel contains runtime optimizers
and evidence tooling; Compose configuration and npm production audit pass. Docker
runtime smoke testing remains blocked because the Docker Desktop daemon is unavailable.

## 1. Executive verdict

**Readiness rating: Demo-ready with critical caveats.**

CORA is a real, working hackathon MVP with a bounded agentic control loop. It profiles a request, filters models, estimates the cost of an escalation path, selects a model, generates a response, applies task-specific verification, escalates when verification fails, stops at explicit limits, and persists an auditable trace. The isolated easy, escalation, safe-failure, budget, structured-output, and benchmark workflows all work.

The strongest differentiator is not generic model routing. It is **verification-driven routing with explicit cost and policy accounting per verified outcome**. That is relevant to the Zero Waste AI challenge and stronger than a static cheapest-model gateway.

The submission is not yet a strong savings proof. A fresh isolated run of the locked 16-case scenario evaluation reports **-9.84% raw cost savings and -9.79% quality-adjusted savings**, meaning CORA costs more than large-only in the current simulation. Retaining that result is scientifically responsible, but measurable impact remains unproven. The project should lead with the working control loop and honest falsification, not claim net savings.

The most urgent demo defect is state leakage. Historical outcomes change the judge proof after repeated rehearsals. In the shared application database, the page promised `small fails -> medium passes` but displayed only `mock-medium passed`. The isolated E2E suite starts from a fresh database and therefore did not catch this rehearsal failure.

**Go/no-go:**

- **Go** for a local mock-mode demo after fixing or operationally isolating the judge proof.
- **No-go** for a live Azure demo using the current deployment script. Its Azure mode omits authentication settings that application startup requires.
- **No-go** for production or customer traffic. Quality evidence, authoritative billing, rate enforcement, durable infrastructure, and security operations are incomplete.

## 2. Current implementation summary

### Complete and working in local mock mode

| Area | Current implementation and evidence |
|---|---|
| Request contract | Bounded prompt/context, eight task families, quality, cost, latency, attempts, format, tools, tier/provider, customer-term, retention, and strategy controls in [schemas.py](../backend/app/schemas.py). |
| Task profiling | Keyword task inference, complexity, risk, grounding need, output format, and token estimates in `profile_request` in [engine.py](../backend/app/engine.py). |
| Eligibility | Filters model health metadata, allowed tiers/providers, task support, context, tool flag, projected cost, and average latency in `filter_models`. |
| Routing | `rank_models` recursively prices the remaining tier suffix using pass probabilities. Priors incorporate configured history, quality threshold, and risk; persisted outcomes participate only after 20 samples in [intelligence.py](../backend/app/intelligence.py). |
| Providers | Deterministic mock, Azure OpenAI, generic OpenAI-compatible, and registry dispatch boundaries in [engine.py](../backend/app/engine.py). |
| Agent loop | Explicit receive, profile, filter, select, generate, verify, escalate, pass, complete/review/fail states in `CoraEngine.run`. Attempts are bounded to three. |
| Verification | Config-selected checks for non-empty output, object shape, labels, fields, customer terms, business rules, length, lexical grounding, exact match, numeric assertion, and simulated rubric scoring in [verification.py](../backend/app/verification.py). |
| Accounting | Per-attempt token/cost/latency, failed-call reservations, provenance fields, successful-run baseline, and complete failed/escalated-attempt totals. |
| Persistence | Normalized SQLite runs, attempts, verifiers, traces, cache, profiles, model snapshots, tenants, projects, keys, quota, policy, usage, audit, replay, benchmarks, webhooks, and events in [database.py](../backend/app/database.py). |
| API | FastAPI routes for agent runs, evaluation, models, benchmark, summary/history, governance, replay, webhooks/events, live readiness, and OpenAI-shaped endpoints in [main.py](../backend/app/main.py). |
| Frontend | Responsive overview, playground, benchmark, registry, governance, About, and focused `/demo` route in [App.tsx](../frontend/src/App.tsx) and [JudgeDemo.tsx](../frontend/src/JudgeDemo.tsx). |
| Integrations | Five MCP tools in [mcp_server.py](../backend/app/mcp_server.py) and basic `/v1/chat/completions`, `/v1/responses`, and `/v1/models` compatibility in [openai_compat.py](../backend/app/openai_compat.py). |
| Delivery | Backend/frontend Dockerfiles, nginx proxy, Compose health dependency, Alembic migrations, pinned backend constraints, and GitHub Actions workflow. |

### Partial

| Area | Limitation |
|---|---|
| Live Azure operation | Adapter code and mocked tests exist, but no authorized live call was observed. Ordinary live generative tasks fail closed because no independent evaluator is wired into `CoraEngine.run`. |
| Tool use | Model metadata and request filtering expose tool support, but provider requests do not execute supplied tools. The OpenAI layer can fabricate a tool-call envelope from the generated answer rather than perform tool orchestration. |
| JSON Schema | `json_schema` currently verifies that output is a dictionary. It does not validate a caller-supplied JSON Schema, field types, enums, or additional properties. |
| Grounding | Uses lexical overlap at a fixed threshold. It does not establish entailment, citation correctness, or factual support. |
| Model health | Configured model health and process-local circuit state are used. There is no active per-deployment health/latency/price feed in route scoring. |
| OpenAI compatibility | Basic request/response/SSE shapes work. Streaming begins after the full provider response; `temperature` and `max_tokens` are validated but not propagated through CORA generation. |
| Governance | Tenant-scoped keys, roles, quotas, and policy work in tests. Quota check and usage record are not atomic, and there is no requests-per-second rate limiter. |
| Live benchmark | Actual Azure usage and wall-clock latency paths exist. The frontier deployment also judges generative outputs, so judge independence is not guaranteed. Error/fault coverage is limited. |

### Mocked or hardcoded

- The default three model tiers, outputs, prices, latency, pass rates, and token estimates are simulated from [models.json](../backend/config/models.json) and `MockProvider`.
- Generative mock quality is fixed by tier: small `0.78`, medium `0.88`, large `0.96`.
- Mock fixture outcomes use a stable hash of fixture and model against configured success probability. This is reproducible scenario simulation, not model evaluation.
- Per-run large-only comparisons are counterfactual estimates priced at the observed CORA output volume; they are not executed baselines.
- The proxy panel in [cora-simulated-panel-v1.json](../backend/data/evidence/cora-simulated-panel-v1.json) is a static artifact with four LLM proxy personas, zero humans, and zero live calls.
- Proxy "invoice reconciliation" is generated from the same simulated telemetry and is explicitly non-authoritative.

### Missing, unused, or incomplete contracts

- No independent evidence that CORA saves money on real or held-out model traffic.
- No human-rated quality set, inter-rater adjudication, or production calibration study.
- No webhook dispatcher, signature, retry/backoff, delivery log, or dead-letter handling. Only subscriptions and queued events exist.
- No human-review queue or resolution workflow behind `REVIEW_REQUIRED`.
- No authoritative provider request IDs, invoice import, or reconciliation.
- No retention TTL/deletion worker, legal hold, or provider-side retention enforcement.
- No PostgreSQL/shared cache/shared circuit state, load evidence, or multi-instance safety.
- No commit history or hosted CI run is available. Current Git state contains 10 untracked paths and no commits.
- `BenchmarkFixture.expected_route` remains in the dataset as documentation but is no longer consumed by mock generation.
- `expected_calibration_error` is implemented but not reported or used as a route promotion gate.

## 3. Test and build results

### Commands and outcomes

| Command or check | Result |
|---|---|
| `backend\.venv\Scripts\python.exe --version` | Python 3.11.0. |
| `node --version` / `npm --version` | Node v24.18.0; npm 11.16.0. |
| `docker --version` | Docker CLI 29.8.0. |
| `backend\.venv\Scripts\python.exe -m pip check` | Pass; no installed dependency conflicts. |
| `python -m pip show pip-audit` | `pip-audit` is not installed; Python CVEs were not audited locally. |
| `python -m alembic upgrade head` with temporary synchronous `sqlite:///` `CORA_DATABASE_URL` | Pass; all three migrations applied through `0003_context_optimization_control_loop` and the temporary database was removed. |
| `python -m pytest --cov=app --cov-fail-under=90 -q` | **155 passed**, 0 failed, **92.00% coverage**; one Starlette `BlockingPortal` deprecation warning. |
| `npm run build` | Pass in 5.64 s total; Vite build phase 1.14 s; largest chunk 381.53 kB; no Vite warning. |
| `npm run lint` | Pass in 1.00 s; zero warnings and errors. |
| `npm audit --omit=dev` | Pass; zero production dependency vulnerabilities reported. |
| `npm run test:e2e` | **17 passed, 5 intentionally skipped, 0 failed** across desktop/mobile Edge projects. |
| `docker compose config --quiet` | Pass. |
| `docker info` | Docker engine unavailable; image build, container health, and Compose runtime were not validated. |
| `git status --short` / `git log -5 --oneline` | 10 untracked paths; no commits. Hosted CI and clean-clone reproducibility are unobserved. |

The preinstalled environment made the automated validation pass roughly one minute; repository inspection and behavior probes took additional review time. A clean dependency installation was not timed. One temporary rehearsal probe captured its results but exited nonzero while Windows still held its SQLite file during `TemporaryDirectory` cleanup; the probe was rerun with cleanup after process exit. Every substantive product gate passed. No paid or external provider call was made.

### Observed end-to-end scenarios

All five request scenarios used an isolated temporary SQLite database and `MockProvider`. In every attempted case, reported total cost exactly equaled the sum of attempt costs.

| Scenario | Observed path and result | Simulated telemetry |
|---|---|---|
| Simple request | Classification -> `mock-small` -> non-empty/object/label checks pass -> `COMPLETED`. | 42 tokens, $0.00001170, 120 ms, 92.5% estimated model-price saving, 0% token reduction. |
| Difficult request | Reasoning -> `mock-small` returns 43 -> exact match and numeric assertion fail -> `mock-medium` returns 42 -> pass. | 72 tokens, $0.00002145, 400 ms, 72.5% estimated cost saving, **-100% token saving**. |
| Safe failure | Customer-required term absent at small, medium, and large -> all three attempts fail -> no answer -> `FAILED`. | 108 tokens, $0.00013005, 1,050 ms; no baseline or savings claim. |
| Budget constrained | All models excluded before generation by a $0.000000001 budget -> `FAILED`. | 0 calls, tokens, cost, and latency; clear routing explanation. |
| Structured output | Extraction -> JSON object with exact customer/issue/date -> `mock-small` passes object, fields, and exact match. | 57 tokens, $0.00001620, 120 ms, 92.5% estimated model-price saving. |
| Benchmark | Four strategies on 16 locked evaluation fixtures. | CORA: 100% simulated success, 98.96% quality, $0.00519205, 3,040 tokens, 503.75 ms average, 62.5% escalated. |

The rehearsal probe reproduced the state-leak defect without touching the application database: runs 1 and 20 followed `mock-small failed -> mock-medium passed`; run 21 routed directly to `mock-medium`. A local preflight probe also returned HTTP 400 and advertised only `GET, POST` for a `PUT` request carrying `Authorization` and `X-API-Key`.

### Important test gaps

- Repeated-rehearsal browser test using a populated database. Current E2E isolation masks adaptive-history changes to the judge script.
- CORS preflight coverage for `PUT`, `Authorization`, and `X-API-Key`.
- Azure deployment-script startup smoke test in both mock and live modes.
- Real provider use, malformed responses, cancellation, invoice usage, and provider-side tool calls.
- Concurrent quota reservation, rate limiting, SQLite contention, migration races, and multi-worker state.
- Webhook delivery and SSRF defenses.
- Independent accessibility audit, keyboard completion of all workflows, and reduced-motion/contrast checks.

## 4. Architecture assessment

The architecture is coherent for a hackathon. FastAPI and MCP transports are thin, and routing behavior is owned by [engine.py](../backend/app/engine.py), matching repository guidance. Typed Pydantic contracts, provider and probability protocols, normalized telemetry, explicit state transitions, and deterministic mocks make the system understandable and testable.

The main engine still combines profiling, cache, routing, provider execution, verification, persistence preparation, baseline estimation, and benchmark orchestration. This is acceptable at MVP scale but becomes difficult to evolve independently. SQLite, synchronous provider I/O, per-operation transactions, in-memory semantic cache, and in-memory circuit state limit horizontal scaling.

| Scale | Assessment |
|---|---|
| Local demo / low-volume team | Credible and well tested. |
| 10 requests/minute | Reasonable with current synchronous API and SQLite. |
| 100 requests/second | Not credible without PostgreSQL, async provider I/O, pooled connections, atomic quota reservation, shared cache/circuit state, backpressure, and load tests. |
| Multi-region / 1,000 requests/second | Requires a production data plane, durable event/metering stream, regional routing, shared health and policy state, and operational SLOs. Domain contracts can survive; infrastructure cannot. |

## 5. Agentic behavior assessment

**CORA is genuinely agentic under a bounded control-loop definition, but it is not an autonomous planning agent.**

| Agent behavior | Exists? | Evidence |
|---|---|---|
| Observe requirements | Yes | `profile_request` derives task, complexity, risk, grounding, format, token volume, and constraints. |
| Decide | Yes | `filter_models` and `rank_models` choose a feasible starting path. |
| Act | Yes | Provider abstraction performs generation. |
| Evaluate | Yes | Config-selected verifiers score and gate each candidate. |
| Adapt next action | Yes | Verification failure or provider error advances to another tier; sufficient persisted outcomes can alter future starting tiers. |
| Stop | Yes | Pass, no eligibility, max attempts, remaining cost, remaining latency, circuit state, exhausted path, or human-review boundary. |

The loop is rules plus probabilistic estimates, not planning or tool-directed autonomy. Historical adaptation is real but creates the current demo instability because there is no separation between demonstration evidence, user traffic, and route-policy training state.

## 6. Routing assessment

### Inputs considered

| Routing factor | Status |
|---|---|
| Task type / capability | Used in profiling and model support filtering. |
| Complexity | Used in pass priors. |
| Risk | Used in pass probability and high-risk review behavior. |
| Context length | Estimated and compared with context window. |
| Required tools | Filters models by declared `tool_use`; actual tool execution is missing. |
| Output format | Structured tasks become JSON; declared structured-output capability is not explicitly filtered. |
| Quality threshold | Adjusts pass probability and verifier threshold. |
| Cost budget | Filters initial candidates and checks remaining predicted generation spend. |
| Latency target | Filters by average model latency and checks cumulative average reservation. |
| Model health | Static `healthy` flag plus process-local circuit breaker; no active health feed in ranking. |
| Historical performance | Blends task/risk/tier outcomes after 20 samples. No drift or confidence gate. |
| Expected escalation cost | Recursively prices the remaining tier suffix. |

The recursive route cost correctly recognizes that cheapest-first may cost more after failure. However, it is not the complete stated objective of minimizing total cost per verified success. Route scoring excludes verifier cost, same-tier retries, cache probability, failure utility, current quota price, live latency distribution, and the probability of total failure. It minimizes expected generation cost over a fixed ascending suffix, subject to coarse constraints.

Edge cases are covered well: no eligible model, tiny budget, context/capability filtering, transient and non-retryable provider errors, verification failure, maximum attempts, cumulative latency, open circuit, all candidates failing, and high-risk review. Remaining caveats:

- Cost checks reserve predicted generation only, not verifier spend.
- Failed provider calls reserve estimated input usage but may still undercount provider-billed output or partial work.
- Circuit-open candidates are skipped after route scoring rather than removed and rescored.
- `structured_output` model capability is declared but not enforced in `filter_models`.
- Route explanations do not expose each candidate's pass probability and expected path cost, limiting judge auditability.

## 7. Verification assessment

| Requested verifier | Actual implementation |
|---|---|
| JSON Schema | Partial: dictionary/object check only. |
| Required fields | Implemented as key presence for extraction/policy; no type or value schema except optional exact match. |
| Classification labels | Implemented as allowlists; semantic correctness needs an expected answer. |
| Exact match | Implemented when `expected_answer` is available. |
| Business rules | Implemented for policy/ad examples using shape and phrase rules; narrow coverage. |
| Grounding | Partial lexical overlap heuristic at 0.35; no entailment or citation verification. |
| Length and format | Word-limit parsing plus object checks. Markdown-specific validation is absent. |
| Unit tests | Safe predefined numeric equality assertion, not arbitrary code execution. |
| Rubric LLM judge | Fixed tier score in mock mode. Frontier-model judge only in opt-in live benchmark. |
| Customer policy | Request-scoped required/prohibited terms participate in escalation. |

Strengths are deterministic-first checks, versioned evaluator configuration, clear failure reasons, no trust in self-reported confidence, fail-closed ordinary live generative verification, and an explicit `REVIEW_REQUIRED` state.

The main weakness is that "quality preserved" is not established for open-ended work. Mock rubric scores are assigned by tier, not derived from the answer. The live benchmark uses the frontier deployment as judge, potentially including self-judgment, and delimiter instructions alone do not make an LLM judge prompt-injection resistant. There is no human calibration or judge disagreement workflow.

## 8. Cost and token audit

### Correctly implemented

- Per-million token prices use `(input_tokens * input_price + output_tokens * output_price) / 1,000,000`.
- Successful generations, verification failures, retries, escalations, and failed-call input reservations are included in run totals.
- Attempt-level `token_source` and `cost_source` communicate provenance.
- Failed runs do not receive a baseline comparison or savings claim.
- Baselines are included only for completed runs and use observed final-output volume.
- Benchmark totals add inference and estimated verification cost. Escalation cost is a reported subset and is not double-counted.
- Savings uses `(baseline_cost - CORA_cost) / baseline_cost * 100`.
- Negative benchmark savings and loss cases are visible.
- Cost per verified success includes total CORA benchmark spend divided by passed items.

### Caveats

- Normal per-run baselines are estimated counterfactuals, not executed large-model controls.
- Mock tokens are character estimates, latency is configured, and prices are versioned configuration values rather than billing records.
- Verification cost is added in benchmark simulation but not reserved during route selection.
- A failed provider call reserves input-only cost. A request accepted and partly processed upstream can cost more.
- Price source lacks vendor publication, region, currency effective date, discount, and invoice linkage.
- Float/rounded metering is suitable for a demo, not financial settlement.
- The difficult isolated request saved estimated dollars but doubled tokens. CORA therefore cannot equate cheaper model pricing with reduced token waste.
- The dashboard overview aggregates persisted rehearsal traffic. Its positive verified-run savings headline is not the locked benchmark result and should not be used as submission evidence.

## 9. Benchmark credibility

### Current locked evaluation result

| Strategy | Simulated success | Simulated quality | Total estimated cost | Tokens | Average latency | Escalation |
|---|---:|---:|---:|---:|---:|---:|
| Large only | 100.00% | 99.50% | $0.00472680 | 1,119 | 650.00 ms | 0% |
| Small only | 18.75% | 40.70% | $0.00023805 | 558 | 67.50 ms | 0% |
| Static | 43.75% | 83.76% | $0.00333645 | 2,244 | 282.50 ms | 0% |
| CORA | 100.00% | 98.96% | $0.00519205 | 3,040 | 503.75 ms | 62.50% |

Primary metric: **-9.79% quality-adjusted savings**, from **-9.84% raw cost savings x 99.46% quality retention**. The benchmark discloses four loss cases and two direct-large cases.

### What is credible

- The 24-fixture dataset is versioned, synthetic, public-safe, and split into 8 development plus 16 evaluation cases across eight task families.
- The API defaults to the evaluation split.
- All strategies receive the same fixture contract and accounting method.
- Mock outcomes are deterministic and no longer read `expected_route` to decide correctness.
- Verification and failed-attempt estimates are included.
- Negative outcomes, loss cases, direct-frontier cases, and limitations are retained.
- The scenario is reproducible and demonstrates system mechanics.

### What is not supported

- The fixtures were created in the same repository as the router and evaluators; "locked" is a process claim without Git history, pre-registration, or an external timestamp.
- Hash-based outcomes and fixed tier rubrics do not evaluate prompts or model capability.
- The dataset has no human ground truth for open-ended tasks, no held-out customer source, and no repeated model samples.
- Wilson intervals quantify binomial sample uncertainty only. They cannot correct deterministic construction bias or dependent tasks.
- The static proxy panel is not a reproducible model evaluation. Ratings are stored JSON, candidates often receive identical ratings, and there are zero humans/live calls.
- "Blinded" candidate labeling is implemented when mapping stored A/B ratings back to strategy, but the provenance and annotation execution are not independently auditable.
- Generated invoice reconciliation is tautological because both sides derive from the same simulated usage.

### Claim guidance

Supported: **"CORA demonstrates a verified, bounded escalation loop and reports all simulated attempts. In the locked 16-case scenario, it retained 99.46% simulated quality but cost 9.84% more than large-only."**

Unsupported: **"CORA reduces cost or token waste without compromising quality."** That remains the product hypothesis.

The proxy panel should be removed from the live judge path or collapsed into a limitations appendix. Its statistical styling adds cognitive load without adding independent evidence.

## 10. UX assessment

The focused judge page is visually polished, responsive, projector-readable, and much stronger than a generic dashboard. At 1440x900 and 390x844 it had no horizontal overflow or detected visible text overflow. The brand, challenge, problem, decision rule, simulation status, routes, benchmark, loss cases, and differentiation are easy to scan. Loading and error copy exist, and the main app includes skip-link and alert semantics.

### Critical observed demo behavior

The populated shared database had enough reasoning history to change routing. After clicking the proof, the hard card displayed only:

```text
mock-medium
passed
```

It did not display the promised `mock-small failed -> mock-medium passed`. This is caused by the intended historical calibration crossing its 20-sample threshold. The current E2E uses a unique temporary database, so it proves first-run behavior but not repeatable judge behavior.

### Other UX findings

- The judge page reports the negative benchmark clearly, which builds trust.
- "Added routing latency: -146 ms" is mathematically a favorable delta but linguistically confusing. Use "Latency delta vs large-only" or "146 ms faster".
- CORA's strategy row receives a CSS class named `winner` even when it costs more. The visible text says "Verified routing," but green emphasis can imply benchmark victory.
- The overview headline reflects accumulated demo history, not the locked benchmark. A judge moving between pages can see positive savings on Overview and -9.8% on `/demo` without immediately understanding the cohorts.
- The proxy panel occupies prime space before the strategy comparison and risks looking like manufactured evidence despite disclaimers.
- Governance is primarily read-only presentation. The application does not expose a complete policy-editing workflow.
- No automated axe audit, contrast report, screen-reader study, or external usability test was found.

## 11. Reliability and security findings

### Severity findings

| Severity | Finding | Evidence and impact |
|---|---|---|
| **Critical** | Judge proof changes after repeated rehearsals | `HistoricalPassProbabilityModel` reads persisted outcomes after 20 samples. Browser observation showed direct medium routing while [JudgeDemo.tsx](../frontend/src/JudgeDemo.tsx) promises escalation. Core demo moment is unreliable. |
| **High** | Current evidence falsifies the savings objective | Locked evaluation costs 9.84% more than large-only. There is no live or independent evidence of savings. This threatens challenge impact, not functionality. |
| **High** | Documented Azure deployment cannot start in live mode | [deploy-azure.ps1](../deploy/deploy-azure.ps1) sets mode/provider values but not `CORA_REQUIRE_API_KEY=true` or `CORA_BOOTSTRAP_API_KEY`; [settings.py](../backend/app/settings.py) rejects both omissions. |
| **High** | Azure provider key is passed as a plain environment argument | Deployment script sends the key through `--env-vars`, not a Container Apps secret reference or managed identity. |
| **High** | Ordinary live generative quality has no independent verifier | `verify(..., simulation_mode=False)` fails the rubric closed. Safe, but live summarization/rewriting/ad-quality cannot complete through the normal agent endpoint without expected answers. |
| **Medium** | Cross-origin API contract is incomplete | Actual `PUT` preflight returned HTTP 400 with `Access-Control-Allow-Methods: GET, POST`. `Authorization` and `X-API-Key` are also absent from allowed headers in [main.py](../backend/app/main.py). Same-origin nginx avoids this in Compose, but local authenticated/control-plane browser clients fail. |
| **Medium** | Quotas can race and there is no rate limit | Quota is checked before generation and recorded afterward, without reservation or transaction. Concurrent requests can exceed budget; unauthenticated mock deployments can be abused. |
| **Medium** | Webhook product surface is incomplete | Events are queued but never delivered. A subscription can be created with no dispatcher, signing, retry, dead letter, or delivery status transition. |
| **Medium** | Prompt-injection-resistant judging is not established | Live judge labels candidate as untrusted, but uses a general frontier model and direct delimiters; no adversarial suite or independent judge policy exists. |
| **Medium** | Process-local reliability state | Semantic cache and circuit breaker are in memory; behavior differs by worker and is lost on restart. |
| **Medium** | Retention lacks lifecycle enforcement | Content redaction was fixed, but no TTL deletion, backup deletion, or provider-retention control exists. |
| **Low** | Python vulnerability audit unavailable | `pip-audit` is absent. npm production audit is clean. |
| **Low** | Runtime packaging and CI provenance unobserved | Compose syntax passes, but Docker engine is unavailable and repository has no commits or hosted workflow run. |

### Positive controls

- No secret values were printed or used during this review.
- Live modes fail closed unless authentication and provider configuration are present.
- API keys are hashed; roles and tenant/project scope are tested.
- Prompt/context, cost, latency, and attempt bounds exist.
- Failed and high-risk unresolved outputs return no verified answer or savings.
- Retention is applied before restricted cache writes, and metadata-only content is removed.
- Local CORS origins are restricted and credentials are disabled.
- Provider timeout, retry bounds, and circuit breaker exist.
- Mock mode keeps the core demo independent of live endpoints.

## 12. Hackathon scorecard

| Category | Score | Evidence | Weakness | Exact action for improvement |
|---|---:|---|---|---|
| Problem importance | 9/10 | Inference spend, latency, and wasted escalation are meaningful enterprise concerns. | No customer workload or bill establishes local pain magnitude. | Add one permissioned workload baseline with owner-validated failure cost and invoices. |
| Challenge alignment | 9/10 | Explicit optimization of model spend, retries, tokens, cache, and verified outcomes directly targets Zero Waste AI. | Current evaluation increases token volume and cost. | Demonstrate a frozen policy that improves cost per verified success on untouched real traffic. |
| Innovation | 8/10 | Customer verifiers, adaptive escalation, review boundary, and auditable attempt economics exceed a basic router. | Routing and gateway features are crowded; tools and live verification are partial. | Compare against Foundry Model Router and a static gateway on the same customer verifier contract. |
| Technical execution | 8/10 | Working API/UI/MCP, 92 tests, 92.11% coverage, clean build/lint/E2E, migrations, adapters. | Stateful demo, broken live deploy posture, no Docker runtime proof. | Isolate demo state, fix deployment auth/secrets, and record clean Compose/CI runs. |
| Agentic behavior | 8/10 | Observe -> decide -> act -> verify -> adapt -> bounded stop is implemented. | It is a deterministic policy loop; adaptation contaminates rehearsals. | Separate online outcome storage from frozen demo/evaluation policy and add promotion controls. |
| Quality protection | 6/10 | Exact match, shape, labels, rules, grounding heuristic, customer policy, fail-closed live path, review state. | Open-ended quality is tier-assigned in mock and lacks independent/human validation. | Build a blinded human-rated golden set and calibrated independent evaluator with disagreement handling. |
| Measurable impact | 4/10 | Accounting is transparent and current negative result is honest. | No measured savings; locked simulation shows a 9.84% cost loss. | Run pre-registered live shadow evaluation with provider usage and business outcome labels. |
| Responsible AI | 8/10 | Simulation labels, explicit limitations, retention, tenant scope, fail closed, human-review state. | No review workflow, threat model, or judge-injection evidence. | Add review resolution/audit and adversarial evaluator testing. |
| User experience | 8/10 | Polished, responsive, legible, fast problem framing, strong trace and failure semantics. | Repeated use breaks the promised escalation; overview and benchmark cohorts conflict. | Make judge proof deterministic and label every metric with its cohort/source. |
| Scalability | 5/10 | Provider-neutral contracts and normalized telemetry are good boundaries. | SQLite, synchronous I/O, process-local state, and non-atomic quota prevent scale. | Move pilot path to PostgreSQL/shared state and validate at a declared load/SLO. |
| Demo readiness | 7/10 | Mock mode, focused `/demo`, two proof cases, benchmark, and prerecorded path are available. | Headline escalation is state-dependent; Docker/live backup is unproven. | Use a frozen isolated demo policy/database and rehearse from clean startup twice. |
| Overall winning potential | 7/10 | Strong problem, credible control loop, high polish, and unusually honest negative evidence. | The challenge asks for waste reduction, which CORA does not yet demonstrate in aggregate. | Lead with verified governance now and bring one defensible positive live workload result before judging. |

## 13. Likely judge questions

### What will excite judges

- The failed small answer is not returned; it becomes evidence for the next action.
- Every failed and escalated attempt is visible and counted.
- High-risk unresolved work becomes `REVIEW_REQUIRED`, not a confident answer.
- The project admits that its current locked scenario costs more rather than tuning away the result.
- Provider-neutral, OpenAI-shaped, MCP, Azure, policy, and telemetry boundaries suggest Microsoft-wide applicability.

### What will confuse judges

- Overview can show positive accumulated estimated savings while the locked benchmark shows -9.8%; the cohorts are not labeled prominently enough.
- "Added routing latency: -146 ms" requires mental reversal.
- The proxy panel looks statistically sophisticated but contains no people or live model calls.
- The demo says difficult work escalates even when persisted history routes directly to medium.
- "Tool support" and "live mode" sound more complete than their runtime behavior.

### What could create distrust

- Presenting mock per-request savings as realized financial savings.
- Using the static LLM proxy panel as independent validation.
- Calling hash-based scenario outcomes a model benchmark.
- Hiding the aggregate loss or emphasizing green "winner" styling.
- Attempting Azure deployment live and discovering required auth settings are missing.

### Five hardest questions and evidence to prepare

| Judge question | Best current answer | Evidence to prepare |
|---|---|---|
| How do you know the small answer is correct? | Deterministic checks prove exact/structured tasks; open-ended quality is simulated and not proven. | Show exact-match and customer-policy verifier records, then the limitations label. |
| Are the savings real? | No. Per-request and benchmark values are simulated estimates; the locked aggregate currently loses 9.84%. | Show formula, attempt ledger, negative result, and zero-human/zero-live disclosure. |
| Why is this better than Foundry Model Router or an AI gateway? | CORA adds customer-specific verification, review boundaries, and cost per verified business outcome. | One side-by-side architecture slide using first-party capability claims; avoid claiming generic routing as unique. |
| Can a failed cheap attempt make the total more expensive? | Yes, and the current benchmark proves it. The router estimates that risk, and loss cases remain visible. | Open one loss case and show small/medium/large attempt costs versus direct large. |
| What changes in production? | Authoritative usage, independent quality evaluation, atomic budgets, shared state, and security operations are required. | A concrete pilot plan with owners, gates, data permissions, and rollback criteria. |

### Live, backup, and focus choices

- **Demonstrate live:** one small-model pass, one actual verification failure and escalation, verifier reasons, complete attempt cost, one controlled safe failure, and the negative locked strategy table.
- **Prerecord:** clean startup, isolated escalation proof, benchmark page, and API/MCP trace. Keep a 90-second backup video locally.
- **Remove from the primary demo:** proxy panel statistics, governance tab tour, webhook claims, live Azure calls, and broad startup/commercial controls.
- **Strongest differentiator:** customer-defined verification changes the next model action and produces an auditable cost per verified outcome.
- **One-sentence explanation:** **CORA verifies each AI response and spends more model capability only when the evidence says the current answer is not good enough.**

## 14. Must-fix backlog

### Must fix before submission

| Priority | Severity | Reason | Evidence | Files affected | Proposed fix | Required test | Effort |
|---|---|---|---|---|---|---|---|
| M0 | Critical | Rehearsals change the judge route and can remove escalation. | Populated browser showed medium-only while copy promised small failure. | [JudgeDemo.tsx](../frontend/src/JudgeDemo.tsx), [main.py](../backend/app/main.py), [engine.py](../backend/app/engine.py), [intelligence.py](../backend/app/intelligence.py) | Give judge proof a frozen versioned pass model and isolated/non-training runs, or a dedicated deterministic scenario endpoint. Do not depend on deleting the user's database. | Run proof 30 times after seeding more than 20 reasoning outcomes; every run must show small fail then medium pass and must not alter calibration. | M |
| M1 | High | Submission does not prove challenge impact and current benchmark loses. | -9.84% raw and -9.79% adjusted simulated savings. | [routing.json](../backend/config/routing.json), [cora-v1.json](../backend/data/benchmarks/cora-v1.json), [engine.py](../backend/app/engine.py), docs | Do not tune locked evaluation. Improve on development-only data or independent training data, freeze the policy, then evaluate once. If no positive result, position as governance research and remove savings language. | Pre-registered evaluation with raw artifacts and a no-retuning checksum. | L |
| M2 | High | README's one-command Azure mode fails at startup and passes provider key insecurely. | Operating-posture probes rejected missing auth and bootstrap values. | [deploy-azure.ps1](../deploy/deploy-azure.ps1), [README.md](../README.md), [.env.example](../.env.example) | Generate/accept a bootstrap secret, set required auth, store both bootstrap/provider keys as Container Apps secret refs or use managed identity, and avoid printing them. | Deploy smoke: unauthenticated 401, authorized run succeeds, secret values absent from logs/config export. | M |
| M3 | High | Normal live open-ended requests cannot pass quality verification. | Simulation-disabled rubric intentionally returns failure; no independent evaluator is injected into normal engine. | [verification.py](../backend/app/verification.py), [engine.py](../backend/app/engine.py), [live_benchmark.py](../backend/app/live_benchmark.py) | Either clearly restrict live demo to deterministic tasks or add an independently configured evaluator with cost/budget accounting and review fallback. | Live-mode fake-provider tests for pass, disagreement, injection, judge outage, and cost exhaustion. | L |
| M4 | Medium | Cross-origin authenticated/control-plane API clients fail preflight. | Observed PUT preflight HTTP 400; allowed methods only GET/POST. | [main.py](../backend/app/main.py), backend API tests | Allow required methods and auth headers for configured origins, or require a documented same-origin proxy in every supported setup. | Test OPTIONS for PUT plus Authorization/X-API-Key; disallowed origin remains blocked. | S |
| M5 | Medium | No auditable release revision or hosted CI evidence exists. | Ten untracked paths, no commits. | Repository | Create a reviewed initial commit and submission tag after fixes; attach hosted CI run and artifact hashes. | Fresh clone follows README and passes migration, tests, build, E2E, and Compose smoke. | S |

### Should improve

| Priority | Severity | Reason | Evidence | Files affected | Proposed fix | Required test | Effort |
|---|---|---|---|---|---|---|---|
| S0 | Medium | Proxy panel can look like manufactured independent proof. | Static JSON, 0 humans, 0 live calls, same-telemetry invoice. | [JudgeDemo.tsx](../frontend/src/JudgeDemo.tsx), [App.tsx](../frontend/src/App.tsx), [simulated_study.py](../backend/app/simulated_study.py) | Remove it from `/demo`; retain under methodology/limitations only, or replace with reproducible blinded human/live evaluation. | Browser assertion that primary demo contains no panel headline unless evidence type is independently verified. | S |
| S1 | Medium | Route objective excludes verifier/retry cost and route evidence is opaque. | `rank_models` prices generation suffix only. | [engine.py](../backend/app/engine.py), [schemas.py](../backend/app/schemas.py), frontend trace | Include verifier/retry reservation and expose candidate pass probability, direct cost, expected suffix cost, and exclusion reason. | Hand-calculated route tests where verifier cost changes the preferred start. | M |
| S2 | Medium | Token-waste claim conflicts with hard-case behavior. | Hard request doubled tokens despite lower estimated spend. | UI copy, README, benchmark metrics | Separate model-price savings, token-volume change, and verified-task cost everywhere. Avoid "token savings" when negative. | Contract/UI tests for positive, zero, and negative token deltas. | S |
| S3 | Medium | Quota enforcement can overspend under concurrency. | Check-before-call and record-after-call are separate. | [main.py](../backend/app/main.py), [database.py](../backend/app/database.py) | Atomically reserve estimated spend/tokens, reconcile actual usage, and release unused reservation. Add per-key/project rate limits. | Concurrent request tests proving limits cannot be exceeded. | L |
| S4 | Medium | Tool capability is declared without actual orchestration. | Providers do not receive/execute tool schemas; OpenAI envelope uses answer as arguments. | [openai_compat.py](../backend/app/openai_compat.py), provider contracts, schemas | Implement provider tool calls and bounded execution, or remove tool-use claims and reject required tools. | Tool schema, invalid arguments, loop limit, timeout, and cost accounting tests. | L |
| S5 | Medium | Webhooks appear usable but never deliver. | Queue/list only. | [database.py](../backend/app/database.py), [main.py](../backend/app/main.py) | Hide/label as prototype or add durable signed delivery, SSRF controls, retries, dead letter, and status. | Local receiver integration, retry, signature, DNS/private-IP SSRF, and dead-letter tests. | L |
| S6 | Low | UX delta and cohort labels remain ambiguous. | Negative "Added latency" and Overview/benchmark savings mismatch. | [JudgeDemo.tsx](../frontend/src/JudgeDemo.tsx), [App.tsx](../frontend/src/App.tsx) | Rename latency to signed delta/faster wording and label overview as accumulated successful-run estimates. Remove `winner` styling for negative economics. | Visual/E2E assertions for negative and positive benchmark outcomes. | S |
| S7 | Low | Security and accessibility evidence is incomplete. | No Python CVE audit or axe report. | CI workflow, frontend E2E | Add `pip-audit`/SBOM and axe keyboard/contrast/reduced-motion gates. | Hosted CI artifacts with zero untriaged high issues. | M |

### Nice to have

| Priority | Severity | Reason | Evidence | Files affected | Proposed fix | Required test | Effort |
|---|---|---|---|---|---|---|---|
| N0 | Low | Human review stops safely but has no operational workflow. | `REVIEW_REQUIRED` is terminal only. | API, database, frontend | Add queue, assignment, decision, reason, SLA, and audit trail. | Role/tenant/state-transition/E2E tests. | L |
| N1 | Low | Calibration has no deployment discipline. | History activates at 20 samples without confidence/drift/promotion reporting. | [intelligence.py](../backend/app/intelligence.py), telemetry | Add calibrated confidence bounds, drift metrics, shadow evaluation, and rollback/promotion gates. | Calibration, regret, drift, and rollback tests. | L |
| N2 | Low | Multi-instance scale is not supported. | SQLite and process-local state. | Persistence/cache/reliability/deployment | Move to PostgreSQL and shared cache/circuit state; make migrations deployment-only. | Load, failover, migration concurrency, backup/restore tests. | L |
| N3 | Low | Microsoft comparison remains conceptual. | No Foundry Model Router baseline. | Benchmark/live study/docs | Add Foundry/router baseline under the same verifier and accounting contract after permissions. | Repeated held-out comparison with raw provider evidence. | L |

## 15. Recommended demo script

Target length: **4 minutes 15 seconds**. Use a frozen isolated demo policy/database. Do not use live Azure.

| Time | Screen | Exact narration | Expected result | Backup action |
|---|---|---|---|---|
| 0:00-0:25 | `/demo` opening | "Most AI applications choose one premium model for every request. CORA treats model capability as a budget: use the least expensive feasible model, verify the result, and spend more only when evidence requires it." | Problem and challenge are clear. | Continue from a static opening screenshot. |
| 0:25-0:45 | Simulation badge and method | "Everything you will see is deterministic simulated demo data. These are not provider bills or live-model quality claims. I will show the mechanism first, then the honest benchmark result." | Judges understand evidence status before numbers. | Point to the persistent badge in the recording. |
| 0:45-1:20 | Click proof; easy card | "This support ticket is classified by the small model. CORA checks that the output is JSON, non-empty, and uses an allowed label. It passes on the first attempt." | `mock-small passed`; account-access JSON; verifier and simulated cost visible. | Play the recorded easy result; open saved API response if UI fails. |
| 1:20-2:05 | Hard card / trace | "Now the small model returns the wrong numeric answer. Exact match and the predefined numeric assertion fail. CORA does not return it. The failure changes the next action: medium is called, returns 42, and passes. Both attempts are counted." | `mock-small failed -> mock-medium passed`; answer 42; 72 tokens; $0.00002145. | Use prerecorded isolated proof. Do not accept medium-only output as escalation evidence. |
| 2:05-2:30 | Hard economics | "This run is cheaper in our configured price simulation, but it used twice the tokens. CORA reports those separately because lower price is not automatically lower token waste." | 72.5% estimated price saving and -100% token saving in detailed trace/API. | Show captured JSON ledger. |
| 2:30-2:50 | Controlled safe failure | "If no candidate satisfies a customer rule, CORA stops after bounded attempts, returns no answer, and claims no savings. High-risk unresolved work can be sent to review." | No verified response; no baseline/savings. | Show existing controlled-failure recording/test result. |
| 2:50-3:40 | Locked strategy comparison | "We froze 16 evaluation scenarios and compared premium-only, budget-only, static, and CORA. CORA preserves simulated quality, but today it costs 9.84% more because escalation overhead dominates. We kept the loss. That is the system telling us cheapest-first is not always optimal." | 100% simulated CORA success, 98.96% quality, -9.79% adjusted savings, four losses, two direct-large cases. | Use a static benchmark screenshot and raw JSON. |
| 3:40-4:15 | Differentiation and close | "CORA's contribution is not another gateway. Customer-specific verification changes the next action and creates an auditable cost per verified business outcome across providers. The next proof is a permissioned Azure shadow study with independent human quality labels and invoice reconciliation." | Honest Microsoft-scale thesis and next evidence gate. | End on architecture image and one-sentence value proposition. |

**Prerecorded backup:** capture a clean startup, frozen proof run, safe failure, locked benchmark, and one MCP/API trace at 1440x900. Store the video and screenshots locally; do not depend on network, Docker, or Azure.

## 16. Final submission recommendations

1. Position CORA as a **verified inference governance agent**, not as a proven savings engine.
2. Fix demo state isolation before any further visual polish. A reliable escalation moment is the center of the story.
3. Preserve the negative locked benchmark. It demonstrates integrity and motivates expected-path routing, but do not style CORA as the winner.
4. Remove the proxy panel from the primary judge flow. It is transparent but not independent evidence and consumes explanation time.
5. Use exact evidence labels: simulated estimate, provider-reported usage, operator-configured price, or authoritative invoice. Never collapse them into "measured savings."
6. Limit live claims to code paths actually usable. Until independent live verification exists, say deterministic live tasks are supported and open-ended live routing is fail-closed.
7. Repair Azure deployment posture or remove the one-command live deployment claim before submission.
8. Create a versioned release and attach hosted CI plus clean-start evidence.
9. Prepare one slide comparing CORA with Foundry Model Router/gateways: their routing plus CORA's customer verifier, review, and cost-per-outcome layer.
10. After submission, pursue one permissioned shadow workload with pre-registered metrics. That is the fastest route from impressive prototype to defensible impact.

## 17. Next five tasks in exact priority order

1. **Make `/demo` state-independent:** freeze its pass model, prevent proof runs from training routing, and add a populated-history E2E test.
2. **Repair and rehearse deployment:** required auth, secret references or managed identity, CORS contract, clean Compose startup, and hosted CI evidence.
3. **Make live quality executable:** add an independent evaluator and review fallback with full verifier cost/budget accounting, or narrow live claims to deterministic tasks.
4. **Improve routing on development-only evidence:** include verification/retry cost, expose candidate calculations, freeze the policy, then evaluate once on untouched cases without tuning the locked loss.
5. **Run a permissioned real shadow study:** human-reviewed outcomes, Foundry/static/large/CORA baselines, provider request IDs, invoice reconciliation, confidence intervals, and all negative cases.

**Final readiness rating: Demo-ready with critical caveats.**