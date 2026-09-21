# CORA Hackathon MVP Implementation Plan

## 1. Executive Summary

CORA is a mock-first, provider-neutral inference-governance system. It profiles each AI request, selects the least expensive model likely to satisfy the request, verifies the response, escalates when verification fails, and records cost, token, quality, latency, and routing evidence.

The primary demo surface is a selectable VS Code custom agent. A React dashboard provides the quantitative proof: CORA versus large-only, small-only, and static routing. FastAPI owns all routing decisions and telemetry; the MCP server and browser are thin clients.

The two-day critical path is:

```text
Deterministic mock routing
-> verification and escalation
-> persisted telemetry
-> VS Code MCP interaction
-> benchmark dashboard
```

Live Azure inference is optional and must never block the demonstration.

## 2. Repository Assessment

The workspace began as an empty greenfield directory. There was no code, Git repository, configuration, test suite, or reusable asset. The implementation therefore uses a new monorepo with Python and React applications, shared configuration, Docker packaging, tests, and workspace-scoped VS Code customization.

## 3. Assumptions and Decisions

- Delivery window: two days.
- Team size: 5-6 people.
- Primary interaction: workspace VS Code `CORA` agent.
- Secondary interaction: local React dashboard.
- Backend: Python 3.11+, FastAPI, Pydantic, SQLAlchemy, SQLite, Pytest.
- Frontend: React, TypeScript, Vite, Recharts, Lucide icons.
- Agent integration: official Python MCP SDK over stdio.
- Mock mode is mandatory and is the default.
- Azure access is unknown and remains an optional adapter.
- No LangGraph or Semantic Kernel for the MVP. A typed orchestration loop is clearer and sufficient.
- All mock costs, tokens, latency, and quality values are labeled simulated demo data.
- VS Code Copilot host-model tokens are unavailable to CORA and excluded from provider savings claims.

## 4. MVP Scope and Non-Goals

### MVP

- Profile requests by task, complexity, risk, context, quality, cost, and latency.
- Maintain small, medium, and large logical model tiers.
- Rank feasible escalation paths using expected total cost.
- Generate deterministic mock responses.
- Apply task-specific verification.
- Escalate within attempt, cost, and latency limits.
- Persist runs and aggregate telemetry in SQLite.
- Compare large-only, small-only, static, and adaptive CORA routing.
- Expose the workflow through FastAPI, MCP, VS Code, and React.
- Provide one-command Docker Compose startup.

### Agentic Behavior

CORA observes verification and provider state, updates its route, chooses another model when needed, and terminates when quality passes or constraints are exhausted. This closed-loop plan-act-observe-replan behavior distinguishes it from a static task-to-model mapping.

### Deferred

- Production authentication and multitenancy.
- Kubernetes and distributed job queues.
- Learned or bandit-based routing.
- Production RAG and semantic caching.
- Billing reconciliation.
- Full human-review workflow.
- Custom VS Code extension UI.
- Production safety certification.

## 5. System Architecture

```mermaid
flowchart LR
    U[User] --> A[VS Code CORA Agent]
    A --> M[MCP stdio bridge]
    M --> API[FastAPI API]
    U --> UI[React dashboard]
    UI --> API
    API --> O[CORA orchestrator]
    O --> P[Task profiler]
    O --> R[Model registry]
    O --> RP[Routing policy]
    O --> C[Cache]
    O --> V[Composable verifiers]
    O --> PA[Provider adapters]
    PA --> MM[Deterministic mock models]
    PA -. optional .-> AZ[Azure endpoints]
    O --> DB[(SQLite telemetry)]
    API --> AN[Analytics and benchmark]
    AN --> DB
    AN --> UI
```

FastAPI and MCP are transport boundaries. Domain contracts and state transitions belong in the backend core. Provider and verifier implementations remain replaceable. SQLAlchemy provides the eventual PostgreSQL migration path.

## 6. Agent Lifecycle

```text
RECEIVED
-> PROFILED
-> MODELS_FILTERED
-> MODEL_SELECTED
-> GENERATING
-> VERIFYING
-> PASSED or ESCALATING
-> COMPLETED or FAILED
```

- `RECEIVED`: validated request, constraints, run ID, and deadline.
- `PROFILED`: structured task profile and evidence.
- `MODELS_FILTERED`: eligible models and exclusion reasons.
- `MODEL_SELECTED`: ranked route and expected-cost explanation.
- `GENERATING`: response, usage, cost, and provider latency.
- `VERIFYING`: hard gates and soft quality scores.
- `PASSED`: verified answer available.
- `ESCALATING`: failed attempt and selected successor.
- `COMPLETED`: response and complete telemetry persisted.
- `FAILED`: no eligible model or a budget, deadline, provider, or attempt limit was reached.

```text
create run and deadline
profile the request
filter incompatible or unhealthy models
rank complete escalation paths
for each candidate, up to the attempt limit:
    reserve worst-case cost and latency
    generate a response
    run applicable deterministic and model-estimated checks
    persist usage, cost, latency, and verifier evidence
    if all mandatory checks pass:
        return the verified response
    if no feasible successor remains:
        fail safely
    record escalation and select the next model
```

Quality failures never retry the same model. Transient provider errors may retry once when the remaining budget and deadline permit. Every attempt counts toward cost, tokens, and latency.

## 7. Component Design

### Task Profiler

`TaskProfile` contains task type, complexity, risk, reasoning, tool and grounding requirements, output format, context length, token estimates, quality threshold, maximum cost, maximum latency, and profiling reasons.

Precedence is user constraints, deterministic rules, optional classifier, then safe defaults. The profile controls model filtering, route scoring, output limits, and verifier selection.

### Model Registry

Each model records ID, provider, deployment, tier, task support, context window, structured-output and tool capabilities, token prices, historical success, latency, availability, and health. Endpoints, deployments, prices, and credentials must remain configurable.

The MVP defines `mock-small`, `mock-medium`, and `mock-large` behind the same provider interface intended for Azure.

### Routing

For candidate model $m$:

$$
E[C(m)] = C_m + (1-p_m)E[C(\text{best feasible successor})]
$$

The router rejects candidates that violate capability, risk, context, health, cost, or latency constraints. It compares small-first, medium-first, and direct-large paths. Selection explanations include exclusions, estimated direct cost, pass probability, expected path cost, and policy version.

### Verification

- Classification and grammar: allowed-label and exact-match checks.
- Extraction: JSON Schema, completeness, field-level matching, and business rules.
- Summarization: format and length gates, grounding checks, then an optional rubric judge.
- Rewriting: constraint gates and a rubric judge.
- Reasoning: predefined safe tests or expected-result checks.
- Ad quality: required claims, format, and rubric dimensions.
- Policy review: deterministic policy/evidence checks plus human review for ambiguity.

Deterministic failures cannot be overruled by an LLM judge. Rubric results are labeled model-estimated, use structured outputs, and treat evaluated text as untrusted content.

### Token Optimization

MVP controls include token estimation, context pruning, relevant-context selection, output caps, compact prompt templates, exact caching, early termination, avoiding unnecessary classifier/judge calls, and benchmark batching.

Model-tier savings and token-volume savings are reported separately. Failed attempts and judging calls are never omitted.

## 8. API and Data Model

### Endpoints

- `POST /api/v1/agent/run`
- `POST /api/v1/evaluate`
- `POST /api/v1/benchmark/run`
- `GET /api/v1/models`
- `GET /api/v1/runs`
- `GET /api/v1/runs/{run_id}`
- `GET /api/v1/dashboard/summary`
- `GET /api/v1/health`

Representative request:

```json
{
  "prompt": "Classify this support ticket: Reset password",
  "task_type": "auto",
  "constraints": {
    "quality_threshold": 0.9,
    "max_cost_usd": 0.01,
    "max_latency_ms": 3000
  },
  "mode": "mock",
  "compare_baseline": true
}
```

The response includes the run ID, answer, task profile, attempts, lifecycle trace, verifier results, cost, tokens, latency, quality, baseline comparison, and demo-data label.

### Entities

- Run and final outcome.
- Request profile.
- Model registry snapshot.
- Model attempt.
- Verification result.
- Token usage and estimated cost.
- Lifecycle event.
- Cache event.
- Benchmark execution and item.

Live mode defaults to metadata-only retention. Raw prompts, context, credentials, authorization headers, and full provider error bodies must not be persisted.

## 9. Routing and Verification Strategy

Pass probability is segmented by model tier, task type, risk, and quality threshold. Sparse history falls back to conservative configured priors. A route passes only when all mandatory deterministic gates pass and the combined quality score reaches the request threshold.

Exact-label tasks report accuracy. Generative tasks report verified quality, not accuracy. All benchmark strategies use identical requests, context, output limits, and verifier versions.

## 10. User Interface

### VS Code Agent

The workspace agent calls only CORA MCP tools. It returns the answer first, followed by model tier, attempts, verification score, estimated provider cost, provider tokens, large-only comparison, lifecycle trace, mock/live label, and dashboard link.

### Dashboard

- **Overview:** cost savings, token reduction, verified quality, escalation, and strategy chart.
- **Playground:** example selection, prompt, threshold, run action, answer, costs, and lifecycle trace.
- **Benchmark:** large-only, small-only, static, and CORA comparison.
- **Model Registry:** tiers, prices, context, latency, capabilities, and health.
- **Workload Profiles:** operational, analytical, and risk-sensitive request behavior.

The dashboard is an operational interface rather than a marketing landing page. It must remain readable on desktop and mobile and visibly label mock data.

## 11. Evaluation and Metrics

The target benchmark contains 24 versioned fixtures: three each for classification, extraction, summarization, rewriting, complex reasoning, grammar classification, ad quality, and policy-sensitive ad review. Use eight development cases and sixteen locked evaluation cases. Do not tune routing on the locked set.

Metrics:

$$
C=\sum_i\left(\frac{t_i^{in}}{10^6}p_i^{in}+\frac{t_i^{out}}{10^6}p_i^{out}\right)
$$

$$
Savings=100\frac{C_{baseline}-C_{CORA}}{C_{baseline}}
$$

$$
VBV/\$=\frac{\sum_i w_i\mathbf{1}(pass_i)\min(q_i/q_i^{min},1)}{C}
$$

Also report cost per successful task, quality retention, first-attempt success, escalation rate, average attempts, token reduction, mean/p95 latency change, cache-hit rate, and tier distribution. Business weights must be declared before benchmark execution.

## 12. Security and Reliability

- Secrets only through environment variables and later Managed Identity/Key Vault.
- Localhost binding by default.
- Validated payload and context limits.
- Provider and overall request timeouts.
- Bounded retries, attempts, escalations, and cost reservations.
- Metadata-only storage with configurable retention.
- Prompt and output treated as untrusted data.
- Judges receive no tools or secrets and use constrained schemas.
- High-risk uncertainty is returned as `review_required` or withheld.
- Provider failures use safe public errors and internal reason codes.
- Mock fallback must be explicit and never masquerade as live inference.

## 13. Repository Structure

```text
.github/agents/          VS Code CORA agent
.vscode/mcp.json         Workspace MCP launch configuration
backend/app/             API, schemas, routing engine, database, MCP bridge
backend/tests/           Pytest API and MCP tests
frontend/src/            React dashboard and API integration
config/                  Model and routing configuration (planned)
data/benchmarks/         Versioned evaluation fixtures (planned)
docs/                    Architecture, metrics, demo, and this plan
compose.yaml             Local container stack
README.md                Setup and demonstration entry point
```

## 14. Phased Backlog

| ID | Task | Dependencies | Acceptance | Size | MVP | Status |
|---|---|---|---|---|---|---|
| P0-1 | Initialize Git and monorepo | None | Root repository and manifests exist | S | Yes | Complete |
| P0-2 | Freeze API/domain contracts and metrics | P0-1 | Typed request, model, attempt, verifier, and metric contracts | M | Yes | Complete |
| P0-3 | Create 24-fixture locked benchmark | P0-2 | Eight task families with dev/evaluation split | M | Yes | Complete |
| P1-1 | Add SQLite persistence | P0-2 | Runs persist and dashboard aggregates correctly | M | Yes | Complete |
| P1-2 | Add provider contract and deterministic mock tiers | P0-2 | Repeated calls return deterministic output and usage | M | Yes | Complete |
| P1-3 | Implement profiling and filtering | P0-2 | Profiles and exclusion reasons are explainable | M | Yes | Complete |
| P1-4 | Expose health, model, run, history, and summary APIs | P1-1..3 | API runs and persists a mock request | M | Yes | Complete |
| P1-5 | Add MCP bridge and VS Code agent | P1-4 | Official MCP client discovers and invokes CORA tools | M | Yes | Complete |
| P2-1 | Add deterministic verifier suite | P0-3 | Task mapping and hard gates pass tests | L | Yes | Complete |
| P2-2 | Add expected-path router | P1-2..3 | Costs, constraints, and escalation affect selection | L | Yes | Complete |
| P2-3 | Complete lifecycle, bounds, escalation, and cache | P2-1..2 | Easy passes small; hard escalates; limits fail safely | L | Yes | Complete |
| P3-1 | Build dashboard shell and API client | P1-4 | Responsive UI loads live metrics | M | Yes | Complete |
| P3-2 | Build Playground and Routing Trace | P2-3 | Both canonical scenarios display attempt evidence | L | Yes | Complete |
| P3-3 | Build Analytics, Registry, and Benchmark | P4-2 | Required KPI and comparison views render | L | Yes | Complete |
| P4-1 | Implement four benchmark strategies | P2-3 | Identical fixtures and verifiers used for each strategy | L | Yes | Complete for demo fixtures |
| P4-2 | Implement metric aggregation | P1-1,P4-1 | Aggregates match hand-calculated fixtures | M | Yes | Complete |
| P5-1 | Add Azure provider adapter | P1-2 | Configured deployment passes provider contract tests | M | Stretch | Complete |
| P6-1 | Unit, integration, and MCP tests | MVP code | Demo-critical suite passes | L | Yes | Complete: 40 backend + 6 E2E |
| P6-2 | Docker packaging and startup | P1-4,P3-3 | Compose validates and services become healthy | M | Yes | Complete |
| P6-3 | Security, accessibility, and docs pass | P6-1..2 | No secrets and limitations documented | M | Yes | Complete |
| P6-4 | Rehearse the 3-5 minute demonstration | P6-2 | Two consecutive rehearsals finish under five minutes | S | Yes | Pending |
| P7-1 | PostgreSQL, semantic cache, RAG, learned router | Post-demo data | Shadow-tested production path | L | No | Deferred |

Critical path for remaining work: expand fixtures and verifiers, add cache/retry behavior, rehearse the demonstration, then optionally add Azure.

## 15. Team Work Allocation

- Backend lead: contracts, orchestration, API, and integration reviews.
- Applied science: profiler, pass priors, expected-cost routing, and calibration.
- Evaluation: fixtures, verifiers, benchmark fairness, and metric validation.
- Frontend: dashboard, charts, responsive behavior, and API integration.
- Agent/DevOps: MCP, VS Code agent, Docker, and optional Azure adapter.
- Product/demo: narrative, responsible-AI review, exploratory QA, and rehearsal.

Integration checkpoints are contracts at hour two, mock API by hour six, VS Code and browser paths by day-one end, benchmark summary by day-two noon, and scope freeze for final rehearsals.

## 16. Test Strategy

Unit tests cover profiling, filtering, expected-cost ranking, budget enforcement, cost formulas, verification, and deterministic mocks. Integration tests cover API validation, persistence, small-model success, failed verification, escalation, maximum attempts, provider failure, and dashboard aggregation. MCP tests use the official in-memory client. Browser E2E tests should cover the easy and escalation paths.

Minimum demo gate:

- Backend and MCP tests pass.
- Frontend typecheck, production build, and lint pass.
- Compose configuration validates.
- Easy request selects small and passes.
- Hard request escalates and passes.
- Dashboard displays populated cost, token, quality, and escalation metrics.
- No credentials are committed.
- Mock data is clearly labeled.

## 17. Demo Script

1. Show the large-only baseline and explain capability waste.
2. Select CORA in the VS Code agent picker.
3. Submit `Classify this support ticket: Reset password`.
4. Show the small-model selection, deterministic verification, and savings.
5. Submit the reasoning example with expected answer `42`.
6. Show small-model failure, automatic medium-tier escalation, and successful verification.
7. Open the dashboard and compare large-only, small-only, static, and CORA routing.
8. Highlight verified quality, estimated cost savings, token reduction, and escalation rate.
9. Conclude with the Microsoft-wide inference-governance opportunity.

Backup: run entirely in mock mode using the same APIs, agent, and dashboard. Keep all simulated values visibly labeled and do not present them as production evidence.

## 18. Risks and Mitigations

- **Unreliable judge:** deterministic gates first, structured evidence, uncertainty and human review.
- **Incorrect quality estimates:** conservative priors, locked evaluation set, later calibration.
- **Escalation costs more than direct-large:** compare complete expected paths and display negative savings.
- **Price changes:** version and date configuration; never hardcode credentials.
- **Multi-attempt latency:** deadline reservation and direct-large routing for strict SLAs.
- **Small dataset:** disclose sample size and expand after the hackathon.
- **Privacy:** metadata-only retention, hashing, redaction, and TTLs.
- **Vendor coupling:** provider-neutral interfaces and normalized usage.
- **Endpoint failure:** deterministic mock mode and explicit provider health.
- **Prompt injection against judges:** delimit untrusted content, remove tools/secrets, and prefer deterministic disagreement.
- **Misleading demo metrics:** label simulations and include every failed attempt.

## 19. Open Questions

- Which Azure deployments, quotas, and approved prices are available?
- Which task types should receive non-uniform business-value weights?
- What prompt-retention policy is acceptable for a live pilot?
- Is a live rubric judge required for judging, or is deterministic verification sufficient?
- Who owns adjudication of high-risk policy examples?

Planning defaults remain mock-only, equal business weights, metadata-only retention, deterministic verification, and workspace-scoped agent distribution.

## 20. Recommended Next Action

The Horizon 1 hackathon MVP is complete: configurable registry, 24-case benchmark, composable verifiers, exact caching with retries and deadlines, normalized telemetry with Alembic migrations, the full analytics dashboard, and 40 backend plus 6 Playwright tests. The next action is to deploy the website to Azure with the provided script and rehearse the demo script end to end; then begin Horizon 2 starting with the OpenAI-compatible gateway (S1).

## 21. Startup Evolution Roadmap (Horizon 2)

CORA becomes a quality-aware inference control plane: a drop-in layer between applications and model providers that guarantees a quality target at the lowest defensible cost with auditable evidence. The hackathon MVP is the kernel; these phases turn it into a product.

| Phase | Capability | Value | Builds on |
|---|---|---|---|
| S1 | OpenAI-compatible gateway (`/v1/chat/completions`) wrapping the orchestrator | One-line base-URL swap gives customers routing and savings | Current `agent/run` |
| S2 | Multi-provider adapters (OpenAI, Azure, Anthropic, local) plus health failover | Resilience; routing spans providers, not just tiers | `Provider` protocol, Azure adapter |
| S3 | Auth (API keys/OIDC), tenancy, per-tenant budgets and rate limits | Safe multi-customer operation | Structured telemetry rows |
| S4 | Usage metering and billing; platform fee separate from pass-through cost | Monetization tied to demonstrated savings | Per-run token/cost telemetry |
| S5 | Shadow mode and offline traffic replay | Risk-free proof of value on real traffic | Deterministic runs, persisted routes |
| S6 | Semantic cache (with mandatory re-verification) and retrieval | More token reduction, quality still verified | Exact-cache discipline |
| S7 | Learned routing (calibrated classifier/bandit) behind hard constraints | Accuracy compounds with traffic — a data moat | Router `p_pass` interface |
| S8 | Governance, audit, data residency, PII redaction, private deploy, human review | Unlocks regulated and enterprise buyers | Metadata-only retention |
| S9 | PostgreSQL, distributed cache, async workers, SLOs | Production-grade scale | SQLAlchemy boundaries |

Sequencing: S1 -> S2 -> S3 -> S4 yields a sellable product; S5 accelerates sales; S6/S7 deepen the moat; S8/S9 unlock enterprise and scale.

## 22. Startup-Ready Architecture Boundaries

The MVP already encodes the seams Horizon 2 needs, so growth is additive. The Azure adapter, provider protocol, configurable mode/CORS, and same-origin hosting added in the current build are the first concrete steps of S2 and the hosting foundation.

| Startup capability | MVP seam already in place | Work to productionize |
|---|---|---|
| OpenAI-compatible gateway | Single `agent/run` orchestrator entry; thin transports | Add `/v1/*` routes onto the same call |
| Multi-provider + failover | `Provider` protocol with `generate`/`health`; mock and Azure behind it; provider errors escalate | Add more adapters and circuit breaking |
| Multi-tenancy | Structured run/attempt/verification rows | Add `tenant_id` scoping and isolation |
| Auth + quotas | API/MCP are the only entry points; configurable CORS | Add gateway auth, keys, per-tenant budgets |
| Metering + billing | Per-run token, attempt, and estimated-cost telemetry | Aggregate per tenant; export usage records |
| Shadow mode / replay | Deterministic runs and persisted route records | Add non-blocking scoring and replay |
| Semantic caching | Versioned exact-cache and re-verification discipline | Add embedding similarity plus re-verify |
| Learned routing | Router isolates `p_pass` behind an interface | Swap in a trained model; keep hard constraints |
| Governance / residency / PII | Metadata-only retention, redaction points, safe errors | Add audit, policy, residency, redaction |
| PostgreSQL scale-out | SQLAlchemy models and repository boundaries | Change the connection URL and add migrations |

Invariants protected during the hackathon: routing/verification never leak into transports; providers/verifiers stay behind interfaces; prices, endpoints, and credentials stay in configuration; every decision is persisted as queryable telemetry; savings always separate provider pass-through from CORA behavior and include failed attempts.

## 23. Startup Definition of Done (Horizon 2 entry)

Horizon 2 is entered when: an external OpenAI-SDK app calls CORA with only a base-URL change (S1); two live providers route with failover (S2); tenants are isolated with enforced budgets (S3); per-tenant usage and savings are metered and exportable (S4); and shadow mode proves savings on a prospect's real traffic without touching production (S5). Meeting S1-S5 converts the hackathon kernel into a minimally sellable control plane.

## 24. Commercial Foundation Delivered

The following industry-oriented capabilities are implemented in the codebase around the routing core. Status legend: **Implemented** (working, tested), **Foundation** (working interface/skeleton pending external services or data), **External/Next** (requires infrastructure or certification outside this build).

### Adoption and integration

- OpenAI-compatible `POST /v1/chat/completions` with buffered verified streaming — Implemented.
- OpenAI-compatible `POST /v1/responses`, response retrieval, and `GET /v1/models` — Implemented.
- Tool-call and structured-output (`json_object`) mapping with tool-capable model enforcement — Implemented.
- Forced-tier routing (`small`/`medium`/`large`) and adaptive `cora-auto` selection — Implemented.
- Shadow mode comparing a forced model against CORA without changing the primary response — Implemented.
- Offline replay: zero-cost `trace-only` and rerouting `shadow` with measured deltas — Implemented.

### Multi-tenancy, governance, and privacy

- Projects, hashed API keys, and `user`/`admin`/`billing_reader` roles — Implemented.
- Per-project request/token/cost quotas with denial and audit — Implemented.
- Project routing policies (min quality, cost/latency ceilings, allowed tiers/providers) with versioning — Implemented.
- Configurable retention (`metadata_only`, `pii_redacted`, `full`) with content-field PII redaction — Implemented.
- Usage metering, estimated billing export, and immutable audit events — Implemented.
- Cross-project run isolation — Implemented and regression-tested.
- SSO/SCIM, real invoicing, and formal compliance (SOC 2, ISO, GDPR attestation) — External/Next.

### Routing, providers, and intelligence

- Provider registry dispatching mock, Azure, and generic OpenAI-compatible backends — Implemented.
- Per-model circuit breaking with cooldown and recovery — Implemented.
- Learned-router interface replacing hard-coded priors, with calibration (ECE) utilities — Foundation.
- Privacy-preserving semantic cache (hashed token signatures, project-scoped) with mandatory re-verification — Implemented.
- Versioned evaluator registry surfaced through `GET /api/v1/evaluators` — Implemented.
- Webhook subscriptions and durable outbound event queue — Foundation (delivery worker is External/Next).
- Trained learned-routing model, embedding-based semantic similarity, and distributed job queue — External/Next.

### Test coverage

65 backend and MCP tests and 8 Playwright browser tests cover the hackathon core and this commercial foundation. All monetary values remain estimates, and mock-mode telemetry is labeled simulated demo data.
