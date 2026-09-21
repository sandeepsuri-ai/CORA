# CORA Technical, Hackathon, and Startup Review

> **Remediated:** The findings in this audit were the implementation baseline. See
> [CORA_REMEDIATION_REPORT.md](CORA_REMEDIATION_REPORT.md) for the current status,
> post-fix validation, rescored evidence, and remaining external proof gates.

**Review date:** 2026-09-17  
**Production code changed:** No  
**Live or paid model calls:** None  
**Primary evidence:** source inspection, 72 backend tests, migration, TypeScript build, Oxlint, 16 Playwright cases, direct mock API calls, browser inspection, and focused tenant/privacy probes.

Evidence labels used below:

- **Observed:** directly inspected or executed.
- **Inferred:** a reasoned consequence not load-tested or exercised against a paid provider.
- **Unverified:** requires credentials, external infrastructure, legal review, or production traffic.

## 1. Executive verdict

**Hackathon rating: Demo-ready with critical caveats.** CORA is a functional, polished hackathon prototype with a real bounded control loop: it profiles a request, filters and selects a model, generates, verifies, escalates after failure, stops at explicit limits, and persists the trace. The easy and escalation demonstrations work. The project is more than a static `if/else` selector, although its current intelligence is rules plus fixed priors rather than learned routing.

The main trust risk is metric presentation. The mock benchmark is deterministic scenario simulation: [the mock provider uses each fixture's `expected_route` to decide which tier returns the expected answer](../backend/app/engine.py#L207-L220), and generative quality is [assigned from fixed tier constants](../backend/app/verification.py#L16-L17). The UI labels this as simulated, which is good, but "frozen benchmark," confidence intervals, and high savings figures can still imply empirical evidence. A failed run can also be rendered as a green "Verified response" with positive savings.

**Startup maturity: Prototype.** The code contains useful product seams: provider adapters, an OpenAI-shaped API, policies, quotas, API keys, replay, telemetry, and a live benchmark runner. It is not design-partner ready until cross-tenant authorization and retention defects are fixed. It is not pilot ready until real provider evidence, durable infrastructure, reliable metering, true streaming, rate limits, and operational controls exist.

**Go/no-go:** Go for a local mock hackathon demo after the must-fix trust items below. No-go for a public live-model deployment or customer pilot in the current state.

## 2. What is currently implemented

| Area | Observed implementation |
|---|---|
| Request contract | Typed prompt, context, task type, quality/cost/latency/attempt constraints, provider/tier policy, retention, and strategy in [schemas.py](../backend/app/schemas.py#L28-L58). Inputs are bounded to 60,000 combined characters. |
| Profiling | Eight task families, keyword classification, risk/complexity, output format, and approximate token estimates in [`profile_request`](../backend/app/engine.py#L35-L97). |
| Eligibility | Health, tier, provider, task capability, context, tools, estimated cost, and average latency filters in [`filter_models`](../backend/app/engine.py#L122-L148). |
| Routing | A configurable prior-based expected-cost starting-tier choice in [`rank_models`](../backend/app/engine.py#L151-L176), followed by ascending-tier escalation. |
| Providers | Deterministic mock, Azure OpenAI, generic OpenAI-compatible, and provider registry implementations in [engine.py](../backend/app/engine.py#L201-L437). |
| Closed loop | Bounded retry/escalation state machine with circuit checks, budget checks, verification, stop conditions, and complete trace in [`CoraEngine.run`](../backend/app/engine.py#L455-L776). |
| Verification | Non-empty, object shape, allowed labels, required fields, business rules, length, lexical grounding, exact match, numeric assertion, and tier rubric in [verification.py](../backend/app/verification.py#L35-L255). |
| Cost accounting | Per-million token pricing and generation-attempt sums in [engine.py](../backend/app/engine.py#L113-L120) and [engine.py](../backend/app/engine.py#L689-L718). |
| Cache/reliability | Database exact cache, in-memory token-set semantic cache, retry, and in-memory circuit breaker in [engine.py](../backend/app/engine.py#L470-L547), [intelligence.py](../backend/app/intelligence.py#L49-L78), and [reliability.py](../backend/app/reliability.py#L12-L43). |
| Persistence | SQLAlchemy entities for runs, attempts, verification, tokens, traces, benchmarks, tenants, projects, keys, quotas, policies, usage, audit, replay, webhooks, and events in [database.py](../backend/app/database.py#L16-L285). |
| API | Required `/api/v1` routes plus projects, quotas, policies, audit, billing, replay, webhooks, live benchmark readiness, and `/v1` compatibility in [main.py](../backend/app/main.py#L49-L459). |
| Integrations | OpenAI-shaped chat/responses/models endpoints in [openai_compat.py](../backend/app/openai_compat.py#L12-L181), and five MCP tools in [mcp_server.py](../backend/app/mcp_server.py#L39-L108). |
| Dashboard | Overview, playground, benchmark, models, governance, about, and a focused `/demo` view in [App.tsx](../frontend/src/App.tsx#L281-L663) and [JudgeDemo.tsx](../frontend/src/JudgeDemo.tsx#L47-L142). |
| Benchmark | 24 synthetic fixtures across eight task families, with 8 development and 16 evaluation cases in [cora-v1.json](../backend/data/benchmarks/cora-v1.json#L1-L39); four mock strategies run across all fixtures in [engine.py](../backend/app/engine.py#L838-L931). |
| Packaging | Backend/frontend Dockerfiles, nginx proxy, Compose health dependency, and an Azure Container Apps script in [compose.yaml](../compose.yaml#L1-L23) and [deploy-azure.ps1](../deploy/deploy-azure.ps1#L42-L101). |

## 3. What is mocked, incomplete, or unsupported

### Mocked or hardcoded

- All default model outputs, token counts, latency, prices, and quality are simulated and clearly labeled. Model values come from [models.json](../backend/config/models.json#L1-L51).
- Mock benchmark correctness is predetermined by `expected_route`; it does not measure model capability independently.
- Rubric quality is the fixed mapping `small=0.78`, `medium=0.88`, `large=0.96`, not an evaluator call or calibrated estimate.
- Normal run baselines are counterfactual estimates using fixed projected output tokens, not an executed large-model control, in [`_baseline`](../backend/app/engine.py#L804-L836).
- Pass probabilities are fixed by only `complexity` and tier; `task_type`, `risk_level`, `quality_threshold`, and `historical_success_rate` do not affect `PriorPassProbabilityModel.predict` in [intelligence.py](../backend/app/intelligence.py#L14-L24).

### Partial

- Azure and generic OpenAI adapters exist and are unit-tested with fakes, but no real provider call was authorized or observed.
- Live benchmarking uses actual provider usage and a frontier rubric judge when configured, but it has one mocked happy-path test and aborts on unhandled provider/judge errors; see [live_benchmark.py](../backend/app/live_benchmark.py#L69-L118).
- OpenAI compatibility covers basic chat, responses, models, tool-call shape, and SSE shape. It ignores `temperature` and `max_tokens`, fabricates tool-call arguments from the answer, and buffers the entire provider result before emitting chunks in [openai_compat.py](../backend/app/openai_compat.py#L72-L101) and [openai_compat.py](../backend/app/openai_compat.py#L116-L137).
- Authentication, quotas, and policies exist, but authentication defaults off in [settings.py](../backend/app/settings.py#L11-L18) and tenant authorization is incomplete.
- Retention redacts selected fields but has no lifecycle deletion/TTL, legal hold, encryption-at-rest controls, or provider-side retention enforcement.

### Unused or misleading surfaces

- [evaluators.json](../backend/config/evaluators.json#L1-L12) lists evaluator chains, but `verify` hardcodes task branches and uses the file only for its version. Fixture `verification_methods` and rubric weights also do not select or weight checks.
- `ModelSpec.historical_success_rate` is configured but not used by the router.
- `expected_calibration_error` exists in [intelligence.py](../backend/app/intelligence.py#L32-L46) but is not connected to routing or telemetry.
- Webhook subscriptions and pending events are stored, but no dispatcher, signature, retry, or dead-letter worker exists; [the only runtime behavior is enqueue/list](../backend/app/database.py#L559-L578).
- Documentation calls several controls "startup-grade" in [README.md](../README.md#L68-L80), which overstates their current security and operational readiness.

## 4. Commands executed and results

| Command/check | Result | Approximate time / notes |
|---|---|---|
| `git status --short` | Pass as command; all project files are untracked | No auditable revision or clean baseline. |
| `git log -5 --oneline` | No commits | Reproducibility and provenance risk. |
| Python / Node / npm / Docker versions | Python 3.11.0; Node 24.18.0; npm 11.16.0; Docker CLI 29.8.0 | Compatible with the exercised setup. |
| `python -m alembic upgrade head` against temporary SQLite | Pass | 1.14 s; applied `0001_initial` and `0002_commercial_foundation`. |
| `python -m pytest` | **72 passed**, 1 warning | 15.5 s; Starlette `BlockingPortal` deprecation warning. |
| `python -m pytest --cov=app --cov-report=term-missing` | **92%**, 2,128 statements, 173 missed | 20.0 s. |
| `npm run build` | Pass | 5.2 s; Vite large-chunk warning. |
| `npm run lint` | Pass with 1 warning | 0.9 s; synchronous state-setting in an effect at [App.tsx](../frontend/src/App.tsx#L304-L309). |
| `npm run test:e2e` | **13 passed, 3 skipped** out of 16 project-cases | 22.2 s; desktop/mobile Edge. Skips are deliberate project-specific cases in [cora.spec.ts](../frontend/e2e/cora.spec.ts#L11-L14) and [cora.spec.ts](../frontend/e2e/cora.spec.ts#L67-L82). |
| `docker compose config --quiet` | Pass | Compose syntax valid. |
| `docker compose up --build -d` | Not completed | Host Docker Desktop engine unavailable; images and container health were not validated. |
| `python -m pip check` | Pass | No installed-package conflicts. `pip-audit` was not installed, so Python CVEs were not audited. |
| `npm audit --omit=dev` | Pass | 0 production dependency vulnerabilities reported. |
| Direct local API workflow | Pass | Health, models, required API routes, chat/responses, SSE, run history, benchmark, dashboard, easy success, escalation, and controlled failure exercised. |
| Browser inspection | Pass with UX defect | Desktop 1440×900 had no horizontal overflow; mobile 390×844 had no page overflow, with intentionally scrollable nav. `/demo` proof completed. |
| Focused tenant/privacy probe | Security failures reproduced | Cross-tenant quota/policy GET and PUT all returned 200; cross-project run GET correctly returned 404; metadata-only preview leaked. |

Audit harness notes, not product failures: one combined validation wrapper accidentally entered the Python REPL and was terminated; one lint invocation inherited the backend working directory and was rerun correctly. A temporary SQLite cleanup initially hit a Windows file handle and was then removed successfully.

With dependencies already installed, backend startup completed normally and Vite reported ready in 478 ms. The first rendered local page was available in under roughly two seconds. Clean-install time was not measured.

## 5. Architecture assessment

**Strengths.** FastAPI and MCP are thin, and routing behavior resides in [engine.py](../backend/app/engine.py), matching repository guidance. Provider and pass-probability protocols create replacement points. Typed schemas, normalized attempt/verification/event rows, explicit state transitions, and deterministic mock behavior make the system understandable and testable.

**Weaknesses.** The engine is a synchronous monolith that combines profiling, routing, cache, provider execution, persistence preparation, benchmarking, and baseline estimation. SQLAlchemy creates and migrates schema during application construction in [database.py](../backend/app/database.py#L289-L320), which is convenient locally but unsafe under multi-instance startup. The global process owns an in-memory semantic cache and circuit breaker, while SQLite owns write-heavy telemetry. There is no background job system, distributed coordination, tracing exporter, or deployment health/SLO machinery.

**Scalability inference:**

| Load | Assessment |
|---|---|
| 10 requests/minute | Appropriate for a local demo and small internal trial. SQLite/WAL and synchronous providers are adequate. |
| 100 requests/second | Not credible without PostgreSQL, pooled async I/O, distributed rate/budget enforcement, queue-backed benchmark/webhook work, shared health/cache state, and load tests. Repeated short DB sessions and commits will contend. |
| 1,000 requests/second | Requires a production data plane: horizontally scalable stateless API, durable metering/event stream, Redis or equivalent shared state, regional provider routing, backpressure, quota reservation, and partitioned telemetry. This is a material redesign of infrastructure, though the domain contracts can survive. |
| Multiple tenants | Schema supports tenant/project IDs, but authorization defects currently break isolation for policy/quota administration. |
| Multiple regions/providers | Provider protocol helps; in-memory breaker/cache, SQLite, static registry, and no data-residency policy prevent safe multi-region operation. |

## 6. Agent and routing assessment

**Is CORA agentic? Yes, narrowly.** Under the requested definition it observes requirements, chooses a model, executes, evaluates, changes its next action after failure, and stops on success or bounds. The observed hard run followed `small fail -> medium pass`. This is a deterministic policy agent/state machine, not an autonomous planning agent and not a learned router.

The router considers task type indirectly through profiling/capability, complexity, context length, tools, structured task output, quality threshold during verification, per-request cost and latency ceilings, static model health, and provider circuit state. It does **not** meaningfully learn from historical success, customer outcomes, task-specific calibration, current latency percentiles, current provider prices/quotas, or expected verifier cost.

The stated expected-total-cost equation is only partially implemented. [`path_cost`](../backend/app/engine.py#L156-L171) computes direct cost plus failure probability times the **next model's direct cost**. It does not recursively include later failure/escalation or verification cost. For three tiers, the small-first estimate omits the probability-weighted large-model tail. The selected suffix is still deterministic and bounded, but calling it a complete expected path is inaccurate.

Edge behavior is generally solid and tested: no eligible model, cost/latency exclusion, maximum attempts, provider retry/escalation, and circuit opening. Duplicate calls are bounded. There is no infinite loop. Important limitations:

- Provider exceptions create attempts with zero tokens/cost in [engine.py](../backend/app/engine.py#L630-L661), so potentially billable timed-out/5xx calls are excluded and do not consume the cumulative cost budget.
- The cost and latency checks reserve only predicted generation cost and average latency, not verifier expense or actual deadline budget.
- High risk affects the prior call signature but is ignored by `PriorPassProbabilityModel`; direct-frontier benchmark cases occur because fixtures explicitly restrict eligible tiers.
- Routing explanations report the selected model and exclusions, but not candidate-by-candidate pass probability or expected path-cost calculations.

## 7. Verification assessment

| Evaluator requested | Actual status |
|---|---|
| Non-empty output | Implemented. |
| JSON Schema | **Partial:** verifies only that the answer is a dictionary, not a supplied schema or types. |
| Required-field completeness | Partial: key presence only; values and schemas are not validated. |
| Classification labels | Implemented as allowlists; semantic correctness requires an expected answer. |
| Exact match | Implemented when `expected_answer` is supplied. |
| Business rules | Partial, task-specific string/shape checks only. |
| Grounding | Partial lexical overlap heuristic with a 0.35 threshold. No entailment or source attribution. |
| Citation validation | Missing. |
| Length/format | Word-limit extraction and basic output object checks implemented. |
| Unit tests | A predefined numeric equality check, not arbitrary code execution. |
| LLM-as-judge | Only in opt-in live benchmark generative tasks. Normal routing uses fixed tier scores. |

The generating model's self-confidence is not trusted for pass/fail, which is good. However, ordinary live generative verification still trusts a fixed score associated with the selected tier rather than the actual response. For live benchmark generative cases, a frontier deployment judges responses; when that deployment also generated the response, independence is not guaranteed. The prompt marks candidate text as untrusted in [live_benchmark.py](../backend/app/live_benchmark.py#L140-L170), but delimiter instructions alone do not eliminate judge prompt injection.

Failure reasons are concise and actionable for structural checks. Scores are not calibrated. Rubric weights in the dataset are not applied. Deterministic and model-based flags are exposed, although the deterministic fixed tier rubric is labeled `deterministic=False`, which is semantically confusing.

## 8. Cost and token audit

**Correct:**

- Token price units correctly divide per-million rates by 1,000,000.
- Successful and verification-failed generation attempts are summed into run tokens, latency, and estimated generation cost.
- Mock benchmark totals equal inference cost, including failed inference attempts, plus estimated verification cost. The separately reported escalation cost is a subset for attribution and must **not** be added again.
- Savings uses `(baseline - CORA) / baseline * 100` in [`_baseline`](../backend/app/engine.py#L817-L836).
- Benchmark cost per verified success and quality-adjusted verified savings are mathematically consistent.
- The benchmark exposes three cases where CORA costs more and does not suppress negative item-level outcomes.

**Material caveats:**

- Provider-error attempts report zero usage/cost, even though a timeout or server error may have incurred provider charges.
- Normal API totals do not include an actual model verifier because normal verification does not call one. The mock benchmark nevertheless adds a hypothetical small-model rubric cost in [`_verification_cost`](../backend/app/engine.py#L933-L942). This is conservative simulation, not measured spend.
- Normal baseline output tokens use a fixed profile estimate (80 or 180), while CORA uses generated mock output length. This can inflate per-run savings. Benchmark comparisons are stronger because each strategy is actually simulated.
- The dashboard headline savings includes failed runs. A controlled failure returned no answer but reported 99.63% estimated savings; this is not "cost per verified successful task."
- Floats and rounded estimates are adequate for a demo but not invoice-grade metering. Prices lack source/effective-date metadata.
- Mock token estimates are character-based. Azure uses provider usage when present but silently falls back to estimates without a response-level provenance field.

Observed mock examples:

| Case | Route | Outcome | Tokens | Cost | Latency | Displayed baseline saving |
|---|---|---:|---:|---:|---:|---:|
| Easy classification | `mock-small` | Pass | 47 | $0.00001245 | 120 ms | 98.25% |
| Hard reasoning | `mock-small -> mock-medium` | Fail -> pass | 82 | $0.00002420 | 400 ms | 98.41% |
| Controlled max-attempt failure | `mock-small` | Fail | recorded separately | $0.00000555 | 120 ms | **99.63% despite no verified answer** |

## 9. Frontend and UX assessment

The UI is polished, responsive, visually coherent, and materially above a typical hackathon dashboard. The simulation badge is persistent. A first-time reviewer can understand model selection, escalation, quality, cost, and the product thesis in under 30 seconds. The focused judge page has a strong three-minute narrative and the desktop/mobile overflow checks pass.

**High-severity trust defect:** [the result pane unconditionally says "Verified response," uses a check icon/pass pill, and prints savings whenever a baseline exists](../frontend/src/App.tsx#L481-L492). Browser reproduction showed `FAILED`, no answer, `33.3%` quality, and `99.7% estimated cost saving` in the same green treatment.

Other issues:

- The overview's aggregate savings mixes successful, failed, cached, and counterfactual-baseline runs without cohort controls.
- The benchmark is transparent about simulation and loss cases, but precision such as `24.7%` and a Wilson interval can visually outrun the evidence quality.
- The browser proof test waits on footer text that is present before the click, so it can pass before both request results render in [cora.spec.ts](../frontend/e2e/cora.spec.ts#L51-L61).
- Loading and offline states exist; inline API errors collapse to generic messages and do not preserve safe backend reason codes.
- Basic labels, focus styles, mobile layout, and semantic headings are present. No automated accessibility audit, keyboard-flow test, reduced-motion test, or contrast report was found. `select` is omitted from the explicit focus-visible rule in [index.css](../frontend/src/index.css#L20-L21).
- The 840 kB minified application chunk warning indicates avoidable initial payload, mainly from the chart/UI bundle.

## 10. Security and privacy assessment

### Critical startup findings

1. **Cross-tenant policy/quota authorization.** An admin key scoped to tenant A received HTTP 200 for GET and PUT of tenant B's quota and policy. Routes authorize only the role and pass the path `project_id` to unscoped store methods in [main.py](../backend/app/main.py#L329-L372); [the store methods query only by project ID](../backend/app/database.py#L432-L485). Run retrieval correctly scopes by project.
2. **Public paid endpoint risk.** Auth defaults off, and [the Azure deployment script creates an externally accessible backend](../deploy/deploy-azure.ps1#L63-L83) without setting `CORA_REQUIRE_API_KEY=true`. In Azure mode this can expose paid model calls to unauthenticated users.

### High findings

- **Metadata-only prompt leak:** [`apply_retention`](../backend/app/privacy.py#L27-L41) writes `prompt_preview`, but persistence later pops `_prompt_preview` in [database.py](../backend/app/database.py#L582-L603). The probe confirmed the email-like marker remained in run-history preview while answers and replay input were removed.
- **PII-redacted cache leak:** cache writes receive the unredacted response before persistence redaction in [engine.py](../backend/app/engine.py#L731-L755). Exact-cache SQLite and semantic-cache memory may therefore retain unredacted generated content under `pii_redacted` mode.
- **Secrets deployment:** the deployment script passes the Azure key as a plain Container Apps environment variable argument rather than a secret reference in [deploy-azure.ps1](../deploy/deploy-azure.ps1#L51-L58).
- **No rate limiting, abuse controls, request idempotency, or concurrent quota reservation.** Quota is checked before the call and usage is recorded afterward, allowing races and overspend.
- **Provider error disclosure/accounting:** raw exception strings are returned and persisted as attempt errors; upstream URLs and provider details may leak. Failed calls record zero cost.

### Positive controls

- No committed secret-like literals were found in application/config/deployment scans; only `.env.example` exists.
- API keys are random and stored as SHA-256 hashes; full secrets are returned only at creation.
- Prompt/context sizes, attempts, and configured request timeouts are bounded.
- Default CORS is restricted to the two local dashboard origins and disallows credentials in [main.py](../backend/app/main.py#L58-L65).
- ORM queries avoid ad hoc SQL for request-controlled values.
- External plaintext HTTP webhook URLs are rejected. Before delivery is implemented, HTTPS DNS resolution and private-network SSRF protections are still required.

Acceptable hackathon shortcuts: local unauthenticated mock mode, SQLite, synthetic data, and no distributed infrastructure. Startup blockers: cross-tenant access, public live deployment defaults, retention/cache leakage, reliable quotas/metering, secret management, audit immutability, and operational security testing.

## 11. Test and build results

The 72-test backend suite and 92% statement coverage are strong for a prototype. Tests cover core routing, filtering, providers with fakes, retries, circuit breaker, verification, cache, persistence, governance, replay, benchmark metrics, MCP, API envelopes, and OpenAI-shaped routes. Frontend build/lint/E2E pass aside from warnings and deliberate skips.

Coverage does not establish production correctness. Missing or weak areas include:

- Cross-tenant quota/policy authorization and retention preview/cache leakage.
- Provider failures that incurred tokens/cost before error.
- Full expected-path arithmetic with more than one successor.
- Actual evaluator-config dispatch and rubric-weight use.
- Real-provider error cases, malformed judge output, cancellation, deadlines, streaming timing, and usage provenance.
- Concurrent quota enforcement, SQLite contention, load, multi-worker cache/breaker consistency, and migration races.
- Webhook delivery, signing, retry, dead-letter handling, and SSRF.
- Browser failure-state semantics; the proof-completion E2E assertion is weak.
- Accessibility and dependency CVE scanning for Python.
- No CI workflow exists, no Python lock file exists, and there is no commit history.

## 12. Benchmark credibility

Observed mock benchmark result:

| Strategy | Success | Avg quality | Total cost | Tokens | Avg latency | Escalation |
|---|---:|---:|---:|---:|---:|---:|
| Large only | 100% | 99.49% | $0.00698320 | 1,658 | 650.00 ms | 0% |
| Small only | 50% | 60.51% | $0.00048060 | 1,029 | 75.00 ms | 0% |
| Static | 75% | 97.56% | $0.00400780 | 2,820 | 272.50 ms | 0% |
| CORA | 100% | 98.31% | $0.00523820 | 3,388 | 327.08 ms | 25% |

Reported verified savings are 24.69%, raw savings 24.99%, and quality retention 98.81%, with a 95% success interval of 86.2%-100%. These figures are reproducible simulated demo outputs, not model-performance evidence.

Credibility limitations:

- The dataset is small and synthetic, with no human annotations, inter-rater agreement, real traffic, or model-independent held-out source.
- All 24 cases, including the 8 development cases, are included in the headline metric despite the stated calibration/evaluation split.
- Evaluation fixtures contain `expected_route`, and the mock provider reads it to determine correctness. This is direct outcome leakage.
- Generative rubric weights are unused; quality comes from tier constants. The benchmark therefore measures programmed scenarios, not model quality.
- Wilson intervals quantify binomial sample uncertainty only; they cannot address deterministic construction bias, task dependence, or evaluator validity.
- The large baseline and CORA receive the same fixtures and accounting contract, which is fair internally. The benchmark also discloses loss and direct-frontier cases, which materially improves honesty.

Responsible claim now: **"In a 24-case deterministic simulation, CORA demonstrates the mechanics of verified escalation and reports an estimated 24.69% quality-adjusted cost reduction versus the configured large-only scenario."**

Unsupported claim now: **"CORA saves 80% without compromising quality."** Treat any production savings or quality-preservation statement as a hypothesis until independently evaluated on real, held-out workloads.

## 13. Hackathon scorecard

| Criterion | Score | Evidence | Weakness | Exact improvement for next point |
|---|---:|---|---|---|
| Problem importance | 9/10 | Inference cost and quality tradeoffs are real enterprise concerns. | ROI is not yet measured on real workloads. | Add one permissioned internal/public workload with invoice-reconciled cost. |
| Innovation | 7/10 | Verification-triggered escalation plus cost-per-verified-success is stronger than static routing. | Routing, gateways, and model selection are crowded categories. | Demonstrate customer-specific verifier-driven routing that alternatives do not provide out of box. |
| Technical execution | 8/10 | Working API/UI/MCP, 72 tests, 92% coverage, migration, adapters. | Security and metric semantics defects remain. | Fix the five ordered engineering tasks in section 22 and add CI. |
| Agentic behavior | 7/10 | Closed observe/act/verify/escalate/stop loop is real. | Policy is deterministic and priors are static. | Feed calibrated outcome history into route selection under hard constraints. |
| AI/token-waste alignment | 8/10 | Explicit model and token-cost comparison, caching, bounded escalation. | Per-run baseline token estimate can be inflated; failed provider usage is omitted. | Use provider usage/cost provenance and success-conditioned savings. |
| Demonstrable impact | 6/10 | Clear two-request proof and four-strategy simulation. | No live or independent evidence. | Record an opt-in Azure benchmark on a held-out dataset with confidence and loss cases. |
| Quality preservation | 5/10 | Deterministic gates and exact-match cases work. | Generative quality is assigned by tier, not measured. | Add human-reviewed rubrics, blinded judging, calibration, and disagreement handling. |
| Reliability | 7/10 | Retries, circuit breaker, limits, mock fallback, tests. | Failed-call cost, global state, and container startup unverified. | Fix accounting and run two clean Docker rehearsals plus failure injection. |
| Responsible AI | 6/10 | Simulation labels, bounded input, retention modes, untrusted judge delimiters. | Retention defects, no human review, weak policy/grounding checks. | Fix privacy defects and visibly route ambiguous high-risk work to review. |
| User experience | 8/10 | Strong visual hierarchy, demo route, responsive design, clear trace. | Failed output receives success styling and savings language. | Add explicit failed/partial states and suppress savings claims without verified success. |
| Presentation clarity | 8/10 | Problem, decision, verification, escalation, and benchmark are quickly legible. | Statistical framing can overstate synthetic evidence. | Rename it "scenario simulation" and separate evaluation-only metrics. |
| Microsoft-wide applicability | 8/10 | Provider-neutral boundary, Azure adapter, VS Code MCP, governance framing. | Azure Foundry already offers a sophisticated model router. | Position CORA as workload-specific verification/governance layered around Foundry routing. |

**Demo comprehension:** Yes, in three to five minutes.  
**Differentiator clarity:** Mostly. "Verify, then escalate, then account" is clear; uniqueness versus Microsoft Foundry Model Router needs sharper positioning.  
**Does it solve token waste?** It demonstrates a mechanism that can reduce model spend and sometimes token volume. It does not yet prove real token-waste reduction.

## 14. Startup scorecard

| Criterion | Score | Evidence | Weakness | Exact improvement for next point |
|---|---:|---|---|---|
| Severity of customer pain | 8/10 | Cost, reliability, and governance are budget-owner concerns. | No customer interviews or willingness-to-pay evidence in repo. | Secure one design partner and baseline its current inference bill/failure cost. |
| Market timing | 8/10 | Rapid model proliferation makes routing and evaluation valuable. | Platform vendors are rapidly bundling routing. | Target a narrow workflow where verification is customer-specific and measurable. |
| Technical differentiation | 5/10 | Verification-aware escalation and auditable cost-per-success are promising. | Current router/evaluators are static and mock outcomes are scripted. | Prove calibrated per-task routing beats Azure/native/gateway baselines on held-out traffic. |
| Defensibility | 3/10 | Extensible interfaces could accumulate customer outcome data. | No proprietary data, learning loop, patents, switching costs, or deployment moat. | Build a permissioned outcome/calibration dataset and policy/evaluator network effects. |
| Integration friction | 6/10 | Basic OpenAI endpoints and MCP exist. | Compatibility is partial; no true streaming, broad provider parity, SDKs, or migration tests. | Pass a published OpenAI-client compatibility suite and support streaming/cancellation. |
| Enterprise readiness | 3/10 | Projects, keys, quotas, policies, audit schema exist. | Cross-tenant authorization, no OIDC/SSO, no HA, no support/SLA posture. | Fix isolation, add OIDC/RBAC, PostgreSQL, deployment runbooks, backup/restore, and SLOs. |
| Security readiness | 2/10 | Secrets are not committed; key hashing and local CORS are sensible. | Isolation and retention bugs plus unsafe live deployment defaults. | Complete threat model and external security review after remediating Critical/High findings. |
| Reliability | 4/10 | Retry, circuit breaker, limits, deterministic tests. | In-memory state, incomplete failure accounting, no load/chaos or provider integration evidence. | Add distributed state, deadline propagation, reconciliation, and fault-injection tests. |
| Scalability | 3/10 | API/domain separation can be retained. | SQLite, synchronous calls, per-request commits, no queue/shared cache. | Benchmark PostgreSQL/Redis-backed stateless workers at defined SLOs. |
| Pricing potential | 6/10 | Savings-share, usage fee, or governance tier are plausible. | Savings attribution is not independently defensible. | Invoice-reconcile shadow traffic and define gross-margin-aware pricing. |
| Founder-market fit | 4/10 | Repository breadth shows strong technical/product awareness. | A repository cannot establish domain access, sales ability, or founder commitment. | Document customer discovery, team edge, and access to initial buyers. |
| Ability to prove ROI | 5/10 | Telemetry and baseline abstractions are present. | Baselines are estimated and failed runs contaminate headline savings. | Run randomized/shadow comparisons with provider invoices and business outcome labels. |

**Stage gaps:**

- **Hackathon prototype:** current stage after pre-demo fixes.
- **Developer tool:** close; needs trustworthy failure UX, packaging/CI, OpenAI compatibility tests, and documented constraints.
- **Production product:** needs real provider evidence, auth by default, PostgreSQL, durable jobs, rate limits, reconciliation, observability, and on-call readiness.
- **Enterprise platform:** additionally needs OIDC/SSO, tenant isolation proof, data residency, private networking, BYOK/managed identity, deletion workflows, compliance controls, and SLAs.
- **Defensible startup:** additionally needs proprietary customer outcome data, calibrated routing/evaluation, measurable switching cost, and validated distribution.

**Current market context, from first-party documentation reviewed 2026-09-17:**

- [Microsoft Foundry Model Router](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/model-router) already offers trained prompt routing, cost/balanced/quality modes, multi-vendor model subsets, policy integration, and automatic failover. CORA should complement it with customer-specific verification, governance, and outcome accounting rather than claim model routing alone as novel.
- [LiteLLM reliability](https://docs.litellm.ai/docs/proxy/reliability) documents retries, cooldowns, context/content-policy/provider fallbacks, fallback budget/access enforcement, and spend logs.
- [Portkey AI Gateway](https://portkey.ai/docs/product/ai-gateway) documents a universal API, cache, routing, retries, circuit breakers, load balancing, budgets, rate limits, guardrails, and observability.
- [OpenRouter provider routing](https://openrouter.ai/docs/features/provider-routing) documents price/latency/throughput routing, provider health/fallbacks, parameter constraints, data policies, ZDR, regional routing, and maximum price controls.
- [LangSmith Evaluation](https://docs.langchain.com/langsmith/evaluation) documents offline/online evaluation, curated and production datasets, code/human/LLM judges, regression testing, and feedback loops.

The defensible thesis is therefore not "a router." It is a **customer-specific inference control plane that proves task outcomes, enforces policy, and optimizes cost per verified business result across providers**. That thesis remains unproven but worth testing.

## 15. Critical findings

| Severity | Finding | Scope |
|---|---|---|
| **Critical** | Cross-tenant admins can read and mutate another tenant's quota and policy. | Startup blocker; integrity and isolation. |
| **Critical** | Azure deployment exposes the backend publicly with application auth disabled by default; live mode could permit unauthorized paid calls. | Startup/public-live blocker. |
| **High** | Failed tasks can be labeled "Verified response" and shown with positive "savings." | Hackathon trust and customer metric integrity. |
| **High** | `metadata_only` leaks raw prompt previews; `pii_redacted` can cache unredacted generated content. | Privacy and contractual risk. |
| **High** | Mock benchmark outcomes consume `expected_route`, and fixed tier quality drives generative pass/fail. | Evidence validity; not empirical benchmarking. |
| **High** | Provider errors are zero-cost/zero-token attempts and do not consume the cost budget. | Metering, budget, and ROI accuracy. |
| **High** | Deployed webhook feature has no delivery worker, signing, retry, or dead-letter behavior. | Product contract is incomplete. |
| **Medium** | Expected-path routing is one-successor lookahead, not recursive total expected cost; priors ignore task/risk/history. | Optimization credibility. |
| **Medium** | Evaluator configuration, benchmark verifier lists/weights, and historical success rate are not wired into decisions. | Configuration and science credibility. |
| **Medium** | OpenAI compatibility is partial and streaming is post-generation chunking. | Integration friction and latency. |
| **Medium** | SQLite and in-process cache/breaker prevent safe horizontal scale. | Pilot/production scalability. |
| **Low** | Build warning, lint warning, no Python lock/CVE audit, and no CI workflow. | Reproducibility and maintenance. |

No application-startup or core mock-loop Critical defect was found. "Critical" above denotes customer/startup risk.

## 16. Must-fix hackathon backlog

### A. Must fix before hackathon demo

| Priority | Severity | Why / evidence | Files affected | Proposed correction | Tests required | Effort | Dependencies |
|---|---|---|---|---|---|---|---|
| H0 | High | Failed result shown as verified and profitable; browser reproduced `FAILED` plus green check and 99.7% savings. | [App.tsx](../frontend/src/App.tsx#L481-L492), [database.py](../backend/app/database.py#L800-L856) | Use explicit failed styling/copy; show savings only for verified success or label it "spend avoided, no successful result"; make overview savings success-conditioned. | E2E controlled failure; aggregate metric unit test with failed runs. | S | None |
| H1 | High | Mock expected routes determine outputs, so benchmark is a simulator. | [engine.py](../backend/app/engine.py#L207-L220), [cora-v1.json](../backend/data/benchmarks/cora-v1.json#L1-L39) | Rename UI evidence to "deterministic scenario simulation" and remove statistical/proof language, or generate outcomes independently. Report evaluation split separately. | Snapshot/API assertions for wording and split metrics. | S for wording; L for independent evidence | Product claim decision |
| H2 | Medium | Router claims complete expected path but uses one-step lookahead. | [engine.py](../backend/app/engine.py#L151-L176), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md#L90-L99) | Implement recursive expected path cost including verification and all successor probabilities, or narrow the claim to one-step expected cost. | Hand-calculated 3-tier route tests, including a case where recursive and one-step choices differ. | M | Cost model definition |
| H3 | High if live | Public Azure endpoint would be unauthenticated. | [deploy-azure.ps1](../deploy/deploy-azure.ps1#L51-L83), [settings.py](../backend/app/settings.py#L11-L18) | Keep demo deployment mock-only, or require an app API key and store provider credentials as Container Apps secrets/managed identity. | Deployment smoke test: unauthorized 401; authorized request succeeds. | M | Azure environment |
| H4 | Medium | Proof E2E can pass before proof results render. | [cora.spec.ts](../frontend/e2e/cora.spec.ts#L51-L61) | Wait for both result routes and final enabled button; assert failed-small/passed-medium badges and returned answer. | Run twice from a clean temporary DB. | S | H0 UI state names |
| H5 | Medium | No commit exists and all files are untracked. | Repository state | Create reviewed initial commit/tag after fixes; document exact revision used for judging. | Clean-clone setup rehearsal. | S | All demo fixes |

### B. Should improve for hackathon quality

| Priority | Severity | Why / evidence | Files affected | Proposed correction | Tests required | Effort | Dependencies |
|---|---|---|---|---|---|---|---|
| Q1 | Medium | Candidate scores and expected-cost terms are not visible. | [engine.py](../backend/app/engine.py#L151-L176), [App.tsx](../frontend/src/App.tsx#L493-L502) | Return and display candidate cost, pass prior, exclusion, and expected path cost. | Router explanation contract and UI E2E. | M | H2 |
| Q2 | Medium | Configured evaluator chains/weights are ignored. | [evaluators.json](../backend/config/evaluators.json#L1-L12), [verification.py](../backend/app/verification.py#L63-L255) | Drive verifier selection from validated config and apply declared rubric weights or remove unsupported fields. | Per-task chain/version/weight tests. | M | Evaluator contract |
| Q3 | Low | No automated accessibility audit; select focus state omitted. | [index.css](../frontend/src/index.css#L20-L21), [cora.spec.ts](../frontend/e2e/cora.spec.ts) | Add accessible failure announcements, focus states, keyboard flow, and axe checks. | Desktop/mobile keyboard and axe tests. | S | H0 |
| Q4 | Low | Docker host was unavailable, so images were not proven. | [compose.yaml](../compose.yaml), Dockerfiles | Rehearse `compose up --build`, verify health/UI, then `down` on a known-good host. | Compose smoke script. | S | Docker Desktop/CI runner |
| Q5 | Low | README has stale test counts and broad "startup-grade" language. | [README.md](../README.md#L68-L80), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md#L260-L294) | Update counts and clearly separate implemented prototype controls from production-ready guarantees. | Documentation link/command check. | S | Final test run |

## 17. Startup-readiness backlog

### C. Required before startup pilot

| Priority | Severity | Why / evidence | Files affected | Proposed correction | Tests required | Effort | Dependencies |
|---|---|---|---|---|---|---|---|
| S0 | Critical | Cross-tenant policy/quota IDOR reproduced. | [main.py](../backend/app/main.py#L329-L372), [database.py](../backend/app/database.py#L432-L485) | Scope every project operation by tenant; centralize ownership authorization; return safe 404. | Full two-tenant matrix for every route and role. | M | None |
| S1 | Critical | External paid API can deploy with auth off and plaintext provider secret env. | [deploy-azure.ps1](../deploy/deploy-azure.ps1#L42-L83), [settings.py](../backend/app/settings.py#L11-L18) | Fail closed outside local mock mode; use Entra/OIDC or required keys; Key Vault/managed identity or Container Apps secret refs; private ingress option. | Deployment policy tests, unauthenticated abuse test, secret scan. | L | Identity design |
| S2 | High | Metadata preview and cache bypass retention promises. | [privacy.py](../backend/app/privacy.py#L27-L41), [engine.py](../backend/app/engine.py#L731-L755), [database.py](../backend/app/database.py#L582-L603) | Apply retention before every durable/in-memory cache write; fix preview key; add deletion TTL and provider-retention policy. | PII canary across runs, list/detail, cache, replay, audit, backup. | M | Data classification |
| S3 | High | Metering omits possibly billable failed provider calls and cannot reconcile invoices. | [engine.py](../backend/app/engine.py#L630-L661), [database.py](../backend/app/database.py#L487-L526) | Record request IDs, known/estimated failed usage, provider billed usage, price version, currency, and reconciliation state; reserve quota atomically. | Timeout/429/5xx accounting and concurrent quota tests. | L | Provider contracts, PostgreSQL |
| S4 | High | Quality is not defensible for generative work. | [verification.py](../backend/app/verification.py#L228-L250), [live_benchmark.py](../backend/app/live_benchmark.py#L120-L182) | Add customer-specific deterministic validators, blinded independent judges, human escalation, calibration, prompt-injection tests, and evaluator versioning. | Golden sets, inter-rater agreement, calibration/error analysis, adversarial candidates. | L | Design partner data |
| S5 | High | Gateway compatibility is partial. | [openai_compat.py](../backend/app/openai_compat.py#L12-L181) | Preserve supported request parameters, provide true upstream streaming and cancellation, standard error envelopes, idempotency, pagination, tool-call validation, and SDK compatibility matrix. | Official-client contract tests and disconnect tests. | L | Provider streaming APIs |
| S6 | High | Webhooks are queue records only. | [database.py](../backend/app/database.py#L539-L578), [main.py](../backend/app/main.py#L430-L458) | Add durable worker, signing, allowlist/DNS SSRF defense, retries/backoff, dead letter, observability, and admin controls. | Delivery/failure/replay/SSRF tests. | L | Queue, secret store |
| S7 | High | SQLite/global process state cannot support HA. | [database.py](../backend/app/database.py#L289-L299), [intelligence.py](../backend/app/intelligence.py#L49-L78), [reliability.py](../backend/app/reliability.py#L12-L43) | PostgreSQL, migrations-only startup, Redis/shared state, bounded cache TTL/eviction, distributed circuit/health, and queue-backed long jobs. | 100 rps then 1,000 rps load tests, failover, migration concurrency, recovery. | L | Infrastructure budget |
| S8 | High | Enterprise identity/governance is incomplete. | [governance.py](../backend/app/governance.py#L12-L104), [database.py](../backend/app/database.py#L183-L285) | OIDC/Entra, scoped RBAC, key expiry/rotation, service principals, per-model/provider permissions, rate limits, immutable audit export. | Authorization/property tests and penetration test. | L | S0, S1 |
| S9 | Medium | Router is static and not calibrated. | [intelligence.py](../backend/app/intelligence.py#L14-L46), [routing.json](../backend/config/routing.json#L1-L15) | Learn per-customer/task pass probabilities with confidence bounds, drift detection, cold-start priors, and offline/shadow promotion gates. | Calibration, regret, rollback, and drift tests. | L | S4, production outcomes |
| S10 | Medium | No CI, Python lock, release provenance, or operational runbook. | Repository root, [pyproject.toml](../backend/pyproject.toml), [package-lock.json](../frontend/package-lock.json) | Add locked Python resolution/SBOM, CI tests/build/audit, signed releases, IaC, backup/restore, SLO dashboards, incident runbooks. | Clean-build and disaster-recovery drills. | L | Git baseline |
| S11 | Critical/legal | Microsoft-origin ownership and commercialization permissions are unverified. | Repository/project provenance | Complete written IP, employment, hackathon, OSS, confidential-information, and outside-business review before external transfer/use. | Counsel review and provenance inventory, not a code test. | M/L | Microsoft/legal stakeholders |

## 18. Three-to-five-minute demo recommendation

1. Open `/demo` with a fresh temporary/demo database and point to **Simulated demo evidence** before discussing any number.
2. State the problem in 20 seconds: premium-by-default inference wastes spend; cheap-only routing loses quality.
3. Run classification: show `mock-small`, deterministic label verification, 47 simulated tokens, and the full caveat that cost is estimated.
4. Run reasoning: show small fail, trace-driven escalation, medium pass, and that both generation attempts are counted.
5. Show the four-strategy **scenario simulation**, especially small-only's 50% success, CORA's 100%, 3 loss cases, and 2 direct-frontier cases. Do not present the 24.69% as expected production ROI.
6. Show the control-plane trace, policies, and OpenAI/MCP integration briefly. Close on the next proof: real shadow traffic, independent evaluation, and invoice reconciliation.

Demonstrate live: easy route, escalation route, explicit failed-state handling after H0, benchmark limitations/loss cases, and one trace. Record as backup: a clean local startup, both proof requests from an empty DB, benchmark page, and API/MCP response. Do not depend on live Azure or Docker Desktop during judging.

## 19. Questions judges will likely ask

1. **"How do you know the small model's answer is correct?"** Answer with deterministic checks first, then admit generative scoring is simulated today and describe independent/human-calibrated evaluation as the next proof.
2. **"Are the savings real, and do they include failed attempts and judging?"** Say the displayed demo values are simulated estimates; successful mock generations and verification-failed attempts are included, benchmark rubric cost is estimated, provider-error billing is a known gap, and no Copilot host usage is claimed.
3. **"How is this different from Microsoft Foundry Model Router or an AI gateway?"** Position CORA around customer-specific verification, policy, audit, and cost per verified business outcome. Do not claim generic routing/failover as unique.

Trust-damaging moments: calling scripted fixtures a real benchmark, displaying savings on failure, hiding negative cases, claiming production auth/multitenancy, or implying mock tokens/costs are provider measurements.

## 20. Commercialization and IP questions

This report makes no legal determination. Before incorporation, external publication, patent filing, fundraising, licensing, or customer use, obtain professional review of:

- Microsoft Hackathon terms and submission ownership/licensing clauses.
- Employment agreement, invention assignment, moonlighting/outside-business, conflict-of-interest, and disclosure obligations.
- Whether Microsoft time, devices, tenants, credits, repositories, models, data, documentation, or confidential product knowledge were used.
- Contributor identities, contribution agreements, third-party/open-source licenses, generated-code provenance, trademarks, and dataset rights.
- Whether the idea/code must be disclosed internally before patenting or commercialization.
- Whether Azure credits, internal endpoints, telemetry, prompts, or benchmark data can leave Microsoft-controlled systems.

**Do not transfer internal code, data, prompts, credentials, documentation, or model outputs into an external startup repository until ownership and permission are confirmed in writing.** Preserve provenance and obtain counsel familiar with the applicable employment and hackathon terms.

## 21. Final go/no-go recommendation

**Hackathon: GO after H0-H5, with rating `Demo-ready with critical caveats`.** The local mock product works, the story is understandable, and the implementation demonstrates a genuine verification/escalation loop. Keep every metric explicitly framed as simulated scenario evidence.

**Startup/customer pilot: NO-GO, maturity `Prototype`.** Cross-tenant authorization and retention defects alone block customer data. Public live deployment, failed-call accounting, evaluator validity, gateway compatibility, persistence, and operations also require substantial work. A narrow shadow-mode design partnership can begin only after security fixes and legal/IP clearance, with no production decisions made by CORA.

## 22. The next five engineering tasks in exact order

1. **Fix truthfulness at the product boundary:** failed-state UI, success-conditioned savings, benchmark wording/splits, and proof E2E assertions.
2. **Close isolation and privacy defects:** tenant-scope every project route, repair metadata-only preview handling, and apply retention before cache writes.
3. **Make cost control enforceable:** account for provider-error attempts, atomically reserve/reconcile budget, attach token/price provenance, and implement full expected-path cost or narrow the claim.
4. **Create defensible evaluation evidence:** wire evaluator configuration, remove `expected_route` leakage from evaluation outcomes, add independent/human calibration, and run a permissioned live shadow benchmark.
5. **Productionize the gateway foundation:** auth-by-default deployment, managed secrets, PostgreSQL/shared state, true streaming/cancellation, rate limits, CI/locked dependencies, load/failure tests, and operational runbooks.
