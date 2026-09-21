# CORA Hackathon Submission

## Title

**CORA - Cost-Optimized Routing Agent**

## Tagline

Optimize context, route to the least expensive feasible model, verify every answer, and spend more only when evidence requires it.

## Executive challenge alignment

CORA addresses the **Zero Waste AI** challenge by optimizing cost per verified successful task rather than claiming generic token reduction. It combines context optimization, provider-neutral model routing, deterministic verification, bounded recovery, and complete attempt accounting. Its full-system benchmark now pays for five quality-guard fallbacks before allowing a bounded simulated claim.

## Topic challenges

- AI cost is shaped by context, model choice, retries, escalation, and verification, not one token counter.
- A cheap first call can be more expensive if it fails and causes an unaccounted retry.
- Compression can remove evidence needed for correctness.
- Provider-specific routing and static rules limit governance and portability.
- Savings claims are easy to overstate when mock values, failed attempts, host-model use, and quality regressions are hidden.

## Problem

Applications commonly send routine and difficult requests to the same premium model. Teams then lack a consistent answer to four questions: Which context is necessary? Which model is sufficient? Did the response pass the task's checks? What did the complete verified outcome cost?

## Project

CORA is an inference control plane exposed through FastAPI, an OpenAI-compatible gateway, MCP, CLI, Python and TypeScript SDKs, and a React dashboard. It profiles each request, enforces project policy, chooses an original or optimized context representation, selects a model/provider path, verifies against original evidence, recovers or escalates within budget, and records the full trace.

## How Built

- FastAPI and MCP transports remain thin; `CoraEngine` owns routing behavior.
- Provider-neutral contracts isolate models, context optimizers, verifiers, task profilers, telemetry, and storage.
- Built-in deterministic optimizers cover structured JSON, repeated logs, RAG/prose, conversation/tool output, code-safe paths, and images.
- Verification drives restore, retry, model escalation, failure, or `REVIEW_REQUIRED`.
- SQLAlchemy/Alembic persistence records runs, attempts, verifications, optimization, recovery, governance, money, and audit evidence.
- React/Vite presents plan, provenance, all-attempt economics, loss cases, plugin readiness, and a one-click judge mode.
- Docker Compose supports local SQLite and a production-posture PostgreSQL TLS stack.

## Innovation

1. **Joint decision:** Context representation and model route are planned together.
2. **Verified-task economics:** Failed, retried, recovered, and escalated attempts stay in cost, token, and latency totals.
3. **Original-evidence recovery:** Compression is reversible where supported, and verification can restore original context before spending on a larger model.
4. **Claim containment:** A lower simulated cost does not become a savings claim until every fixture meets the relative-quality gate or a paid safe fallback restores quality.
5. **Provider-neutral extensibility:** B1-B5 runtime integration supports LLMLingua, LiteLLM, TruLens, Semantic Router, and OTLP while keeping packages optional, absent from the default install, and disabled by default.

## Architecture

Transports call a single policy core. The core profiles and inspects, applies governance, plans context/model/provider/verifier/fallback candidates, executes, verifies, recovers, and persists evidence. Local demos use SQLite; production posture requires PostgreSQL `verify-full` TLS, API authentication, encrypted references, and explicit hosts. See [Architecture](ARCHITECTURE.md).

## Impact evidence

All benchmark cost, token, latency, quality, and savings metrics are **simulated demo data**. There were no live provider calls, invoices, or human ratings. VS Code Copilot host-model usage is excluded.

On frozen `cora-superset-v1` version 1.1.0 with 18 evaluation fixtures:

- Compression-only: simulated demo cost per verified success moved from $0.00112862 to $0.00078785; simulated demo tokens moved from 3,325 to 2,361 (3325 to 2361 in the artifact); simulated demo average quality was unchanged at 0.9411.
- Full CORA: five cheaper candidates missed the 2% relative-quality floor. After retaining those attempts and paying $0.00667600 for safe fallbacks, simulated cost per verified success was $0.00082641 versus $0.00112862 for large original. Final average and maximum fixture regression were 0%, making a 26.78% modeled reduction eligible on this frozen simulated benchmark.
- The artifact still exposes nine loss cases, 13 compression refusals, five route-quality fallbacks, and all failed-attempt costs.
- Four curated cases record actual local optimizer execution for JSON, logs, RAG text, and conversation text; downstream model outcomes remain simulated demo data.
- Experimental routing has only 16 fixtures and 32 observations and is not production.

See [Benchmark Methodology](BENCHMARK_METHODOLOGY.md) and [Benchmark Results](BENCHMARK_RESULTS.md).

## Responsible AI

CORA treats quality and policy constraints as hard gates. Verification uses original evidence; unsafe or unverified high-risk results do not receive successful answers or savings claims. Metric provenance is explicit, unfavorable cases remain visible, experimental routing defaults to 0% canary allocation, and operators retain a kill switch. The corpus is not a fairness study, and no human-review operation was exercised. See [Responsible AI](RESPONSIBLE_AI.md).

## Security and privacy

P0 remediation added Decimal/`Numeric(20, 8)` money, chained tamper-evident audits with `legacy-unverified` historical status, an executable legal-hold-aware hard-deletion lifecycle, and mandatory PostgreSQL `verify-full` TLS in production posture. MCP supports environment-based API-key or bearer-token auth. Security scanning remains limited and is not a certification. See [Security and Privacy](SECURITY_AND_PRIVACY.md).

## Scalability

The architecture separates transports/policy from provider and persistence contracts and supports PostgreSQL plus bounded plugin/telemetry queues. That is a scaling foundation, not scale proof. In final-polish validation, the uncached PostgreSQL production path recorded p95 987.16 ms with 0 errors against a 500 ms target. A repeated exact-cache run passed at p95 451.75 ms, but is not presented as uncached routing evidence.

## Startup path

Start with one permissioned, shadow-mode design partner whose workload has repeated context and mixed task difficulty. Establish the current route as baseline, pre-register quality and cost gates, then canary only after representative evidence passes. See [Startup Pilot](STARTUP_PILOT.md).

## Limitations

CORA is **hackathon ready with limitations**, not customer-production ready. The initial audit scored hackathon 82/100, production 34/100, and startup customer pilot 41/100. P0 controls, authenticated MCP, integrated optional runtime hooks, healthy TLS Compose, backup/restore at migration 0012, and a passing PostgreSQL SLO materially improve the implementation. They do not establish live economics, human quality evidence, comprehensive security scanning, or a 100% score. See [Known Limitations](KNOWN_LIMITATIONS.md) and [Release Readiness](RELEASE_READINESS.md).

## Demo video

Recommended recording: 2 minutes 45 seconds, using [Judge Demo Script](JUDGE_DEMO_SCRIPT.md).

1. Open on `/demo` with the simulated-data badge visible.
2. Frame the waste problem and why static/provider-native alternatives are insufficient.
3. Click **Run proof** and show routine pass plus verified escalation.
4. Show the actual local JSON optimization and policy-review refusal.
5. Show the five paid quality-guard fallbacks, zero final regression, and eligible 26.78% simulated claim.
6. Close on the pilot path and exact governance statement.

## 30-second pitch

CORA reduces AI waste by treating model capability as a budget. It optimizes context, routes each request to the least expensive feasible model, verifies against original evidence, and escalates when checks fail. Every attempt stays in the bill. On our frozen simulated benchmark, five cheap candidates missed the quality floor; CORA paid for safe fallbacks, preserved final quality, and still modeled a 26.78% reduction in cost per verified success.

## 90-second pitch

Most applications choose a model before they know how difficult the request is, then hide retry costs and assume a response is good enough. CORA turns that into a measurable control loop. It profiles the task, enforces project policy, chooses an optimized or original context, routes across provider-neutral model tiers, verifies against original evidence, and restores, retries, escalates, fails, or requests review within a hard budget.

The implementation is available through FastAPI, OpenAI-compatible APIs, MCP, SDKs, CLI, and a React evidence dashboard. It records every attempt and exposes why a plan was chosen. P0 hardening added precise money, chained audit integrity, legal-hold-aware deletion, production TLS, and authenticated MCP.

Our evidence is deliberately bounded. The 18-fixture frozen benchmark is simulated demo data, with no live calls, invoices, humans, or host-model costs. Compression-only reduced simulated verified cost and tokens with unchanged average quality. Full CORA initially found five candidates 6% below the reference, retained their costs, executed five large-tier fallbacks, and finished with 0% maximum regression and a 26.78% modeled reduction. The next step is a permissioned shadow pilot with real provider usage and independent quality review.

## 3-minute pitch

Use the verbatim, timed [Judge Demo Script](JUDGE_DEMO_SCRIPT.md). Its spoken path is 2 minutes 45 seconds and covers the problem, alternatives, two executed routes, optimizer evidence, refusal behavior, benchmark claim gate, Responsible AI boundary, startup path, and exact closing.