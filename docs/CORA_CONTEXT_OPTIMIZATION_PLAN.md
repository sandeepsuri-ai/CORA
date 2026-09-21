# CORA Context Optimization Engineering Plan

**Status:** Approved implementation plan  
**Date:** 2026-09-17  
**Scope:** Planning only. This document does not implement product behavior.  
**Product:** CORA, Cost-Optimized Routing Agent

## 1. Executive Decision

CORA should **build and ship a small independent deterministic optimization layer, while exposing a pluggable compression-provider interface that can support an optional Headroom adapter later**.

The built-in layer is the hackathon path because it is auditable, deterministic, small enough to harden, compatible with CORA's existing MCP 2.x dependency, and can participate directly in CORA's routing, verification, recovery, privacy, and telemetry contracts. Headroom should not be a mandatory dependency or copied into CORA. A Phase 7 adapter is justified only after an isolated benchmark shows incremental quality-adjusted savings and the dependency, telemetry, platform, and license posture passes review.

CORA's differentiator is the joint decision:

$$
\operatorname*{minimize}_{p \in \mathcal{P}}
\frac{\mathbb{E}[C_{\text{optimization}} + C_{\text{routing}} + C_{\text{in}} + C_{\text{out}} + C_{\text{verify}} + C_{\text{recovery}} + C_{\text{escalation}}]}{P(\text{verified success} \mid p)}
$$

subject to quality, latency, request budget, privacy, context-window, provider, and reliability constraints. The optimizer must be allowed to choose no compression, a stronger model, a larger output budget, or early escalation when those choices lower expected cost per verified success.

## 2. Scope and Non-Goals

### Hackathon outcome

Deliver one demonstrable control loop:

1. Profile task, risk, exactness, evidence, and content.
2. Select no, conservative, balanced, or aggressive deterministic optimization.
3. Jointly select context representation, provider/model, output budget, reasoning effort, verifiers, and fallback sequence.
4. Generate and verify against the original evidence.
5. Attribute failure and perform one bounded restore/retry/escalation action at a time.
6. Report every attempt and optimization cost with explicit measured, estimated, simulated-demo, or live-provider provenance.

### Not in the initial MVP

- Learned or opaque compression decisions.
- Semantic response caching beyond the existing experimental cache.
- Production multi-region storage, customer billing, or enterprise key management.
- Full Python SDK, general-purpose gateway, or expanded MCP tool suite.
- Mandatory Headroom, remote compression services, or Headroom code copied into CORA.
- Claims of production quality, benchmark parity, or savings based only on mock mode.

## 3. Repository Assessment

### 3.1 Worktree and repository state

- The workspace is a Git repository on `master` with no commits.
- `git diff` is empty because every workspace path is currently untracked.
- Existing files must be treated as user work. Implementation must not initialize, stage, commit, delete, or rewrite unrelated paths without a separate request.
- The only file added during this planning phase is `docs/CORA_CONTEXT_OPTIMIZATION_PLAN.md`.

### 3.2 Current capability inventory

| Area | Current state | Primary files | Assessment |
|---|---|---|---|
| Orchestration | Working synchronous request-to-verification loop | `backend/app/engine.py` | Preserve as policy owner; split calculations into collaborators without moving policy into transports. |
| Task profiling | Eight task types, keyword inference, low/medium/high complexity and risk | `backend/app/engine.py`, `backend/app/schemas.py` | Reusable but missing exactness, evidence criticality, content structure, and compression-risk fields. |
| Model registry | Three configurable tiers with price, context, capability, health, and latency metadata | `backend/config/models.json`, `backend/app/configuration.py` | Reuse; extend with output/reasoning/provider-cache capabilities. |
| Routing | Recursive expected path cost using static priors blended with local history | `backend/app/engine.py`, `backend/app/intelligence.py`, `backend/config/routing.json` | Strong base. It currently prices model attempts, not optimization, verification, restoration, or output-budget alternatives. |
| Providers | Mock, Azure OpenAI, generic OpenAI-compatible, and registry dispatch | `backend/app/engine.py`, `backend/app/settings.py` | Provider-neutral base exists. Live paths are fake-tested, not proven with production traffic. |
| Output shaping | Verbosity instruction and reasoning effort fields; OpenAI adapter supports reasoning effort | `backend/app/engine.py`, `backend/app/openai_compat.py`, `backend/app/schemas.py` | Partial. Output budget is inferred as 80/180 and provider `max_tokens` is roughly doubled; caller budget is not a first-class planned variable. |
| Verification | Deterministic task chains for shape, fields, labels, exact match, numeric checks, lexical grounding, business rules, length, and a tier-based mock rubric | `backend/app/verification.py`, `backend/config/evaluators.json` | Reuse deterministic gates. Grounding and rubric are weak; compressed attempts are not explicitly checked against immutable original evidence. |
| Recovery | Provider retry, circuit breaker, then next model tier; max three attempts | `backend/app/engine.py`, `backend/app/reliability.py` | Working but not attributable. No restore-context or increase-output-budget action exists. |
| Context optimization | JSON minification/table encoding, consecutive log dedup, paragraph dedup, Python AST unparse, image conversion, local TTL retrieval | `backend/app/context_optimization.py` | Useful prototype. It is a single heuristic dispatcher, always runs when requested, has no task-aware plan, levels, risk score, tenant-scoped references, or provider interface. |
| Token accounting | Character estimate in routing and optimization; provider-reported usage supported on live paths | `backend/app/engine.py`, `backend/app/context_optimization.py` | Provenance exists, but tokenization is duplicated and estimates are not model-aware. |
| Cost accounting | All successful, failed, and retried attempts are included | `backend/app/engine.py`, `backend/app/database.py` | Critical invariant to preserve. Optimization and verification costs need explicit components. |
| Caching | Exact persisted cache and process-local token-set semantic cache, with re-verification | `backend/app/engine.py`, `backend/app/intelligence.py`, `backend/app/database.py` | Preserve exact cache. Treat semantic cache as experimental; compression must not rewrite frozen provider-cache prefixes. |
| Privacy/governance | Retention modes, basic PII redaction, API keys/roles, tenant/project policy and quotas | `backend/app/privacy.py`, `backend/app/governance.py`, `backend/app/main.py`, `backend/app/database.py` | Reuse policy boundary. Current compression retrieval is process-local and keyed only by ID, so tenant authorization must be added before durable restoration. |
| Persistence | Normalized runs, attempts, verification, tokens, traces, cache, governance, usage, replay, and benchmark records | `backend/app/database.py`, `backend/migrations/versions/` | Reuse and add optimization/execution/recovery records through Alembic. Raw sensitive content remains opt-in. |
| APIs | Agent run, optimize/retrieve, evaluate, benchmark, runs, dashboard, health, OpenAI chat/responses | `backend/app/main.py`, `backend/app/openai_compat.py` | Most required endpoints exist. Evolve additively and retain compatibility aliases. |
| MCP | Run, compress, retrieve, benchmark, simulated study, dashboard | `backend/app/mcp_server.py` | Reuse thin HTTP bridge. Do not implement all proposed tools for MVP. |
| Dashboard | Overview, playground trace, benchmark, context tools, models, governance, demo views | `frontend/src/App.tsx`, `frontend/src/App.css`, `frontend/src/JudgeDemo.tsx` | Extend current operational UI rather than adding a marketing page. |
| Benchmark | Four routing strategies over a frozen task dataset; deterministic simulated panel and optional live benchmark | `backend/app/benchmark_metrics.py`, `backend/app/live_benchmark.py`, `backend/data/benchmarks/cora-v1.json` | Honest baseline exists but does not compare the four required context/routing arms or compression-negative workloads. |
| Tests/build | Pytest suite, TypeScript/Vite build, Oxlint, Playwright, Compose validation | `backend/tests/`, `frontend/e2e/cora.spec.ts`, `.github/workflows/ci.yml` | Use as gates. Mock metrics must remain labeled simulated demo data. |

### 3.3 What is mocked or partial

- Default inference is deterministic mock behavior. Mock cost, quality, latency, and token values are simulated demo data, even when produced by real code paths.
- Azure/OpenAI providers are adapter-tested with fakes; no production reliability or invoice reconciliation is established.
- Tier rubric scores are constants, not independent quality measurements.
- The large-model baseline is a counterfactual estimate using observed output volume, not always a paid baseline call.
- Character-based token counts are estimates; provider-reported usage is measured only when a live provider returns it.
- Historical routing updates are local heuristics after a minimum sample count, not a trained or continuously validated policy.
- Reversible context storage and shared memory are process-local. They do not survive restart or provide a production tenant-isolation boundary.
- Semantic cache, learning recommendations, live benchmark, replay, and webhooks are partial or experimental; webhook delivery is not complete.

### 3.4 Capabilities to preserve

1. Existing request and response defaults, route strategies, and OpenAI-compatible shapes.
2. Thin FastAPI and MCP transports; behavior remains owned by `backend/app/engine.py` and injected collaborators.
3. Deterministic mock outcomes and all mock/live metric labels.
4. All-attempt token, cost, and latency totals, including provider failures and escalation.
5. Fail-closed verification and `REVIEW_REQUIRED` for unresolved high-risk work.
6. Retention modes, policy tightening, tenant/project scoping, and quota checks.
7. Exact-cache behavior and provider prompt-cache preservation.
8. Frozen benchmark splits, disclosed loss cases, and reproducible seeds.
9. Current standalone context endpoints, MCP `cora_compress`/`cora_retrieve`, and dashboard Context tab during migration.

### 3.5 Refactors and missing behavior

- Replace the boolean `optimize_context` branch with a plan produced after task/content/risk analysis.
- Retain `ContextOptimizer` as a compatibility facade, but move strategies behind protocols and a registry.
- Centralize model-aware token counting and source labels.
- Make output budget and reasoning effort part of an `ExecutionPlan`, not incidental provider payload fields.
- Make original evidence immutable for verification even when providers receive compressed content.
- Add explicit failure attribution and typed recovery actions.
- Add optimization, verification, retry, and escalation costs to expected-plan and realized-run accounting.
- Persist optimization/execution/recovery metadata without persisting raw content by default.
- Tenant-scope and authorize every restoration reference.
- Add required benchmark arms and negative cases.

### 3.6 Compatibility risks

| Risk | Breakage | Mitigation |
|---|---|---|
| Profiling after compression | Compression can change complexity/token inference and route unexpectedly. | Profile semantics/risk from originals; calculate fit/cost from each candidate representation. |
| Cache key drift | Optimized text can fragment exact/provider caches or collide across policy versions. | Key by original content hash + optimizer version + policy; preserve frozen message prefixes byte-for-byte. |
| Verification against compressed evidence | A plausible answer can pass against omitted evidence. | Always pass immutable original evidence or authorized reference reader to grounding/citation/numeric evaluators. |
| Retry explosion | Restore, budget increase, provider retry, and model escalation can multiply attempts. | One recovery state machine with global attempt, cost, and latency ledgers. |
| API schema expansion | Existing clients can reject renamed fields or changed defaults. | Add optional versioned fields; keep GET retrieve and current metrics through a deprecation window. |
| Mock credibility | More sophisticated simulated metrics can look measured. | Every metric carries `source`; UI labels mock run data as simulated demo data. |
| Durable raw context | Persistence can violate current metadata-only posture. | Store metadata/hash only by default; local original store is opt-in by retention policy and TTL. |
| Headroom dependency | Native wheels, optional ML downloads, dependency conflicts, beacon behavior, or fast release changes can destabilize CORA. | Isolated optional extra, adapter boundary, offline mode, pinned compatibility range, SBOM/license review, and fallback to built-ins. |

## 4. Headroom Reference Review

Review basis: public `headroomlabs-ai/headroom` repository, `main` branch as inspected on 2026-09-17. Repository claims are treated as claims unless backed by source or reproducible tests; CORA will benchmark independently.

### 4.1 Capability comparison

| Capability | Headroom reference | Current CORA | Planned CORA position |
|---|---|---|---|
| Content routing | `ContentRouter` selects JSON, code, search, log, text, or passthrough transforms | Single `_transform` heuristic | Provider-neutral optimizer registry plus task-aware eligibility. |
| JSON | SmartCrusher/lossless table and statistical sampling | Minify and reversible table encoding | Deterministic minify, table, dedup, and conservative sampling only when recoverable and verifiable. |
| Logs/tool output | Log/search compressors preserve important lines and boundaries | Consecutive exact duplicate folding | Add template dedup, severity/error preservation, tool-specific policies, and risk accounting. |
| Code | Optional tree-sitter AST-aware compressor over multiple languages | Python `ast.unparse`; AST-equivalence test | Conservative signature/import/diagnostic preservation; bypass edit/exact-quote tasks. |
| RAG/history | RAG/document and live-zone/history handling | Generic text/JSON processing | Chunk dedup, provenance/citation preservation, and frozen-prefix conversation handling. |
| Reversibility | CCR local store and retrieval tools | Process-local UUID-to-content map | Tenant-scoped stable references, retention TTL, retry with original; durable encrypted store later. |
| Cache handling | CacheAligner and frozen-prefix/live-zone behavior | Exact and semantic result caches | Preserve byte-identical cached prefix and report cache impact as a planning factor. |
| Output shaping | Verbosity steering and effort routing | Foundation already present | Jointly choose explicit output cap, verbosity, reasoning effort, and recovery action. |
| Metrics | Token/savings, proxy stats, Prometheus, test harness | Run/attempt/database/dashboard metrics | Unified metric provenance and cost decomposition through verified success. |
| Integration | Python/TypeScript library, proxy, wrappers, MCP | FastAPI, OpenAI endpoints, web UI, MCP | MVP in existing app/API; SDK/gateway/MCP expansion after hackathon. |
| Routing/verification | Primarily context/output optimization and proxy controls | Cost/quality tier routing and deterministic verification | CORA differentiator: jointly optimize context, model, provider, output, verification, and recovery. |

Relevant Headroom surfaces include `headroom/transforms/`, `headroom/cache/compression_store.py`, `headroom/ccr/mcp_server.py`, `headroom/proxy/`, `headroom/integrations/mcp/`, and `headroom/evals/`. Its current package uses a Rust extension built with Maturin and optional ML, code, proxy, memory, image, and framework extras. That maturity is useful as design evidence but excessive for CORA's hackathon dependency surface.

### 4.2 License and notice requirements

- Root license: Apache License 2.0, copyright 2025 Headroom Contributors.
- Apache-2.0 permits use, modification, and distribution, subject to providing the license, marking modified files, retaining applicable notices, and including applicable `NOTICE` attributions in distributed derivatives.
- The root `NOTICE` identifies Headroom and third-party attributions, including tiktoken, Pydantic, optional sentence-transformers, FastAPI, NumPy, and vendored dashboard assets.
- Apache-2.0 does not grant Headroom trademark rights beyond customary attribution.
- `headroom-ai` is currently version 0.37.0 in `pyproject.toml`, requires Python 3.10+, and ships a compiled Rust extension. Optional features add substantial platform and dependency obligations.
- The package's MCP extras currently require `mcp>=1.28.1,<2.0.0`, while CORA requires `mcp>=2.2,<3`; therefore CORA must not install Headroom's MCP/proxy extras in-process without resolving this conflict.
- Headroom documents an anonymous behavior beacon enabled by default and opt-out via `HEADROOM_BEACON=off`, `DO_NOT_TRACK=1`, or offline mode. Any CORA adapter must disable outbound telemetry by default and expose no silent egress.
- If CORA merely links to an installed unmodified package, preserve its packaged license/notice and list it in CORA's SBOM and third-party notices. If CORA copies or modifies source, legal review, prominent modification notices, retained attribution, and redistribution of license/NOTICE become mandatory. The plan prohibits copying.
- Model weights and optional dependencies require their own license and supply-chain review; Apache-2.0 on the repository does not automatically license every downloaded model or dataset.

This is an engineering license review, not legal advice. Microsoft/open-source counsel approval is required before distributing a bundled adapter or derivative.

### 4.3 Build-versus-integrate decision

**Decision:** support both behind CORA's interface, but build independently for MVP and leave Headroom disabled and uninstalled by default.

Reasons:

1. CORA needs task-aware safety, routing, verification against originals, and failure-attributed recovery that remain CORA-owned regardless of compressor.
2. Built-ins cover the deterministic, visually demonstrable workloads without native/ML startup or download risk.
3. A provider interface avoids lock-in and lets Headroom compete on measured value rather than architecture assumptions.
4. The current MCP major-version conflict and Headroom's broad dependency/native surface argue against in-process mandatory integration.
5. Apache-2.0 allows an adapter, but notices, SBOM, telemetry posture, and model licenses still require explicit work.

## 5. Proposed Architecture

```mermaid
flowchart LR
    A[FastAPI / OpenAI / MCP request] --> B[Governance and hard budgets]
    B --> C[Task and risk profiler]
    C --> D[Content inspector]
    D --> E[Compression eligibility]
    E --> F[Optimizer registry]
    F --> G[Candidate context representations]
    G --> H[Joint execution planner]
    H --> I[Provider and model attempt]
    I --> J[Task-specific verification]
    O[(Immutable original evidence)] --> J
    J -->|pass| K[Verified final response]
    J -->|fail| L[Failure attribution]
    L --> M{Recovery policy}
    M -->|restore| O
    M -->|raise output budget| I
    M -->|change model/provider| I
    M -->|review/fail| N[Controlled outcome]
    F --> O
    B --> P[(Run budget ledger)]
    H --> P
    I --> P
    J --> P
    L --> P
    P --> Q[(Telemetry and policy evidence)]
    K --> Q
    N --> Q
    Q --> R[Dashboard / benchmark / future learning]
```

### 5.1 Ownership boundaries

- `backend/app/main.py`, `backend/app/openai_compat.py`, and `backend/app/mcp_server.py` validate/translate only.
- `backend/app/engine.py` owns lifecycle transitions, ledgers, and policy application.
- `backend/app/execution_planning.py` is a pure candidate generator/scorer called by the engine.
- `backend/app/context_optimization.py` remains the compatibility facade and coordinates provider-neutral optimizers.
- `backend/app/optimizers/` owns content-specific deterministic transforms, never routing or retry policy.
- `backend/app/verification.py` owns evaluator execution against candidate plus original evidence.
- `backend/app/recovery.py` owns typed failure attribution and bounded next-action selection.
- `backend/app/database.py` persists metadata and approved retained originals; it does not decide policy.

### 5.2 Lifecycle and state additions

Add trace states without changing existing terminal states:

`RECEIVED -> PROFILED -> CONTENT_INSPECTED -> OPTIMIZATION_PLANNED -> CONTEXT_OPTIMIZED -> MODELS_FILTERED -> EXECUTION_PLANNED -> MODEL_SELECTED -> GENERATING -> VERIFYING -> PASSED | RECOVERING | ESCALATING -> COMPLETED | REVIEW_REQUIRED | FAILED`

Old clients continue receiving the existing states plus new optional events. Do not change meanings of `COMPLETED`, `FAILED`, or `REVIEW_REQUIRED`.

## 6. Context Optimization Design

### 6.1 Provider-neutral contracts

```python
class ContextOptimizer(Protocol):
    optimizer_id: str
    version: str

    async def analyze(
        self,
        content: ContentBundle,
        task_profile: TaskProfile,
    ) -> CompressionPlan: ...

    async def compress(
        self,
        content: ContentBundle,
        plan: CompressionPlan,
    ) -> CompressionResult: ...

    async def restore(
        self,
        request: RestoreRequest,
    ) -> RestoredContent: ...
```

The engine should initially call these through a synchronous facade because providers are currently synchronous. The protocol remains async-ready; converting the entire engine to async is not a Phase 1 requirement.

Core types:

- `ContentBundle`: ordered segments with role, media/content type, source/tool, original hash, tenant/project, sensitivity, required citations, and cache-frozen flag.
- `ContentInspection`: structure, redundancy, entropy/density proxy, exactness flags, volatility, token estimates by model family, and safety signals.
- `CompressionPlan`: provider, strategy, level, eligible segments, target budget, expected savings, risk estimate, reversibility, required invariants, and skip reason.
- `CompressionResult`: optimized bundle, per-segment transforms, stable references, token metrics, risk, duration, and provenance.
- `RestoreRequest`: tenant/project/principal, references, purpose, run/attempt, and requested segments.
- `RestoredContent`: authorized content plus hashes/provenance and retrieval audit metadata.

Every result records at least:

```json
{
  "strategy": "json_deduplication",
  "original_tokens": 12000,
  "optimized_tokens": 3200,
  "tokens_saved": 8800,
  "compression_ratio": 0.733,
  "estimated_information_risk": 0.12,
  "reversible": true,
  "references_preserved": true,
  "duration_ms": 4.6,
  "token_metric_source": "measured_local_tokenizer",
  "cost_metric_source": "estimated",
  "data_classification": "internal",
  "optimizer_id": "builtin-json",
  "optimizer_version": "1.0"
}
```

`compression_ratio` means fraction removed: $(original-optimized)/original$. Keep the existing `estimated_reduction_percent` compatibility field until clients migrate.

### 6.2 Built-in optimizer set

| Optimizer | MVP behavior | Required preservation |
|---|---|---|
| Plain text | Whitespace normalization and exact paragraph dedup; conservative sentence pruning only after MVP | Headings, explicit requirements, negation, numbers, quotes, citations, policy language. |
| JSON | Minify; repeated-schema table encoding; duplicate object factoring; deterministic no-benefit bypass | Key names, types, ordering where semantically relevant, all error/outlier/numeric records for exact tasks. |
| Logs | Exact and normalized-template run-length dedup; retain first/last and severity windows | ERROR/FATAL/WARN, timestamps around incidents, IDs used by query, stack traces, transitions. |
| Source code | MVP defaults to bypass or formatting-only; optional language-aware signature/import outline | Line/reference map, signatures, imports, types, diagnostics, edit targets, security-sensitive flows. |
| RAG chunks | Exact/near-exact chunk dedup by normalized hash; rank only when retrieval scores/provenance exist | Source IDs, citations, contradictory chunks, required evidence, document boundaries. |
| Conversation history | Preserve system/developer/current user and recent/frozen prefix; collapse duplicate tool/result turns | Role order, unresolved instructions, decisions, tool errors, references, cache-frozen bytes. |
| Tool outputs | Dispatch by tool/content type; compact wrappers and repeated metadata | Tool call ID, status/error, provenance, content needed for subsequent edit or verification. |

### 6.3 Eligibility and safety

Eligibility is a hard-gate decision before candidate scoring. Inputs include task type, risk, exactness, required evidence, redundancy, structure, model context fit, expected savings, information-loss risk, retention policy, and whether originals can be safely restored.

Hard default rules:

| Condition | Default level | Rationale |
|---|---|---|
| Legal/medical source, security review, exact quotation, record-complete calculation, or high-risk policy evidence | None or Conservative | Omission can materially change outcome. Only lossless transforms allowed unless an explicit policy opts in. |
| Input below configurable token threshold or expected net savings below optimization overhead | None | No-benefit bypass. |
| Already-dense prose, source code used for edits, cryptographic material, or unknown binary/encoding | None | High corruption or low savings risk. |
| Structured repetitive JSON/logs with reversible store allowed | Balanced | Deterministic transforms have high expected value. |
| RAG/history with citations, moderate redundancy, and original-evidence verifier | Conservative or Balanced | Preserve provenance and contradictions. |
| Low-risk summarization over highly redundant content with safe restoration and adequate verification | Aggressive candidate | Only when total expected verified-success cost improves. |

Compression levels:

- **None:** no transformation; still inspect and measure.
- **Conservative:** lossless/minification/exact dedup only; target information risk $\le 0.02$.
- **Balanced:** structural compaction and bounded dedup/sampling with references; target risk $\le 0.10$.
- **Aggressive:** relevance-based pruning/summarization with full reversibility and strong original-evidence verification; target risk $\le 0.20$ and disabled for high-risk/exact tasks.

Thresholds are configuration values, not universal scientific constants. The MVP estimates risk deterministically from rule violations and preservation checks; it labels the result estimated and logs the contributing reasons.

### 6.4 Reversible reduction

Hackathon implementation:

- Process-local `LocalReferenceStore` with stable content hash plus random opaque reference ID.
- Entries include tenant, project, run, content hash, content type, creation/expiry, retention mode, and encrypted-at-rest flag (false for hackathon local store, clearly reported).
- `metadata_only` stores no raw content and therefore cannot produce a restorable plan.
- `pii_redacted` stores only redacted content; `full` stores exact original only with policy permission.
- Authorization requires matching tenant and project from trusted request context; caller-supplied tenant IDs are never trusted.
- Default TTL remains one hour for demo; retrieval and purge are audited.
- Optimized content records what was removed and stable reference markers, but markers reveal no tenant/content data.
- Retry can restore the full original bundle or selected segments.

Startup replacement:

- Durable encrypted blob/object store, metadata in PostgreSQL, customer-managed keys where required, row-level tenant isolation, signed short-lived reference capability, lifecycle deletion, legal hold, regional residency, audit export, and multi-instance cache coherence.
- Sensitive originals remain opt-in; envelope encryption and key rotation are mandatory.

## 7. Joint Optimization Algorithm

### 7.1 Execution plan

```json
{
  "compression_provider": "builtin",
  "compression_strategy": "json_deduplication",
  "compression_level": "balanced",
  "model": "small-model",
  "provider": "mock",
  "max_output_tokens": 500,
  "reasoning_effort": "low",
  "verification_strategy": ["json_schema", "required_fields", "grounding_original"],
  "fallback_sequence": [
    "restore_original_context",
    "increase_output_budget",
    "medium-model",
    "large-model"
  ]
}
```

### 7.2 MVP rule-based planner

1. Apply governance and hard limits first.
2. Profile task/risk from original prompt and context.
3. Generate context candidates: original plus eligible optimizer plans/levels.
4. Generate model/provider candidates that fit each representation.
5. Generate output budgets from task defaults, caller cap, structured minimum, model maximum, and verbosity; choose reasoning effort only when supported.
6. Attach mandatory verifier chains based on task, content transform, risk, and output contract.
7. Construct bounded fallback sequences from typed actions.
8. Reject any plan that cannot satisfy worst-case total cost, latency, attempts, retention, context window, or required verifier availability.
9. Score remaining plans by expected lifecycle cost and expected verified success; use deterministic tie-breakers: lower information risk, fewer transformations, lower latency, then stable model ID.
10. Execute the top plan and let the recovery policy select only from its approved fallback graph.

Expected plan cost includes local CPU/time as configured dollar equivalent (zero-dollar but nonzero latency for built-ins in MVP), routing overhead, provider input/output, deterministic or model verifier cost, expected restoration/retry, and escalation. All realized costs and latencies are ledger entries even if an attempt fails.

For candidate plan $p$ with attempts $a_i$:

$$
E[C_p] = C_{opt} + C_{route} + C_{verify,0} +
\sum_i P(\text{reach }a_i)\left(C_{in,i}+C_{out,i}+C_{verify,i}+C_{recovery,i}\right)
$$

The planner must never use “maximum compression” or “smallest model” as an objective. A medium model with original context can win when compression risk or small-model failure probability makes retries expensive.

### 7.3 Output budget policy

- Add explicit `max_output_tokens` to request constraints; preserve current defaults when omitted.
- Infer minimum viable budgets by task/output schema and cap by caller, model, and remaining total budget.
- Use terse/balanced/detailed as instruction policy, not as proof of token savings.
- Propagate provider-specific reasoning controls only when registry metadata says supported.
- Attribute likely truncation from provider finish reason, unclosed JSON/structure, missing required terminal fields, and output token count reaching the cap.
- Increase output budget only once per representation/model unless the recovery graph explicitly allows more.
- Report output savings as measured only from provider usage or controlled benchmark pairs; otherwise estimated.

## 8. Verification, Attribution, and Recovery

### 8.1 Verification design

| Evaluator | Deterministic first choice | Original-evidence requirement |
|---|---|---|
| JSON schema | Standards-compliant schema validation | No, unless fields encode evidence. |
| Required fields | Presence, non-null, type, allowed values | Compare extracted values with original where possible. |
| Classification | Label set, expected label in benchmarks | Original evidence for grounded policy classifications. |
| Exact match | Normalized scalar/string comparison | Yes when source-derived. |
| Numerical consistency | Decimal-safe recomputation, counts/totals/invariants | Always use complete original records. |
| Grounding | Claim/evidence overlap plus source mapping; stronger evaluator later | Always use original content, never only compressed content. |
| Citation support | Citation exists, resolves, and supports associated claim | Always use original chunk and source metadata. |
| Business rules | Configured deterministic predicates | Use original facts required by predicate. |
| Length/format | Token/character/shape/finish checks | No. |
| Rubric | Independent configured evaluator or benchmark ground truth | Original prompt/evidence; mock tier constants remain labeled simulated. |

Do not rely exclusively on model confidence or an LLM judge. LLM judges may be optional secondary signals, must be independently routed where feasible, and their cost/latency/uncertainty must be recorded.

### 8.2 Failure attribution

Attribution is evidence-based and can remain `unknown`. It must not claim causality from one failed attempt.

| Evidence | Likely category | Confidence | Preferred next action |
|---|---|---|---|
| Compressed attempt fails grounding; same model/output budget passes with original | `compression_loss` | High | Mark strategy unsafe for profile; keep restored result. |
| Missing required source span and reference is unavailable | `missing_context` | Medium/high | Restore authorized source or controlled failure. |
| Output reaches cap, finish reason is length, JSON/trailing section incomplete | `output_budget` | High | Increase output cap if budget permits. |
| Schema/format fails but semantic fields appear present | `format` | Medium | Same model with stricter structured output, once. |
| Original context and adequate output budget fail semantic/exact evaluator | `model_capability` | Medium | Escalate model/provider. |
| Timeout, 429, 5xx, malformed provider envelope | `provider` | High | Existing bounded retry/circuit policy, then alternate provider/model. |
| Evaluators disagree or evidence cannot establish pass/fail | `verification_uncertainty` | Medium | Stronger verifier or human review. |
| Multiple interpretations or required inputs absent in original | `ambiguous_request` | Medium | Controlled clarification/review; do not spend through all tiers. |

### 8.3 Recovery state machine

Default bounded sequence:

1. Compressed context + small model fails a grounding/completeness check: retry the same model once with original context.
2. Original context + small model fails semantic/exact checks: escalate to medium.
3. A model fails format only: retry once with stricter structured-output instructions if cheaper than escalation.
4. A model is truncated: increase output budget once if total budget allows.
5. Medium fails semantic verification with complete context: escalate to large.
6. Provider transient failure: use existing provider retry/circuit-breaker rules, counted against the same global ledger.
7. High-risk or uncertain result: `REVIEW_REQUIRED`; other exhausted plans: controlled `FAILED` with no unverified answer.

Global enforcement:

- One `BudgetLedger` reserves and commits optimization, provider, verification, and recovery cost/latency.
- `max_attempts` counts provider calls, including same-model retries; default remains three for compatibility.
- Each action has an idempotency key and parent attempt.
- Recovery cannot repeat the same `(context hash, model, provider, output budget, instruction version)` tuple.
- No fallback may weaken governance, privacy, minimum quality, or required verification.

## 9. Telemetry and Data Model

### 9.1 Metric provenance

Every token, cost, latency, and quality metric includes one source:

- `measured_local`: wall clock, byte count, or approved tokenizer executed locally.
- `provider_reported`: provider usage/finish metadata.
- `estimated`: price/token/model estimate or counterfactual.
- `simulated_demo`: deterministic mock-mode value.
- `live_provider`: derived from a real provider call; token subfields still say provider-reported or estimated.

UI wording must not collapse these categories. VS Code Copilot host-model usage is outside CORA provider totals and savings claims.

### 9.2 Planned entities

| Entity | Key fields | Raw-content policy |
|---|---|---|
| Run | profile, constraints, outcome, totals, source labels, selected plan | Existing retention rules. |
| Original content metadata | segment hash, type, bytes/tokens, sensitivity, tenant/project | Metadata only by default. |
| Optimization plan | optimizer/version, strategy/level, eligible segments, predicted savings/risk, skip reason | No raw content. |
| Compression result | before/after tokens, references, invariants, duration, measured/estimated labels | Optimized preview only when policy allows. |
| Content reference | opaque ID, tenant/project, hash, retention, expiry, storage/encryption status | Raw content only for approved `pii_redacted`/`full`. |
| Execution plan | model/provider, output/reasoning budget, verifiers, fallback graph, expected cost | No raw content. |
| Model attempt | parent/recovery IDs, context representation, finish reason, tokens/cost/latency | Existing answer retention policy. |
| Verification result | evaluator/version, original evidence references, score/pass/uncertainty | Evidence excerpts only when policy allows. |
| Recovery action | attribution/category/confidence, action, before/after plan, reason | No raw content. |
| Token/cost/latency usage | component, amount, source, attempt/plan association | No raw content. |
| Final outcome | verified/review/failed, successful-attempt ID, baseline and net savings | No additional raw content. |

Add normalized tables `optimization_plans`, `compression_results`, `content_references`, `execution_plans`, and `recovery_actions`; add compatible columns to attempts/runs through `0003_context_optimization_control_loop.py`. Avoid JSON-only persistence for fields needed in benchmark/dashboard queries.

## 10. API and Integration Plan

### 10.1 MVP API contracts

| Endpoint | Plan |
|---|---|
| `POST /api/v1/optimize` | Add canonical task-aware analyze/compress endpoint returning plan, result, and metric provenance. |
| `POST /api/v1/context/optimize` | Preserve as compatibility wrapper around canonical optimize. |
| `POST /api/v1/context/restore` | Add authorized body-based restoration for one or more reference IDs. |
| `GET /api/v1/context/retrieve/{id}` | Preserve during deprecation; enforce tenant/project authorization. |
| `POST /api/v1/agent/run` | Extend optional request/response fields with optimization policy, execution plan, recovery trace, and cost decomposition. |
| `POST /api/v1/evaluate` | Extend to accept original evidence/reference IDs and evaluator selection; keep current basic form. |
| `POST /api/v1/benchmark/run` | Add the four required context/routing arms and dataset version. |
| `GET /api/v1/runs/{run_id}` | Return plan/attempt/verification/recovery graph, scoped to project. |
| `GET /api/v1/dashboard/summary` | Add optimization totals, retries, escalation costs, and metric-source counts. |
| `GET /api/v1/health` | Add optimizer/provider readiness, reference-store mode, and feature flags without secrets. |

Request additions are optional: `optimization_mode=auto|off|conservative|balanced|aggressive`, `max_output_tokens`, `allow_reversible_storage`, `required_evidence`, and `exactness`. Existing `optimize_context` maps to `balanced` during compatibility migration.

### 10.2 Progressive integration modes

- **Hackathon:** existing web app, FastAPI, deterministic mock provider, optional configured live provider, built-in optimizers, visual trace, benchmark dashboard.
- **Post-hackathon SDK:** `from cora import CoraClient`; thin client calls service contracts and does not duplicate policy.
- **Startup gateway:** harden existing `POST /v1/chat/completions` and `POST /v1/responses` for auth, streaming usage, provider finish reasons, and multi-tenancy.
- **Future MCP:** preserve `cora_run`, `cora_compress`, `cora_retrieve`; later add `cora_optimize`, `cora_route`, `cora_verify`, `cora_stats`. Do not expose route/verify as MVP tools unless a real host workflow needs them.

## 11. UI Plan

Extend the existing dashboard with an operational trace, not a new landing page.

The run detail should render a stable vertical sequence:

`Original 12,000 tokens -> JSON balanced 3,200 -> small selected / 500 output -> verification failed: missing evidence -> original restored -> medium selected -> verification passed`.

Display:

- Original/optimized input tokens, tokens saved, compression ratio, latency, information-risk estimate, strategy/level/provider, and reversibility.
- Selected model/provider, output cap, reasoning effort, expected plan cost, and exclusion reasons.
- Per-attempt verifiers, failure attribution/confidence, restore/retry/escalation actions, and parent-child links.
- Optimization, model input, model output, verification, failed-attempt, restore, retry, and escalation cost decomposition.
- Total cost per verified successful task, large-original baseline, net savings, first-attempt success, retry and escalation rates.
- Explicit badges: `Simulated demo data`, `Estimated`, `Measured locally`, `Provider reported`, and `Live provider`.
- Empty/error/loading states and compact mobile layout; no nested cards or overlapping labels.

The Context tab becomes a strategy inspector with task/risk controls and a no-compression comparison. The Benchmark tab uses grouped rows for the four required arms and exposes negative/loss cases by default.

## 12. Benchmark Methodology

### 12.1 Required arms

1. `large_original`: large model, original context, task verifiers.
2. `large_compressed`: same large model/output policy, eligible fixed compression plan.
3. `cora_original`: adaptive model/output/verification/recovery, compression disabled.
4. `full_cora`: adaptive context, model/provider, output, verification, and recovery.

Use identical frozen fixtures and verifier contracts across arms. Do not use final full-CORA outcomes to tune the locked evaluation set.

### 12.2 Workloads

- Repetitive JSON, application logs, code-search output, RAG documents, conversation history.
- Short dense prose and already-minified/low-redundancy data as no-benefit cases.
- Numerical records requiring complete accounting.
- Ad-quality classification and policy-sensitive review.
- Adversarial cases: duplicate-looking but materially different records, contradictions, negation, rare error line, citation-dependent answer, output truncation, and unavailable restoration.

### 12.3 Metrics

- Input/output/total tokens and source.
- Optimization, provider, verification, retry, escalation, and total cost.
- End-to-end and component latency.
- Task quality and mandatory-verifier pass.
- Information-loss failures, first-attempt success, retry rate, restoration rate, escalation rate.
- Cost per verified successful task: total arm cost divided by verified successes, with failures included in numerator.
- Baseline/net savings, confidence intervals, fixture-level paired deltas, and disclosed loss cases.

Mock benchmark output is always `simulated_demo`. A live benchmark reports provider-reported usage where available and estimated cost separately. No Headroom or CORA percentage is reused as evidence without reproducing it on CORA's frozen corpus.

## 13. Security and Supply Chain

| Threat | MVP control | Startup control |
|---|---|---|
| Sensitive retention | Default metadata-only; redacted/full opt-in; one-hour TTL | Encrypted durable storage, lifecycle, legal hold, residency, customer keys. |
| Cross-tenant references | Trusted context bound to opaque ID; tenant/project equality; audit | Row-level security, signed capability, defense-in-depth authorization tests. |
| Prompt injection | Treat context/tool data as untrusted; preserve role boundaries; verifier instructions separate | Content provenance, policy engine, tool sandbox and allowlists. |
| Malicious compression markers | Reserved marker grammar, escaping, integrity hash, size/depth limits | Signed markers and schema/version negotiation. |
| Retrieval abuse | Per-request reference count/bytes, expiry, purpose/run binding | Rate limits, anomaly detection, revocation, egress controls. |
| Compression bombs | Payload, nesting, row, decompression, image pixel, CPU, and wall-time limits | Sandboxed workers, resource quotas, queue isolation. |
| Log leakage | No raw context/answer in normal logs; redact IDs and secrets | Central structured logging with DLP and tenant-scoped access. |
| Cost exhaustion | Reserve worst-case plan budget and enforce one global ledger | Atomic distributed quotas and billing reconciliation. |
| Dependency compromise | Minimal built-ins, hashes/constraints, audit and SBOM | Signed artifacts, provenance/SLSA, dependency scanning and allowlist. |
| Headroom/plugin egress | Not installed by default; beacon disabled; offline test | Network policy, plugin sandbox, reviewed versions, telemetry contract. |

Required limits include request bytes, JSON depth/elements, log lines, RAG chunks, conversation turns, references per restore, restored bytes, optimizer milliseconds, provider timeout, total attempts, and total cost.

Third-party inventory must distinguish direct dependencies, transitive packages, native binaries, model weights, and datasets. Add `THIRD_PARTY_NOTICES.md` only when a distributable dependency is accepted; do not preemptively imply Headroom is shipped.

## 14. File-by-File Implementation Plan

Complexity: S (up to one focused day), M (one to three days), L (three or more days or cross-cutting). Dependencies refer to task IDs.

### Phase 0: Repository assessment

#### P0-01 Preserve behavioral contracts
- **Objective:** Capture current API, routing, verification, optimization, MCP, and metric-label behavior before refactoring.
- **Exact files affected:** `backend/tests/test_agent_run.py`, `backend/tests/test_api_contracts.py`, `backend/tests/test_context_optimization.py`, `backend/tests/test_openai_compat.py`, `backend/tests/test_mcp_server.py`.
- **Dependencies:** None.
- **Implementation approach:** Add characterization assertions only; use isolated databases and deterministic fixtures.
- **Acceptance criteria:** Existing defaults/shapes, mock labels, all-attempt totals, terminal states, context endpoint, and MCP aliases are locked.
- **Tests required:** The five focused Pytest files; full Pytest regression.
- **Complexity:** S
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P0-02 Record benchmark baseline
- **Objective:** Freeze pre-change outputs for the existing evaluation split without claiming they are live measurements.
- **Exact files affected:** `backend/data/evidence/cora-context-baseline-v1.json`, `docs/CALIBRATION_PREREGISTRATION_V2.md`, `backend/tests/test_benchmark_credibility.py`.
- **Dependencies:** P0-01.
- **Implementation approach:** Run isolated mock benchmark, store fixture-level provenance and configuration hash, preregister new arms before tuning.
- **Acceptance criteria:** Artifact is reproducible and labeled simulated demo data; no development fixture appears in evaluation results.
- **Tests required:** Reproduction/hash/schema assertion in `test_benchmark_credibility.py`.
- **Complexity:** S
- **Hackathon requirement:** Yes
- **Startup-only:** No

### Phase 1: Optimizer interfaces and telemetry

#### P1-01 Add optimizer contracts and no-op adapter
- **Objective:** Establish provider-neutral domain models and a no-op implementation while preserving current behavior.
- **Exact files affected:** `backend/app/optimization_models.py` (new), `backend/app/optimizers/__init__.py` (new), `backend/app/optimizers/base.py` (new), `backend/app/optimizers/noop.py` (new), `backend/app/context_optimization.py`, `backend/tests/test_optimizer_contracts.py` (new).
- **Dependencies:** P0-01.
- **Implementation approach:** Add `ContentBundle`, inspection/plan/result/restore models and protocol; adapt current facade without changing default transforms.
- **Acceptance criteria:** No-op round-trips byte-for-byte, reports zero savings/risk, and satisfies the same contract as future providers; old `ContextOptimizer.optimize()` callers still pass.
- **Tests required:** Protocol contract, serialization, stable segment hashes, compatibility facade tests.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P1-02 Centralize token measurement
- **Objective:** Replace duplicate character estimators with model-aware token measurement plus an explicit fallback.
- **Exact files affected:** `backend/app/tokenization.py` (new), `backend/app/engine.py`, `backend/app/context_optimization.py`, `backend/app/schemas.py`, `backend/pyproject.toml`, `backend/constraints.txt`, `backend/tests/test_tokenization.py` (new), `backend/tests/test_context_optimization.py`.
- **Dependencies:** P1-01.
- **Implementation approach:** Define tokenizer protocol, tiktoken-backed OpenAI counter, character fallback, cache, and metric source; keep mock behavior deterministic.
- **Acceptance criteria:** One counter serves profiling/optimization; provider usage overrides estimates; empty and Unicode inputs are deterministic; unsupported models fall back visibly.
- **Tests required:** Known token fixtures, fallback, source labels, before/after savings, provider-reported precedence.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P1-03 Add optimization telemetry schema
- **Objective:** Persist plan/result/execution/recovery metadata without raw sensitive content by default.
- **Exact files affected:** `backend/app/database.py`, `backend/app/schemas.py`, `backend/migrations/versions/0003_context_optimization_control_loop.py` (new), `backend/tests/test_persistence.py`, `backend/tests/test_governance.py`.
- **Dependencies:** P1-01.
- **Implementation approach:** Add normalized records and source/component fields; migrate additively; keep old response JSON readable.
- **Acceptance criteria:** Metadata-only runs store no prompt/context/answer originals; every plan/result/action is queryable by run; migration upgrades a v2 database.
- **Tests required:** Migration, round-trip, metadata-only leakage scan, tenant/project query scoping.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

### Phase 2: Safe deterministic optimization

#### P2-01 Extract JSON and log optimizers
- **Objective:** Move current deterministic logic behind independent strategies and add no-benefit checks.
- **Exact files affected:** `backend/app/optimizers/json_optimizer.py` (new), `backend/app/optimizers/log_optimizer.py` (new), `backend/app/optimizers/registry.py` (new), `backend/app/context_optimization.py`, `backend/tests/test_json_optimizer.py` (new), `backend/tests/test_log_optimizer.py` (new), `backend/tests/test_context_optimization.py`.
- **Dependencies:** P1-01, P1-02.
- **Implementation approach:** Preserve current minify/table/run-length behavior; add invariant checks, error/outlier retention, deterministic strategy IDs, and bypass when net tokens do not decrease.
- **Acceptance criteria:** JSON round-trips where marked lossless; logs retain distinct/error/stack lines; output never exceeds input unless explicitly bypassed.
- **Tests required:** JSON dedup/table/types/order, log templates/severity/rare lines, malformed input, no-benefit bypass, determinism.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P2-02 Add RAG, conversation, and tool-output optimizers
- **Objective:** Deterministically reduce duplicate chunks/history/tool wrappers while preserving provenance and provider cache prefixes.
- **Exact files affected:** `backend/app/optimizers/rag_optimizer.py` (new), `backend/app/optimizers/conversation_optimizer.py` (new), `backend/app/optimizers/tool_output_optimizer.py` (new), `backend/app/optimizers/registry.py`, `backend/app/openai_compat.py`, `backend/tests/test_rag_optimizer.py` (new), `backend/tests/test_conversation_optimizer.py` (new), `backend/tests/test_tool_output_optimizer.py` (new).
- **Dependencies:** P2-01.
- **Implementation approach:** Exact normalized hashes first; preserve source IDs, role order, recent turns, tool IDs/errors, and frozen prefix bytes.
- **Acceptance criteria:** Duplicate RAG chunks collapse without citation loss; conversation instructions remain ordered; cached prefix is byte-identical; edit/read tools can be configured to bypass.
- **Tests required:** RAG dedup/contradictions, history summarization guard, tool compaction, prompt-cache preservation.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P2-03 Add safety inspector and compression levels
- **Objective:** Select None/Conservative/Balanced/Aggressive from task/content risk instead of a request boolean.
- **Exact files affected:** `backend/app/content_inspection.py` (new), `backend/app/context_optimization.py`, `backend/app/optimization_models.py`, `backend/app/optimizers/plain_text_optimizer.py` (new), `backend/app/optimizers/code_optimizer.py` (new), `backend/config/routing.json`, `backend/tests/test_compression_eligibility.py` (new), `backend/tests/test_code_optimizer.py` (new).
- **Dependencies:** P2-01, P2-02.
- **Implementation approach:** Deterministic feature/rule scoring with reason codes; code and dense/exact/high-risk inputs default to bypass/conservative.
- **Acceptance criteria:** Listed high-risk/exact/small/dense cases do not receive lossy plans; every choice exposes reasons and estimated risk; caller cannot force policy-forbidden aggression.
- **Tests required:** Eligibility matrix, conservative mode, no-benefit bypass, information-risk detection, code preservation, policy override.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P2-04 Tenant-scope reversible references
- **Objective:** Make restoration safe enough for local demo and retry with originals.
- **Exact files affected:** `backend/app/reference_store.py` (new), `backend/app/context_optimization.py`, `backend/app/main.py`, `backend/app/privacy.py`, `backend/app/settings.py`, `backend/tests/test_context_restoration.py` (new), `backend/tests/test_governance.py`.
- **Dependencies:** P1-03, P2-03.
- **Implementation approach:** Local TTL store bound to trusted tenant/project/run, opaque IDs, content hashes, byte/reference limits, audit hooks, no storage for metadata-only.
- **Acceptance criteria:** Same-tenant restore succeeds; cross-tenant/project access is denied without revealing existence; expiry/purge works; redacted mode never restores raw PII.
- **Tests required:** Restoration, expiry, selective references, cross-tenant denial, metadata-only, PII mode, retrieval abuse limits.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

### Phase 3: Joint execution planning

#### P3-01 Make output budget/provider capabilities explicit
- **Objective:** Model output caps, verbosity, reasoning effort, structured output, and finish reasons consistently.
- **Exact files affected:** `backend/app/schemas.py`, `backend/config/models.json`, `backend/app/configuration.py`, `backend/app/engine.py`, `backend/app/openai_compat.py`, `backend/tests/test_configuration.py`, `backend/tests/test_openai_compat.py`, `backend/tests/test_providers.py`.
- **Dependencies:** P1-02.
- **Implementation approach:** Add optional caller cap and registry capabilities; map to Azure/OpenAI payloads only when supported; capture finish reason.
- **Acceptance criteria:** Omitted fields preserve current behavior; explicit caps are enforced; unsupported reasoning controls are omitted and reported; truncation is observable.
- **Tests required:** Min/max caps, structured minimum, provider payloads, unsupported capability, finish reason, compatibility defaults.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P3-02 Implement explainable execution planner
- **Objective:** Generate, hard-filter, cost, and rank complete execution plans.
- **Exact files affected:** `backend/app/execution_planning.py` (new), `backend/app/optimization_models.py`, `backend/app/intelligence.py`, `backend/config/routing.json`, `backend/tests/test_execution_planning.py` (new).
- **Dependencies:** P2-03, P3-01.
- **Implementation approach:** Pure deterministic candidate enumeration, expected lifecycle cost, expected verified success, hard-budget reserve, stable tie-breakers, and reason trace.
- **Acceptance criteria:** Planner can prefer original/medium over compressed/small; includes optimization/verification/retry/escalation; rejects unsafe or worst-case-over-budget plans.
- **Tests required:** Cost formula, quality/risk/latency/privacy constraints, tie-breakers, fallback sequence, budget reserve, counterexamples to smallest-model/max-compression choices.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P3-03 Integrate plans into the engine
- **Objective:** Replace boolean pre-routing optimization with the planned lifecycle while preserving strategy overrides.
- **Exact files affected:** `backend/app/engine.py`, `backend/app/schemas.py`, `backend/app/context_optimization.py`, `backend/tests/test_agent_run.py`, `backend/tests/test_api_contracts.py`, `backend/tests/test_cache.py`.
- **Dependencies:** P2-04, P3-02.
- **Implementation approach:** Profile originals, inspect/plan, execute chosen representation, maintain immutable originals, emit new trace states, and use one budget ledger.
- **Acceptance criteria:** Existing requests behave compatibly; `auto` can bypass/compress; exact-cache and prompt-cache invariants hold; totals include every component and attempt.
- **Tests required:** End-to-end plan traces, old request compatibility, no eligible plan, cache behavior, component totals, max attempts/cost/latency.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

### Phase 4: Verification and recovery

#### P4-01 Verify against original evidence
- **Objective:** Prevent compressed-context self-consistency from being mistaken for correctness.
- **Exact files affected:** `backend/app/verification.py`, `backend/app/schemas.py`, `backend/config/evaluators.json`, `backend/tests/test_verification.py`, `backend/tests/test_original_evidence_verification.py` (new).
- **Dependencies:** P3-03.
- **Implementation approach:** Add evaluation context with original bundle/reference reader; implement real JSON Schema, Decimal numeric consistency, grounding-original, and citation support.
- **Acceptance criteria:** Omitted/altered compressed evidence fails mandatory checks; schema/types and numerical totals are deterministic; metadata-only inability yields uncertainty/failure, not pass.
- **Tests required:** Schema, required fields, exact/numeric, citations, original grounding, unavailable evidence, adversarial contradictions.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P4-02 Add failure attribution
- **Objective:** Classify failure evidence as compression, missing context, capability, output, format, provider, verifier uncertainty, ambiguity, or unknown.
- **Exact files affected:** `backend/app/recovery.py` (new), `backend/app/optimization_models.py`, `backend/app/verification.py`, `backend/tests/test_failure_attribution.py` (new).
- **Dependencies:** P4-01, P3-01.
- **Implementation approach:** Deterministic rules over transform, verifier, provider, finish, and paired-attempt evidence; emit confidence/reasons and allow unknown.
- **Acceptance criteria:** Attribution never invents unsupported causality; paired original pass raises compression confidence; truncation/provider/format paths are distinct.
- **Tests required:** One positive and ambiguous/negative case per category, deterministic output.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P4-03 Implement bounded recovery policy
- **Objective:** Choose restore, output increase, format retry, model/provider escalation, review, or failure within one ledger.
- **Exact files affected:** `backend/app/recovery.py`, `backend/app/engine.py`, `backend/app/reliability.py`, `backend/app/database.py`, `backend/tests/test_recovery.py` (new), `backend/tests/test_agent_run.py`, `backend/tests/test_policy_reliability.py`.
- **Dependencies:** P4-02, P2-04, P1-03.
- **Implementation approach:** Typed action graph, tuple dedup, global reservations, parent attempt IDs, and terminal-state policy.
- **Acceptance criteria:** Compression-caused failure retries original first; original failure escalates; truncation raises budget once; no unlimited/repeated attempts; all failed/escalated costs count.
- **Tests required:** Required recovery sequences, max attempts, total budgets, circuit/provider interaction, high-risk review, controlled failure.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

### Phase 5: API and dashboard

#### P5-01 Evolve APIs additively
- **Objective:** Expose canonical optimize/restore and richer run/evaluate/read models without breaking existing clients.
- **Exact files affected:** `backend/app/main.py`, `backend/app/schemas.py`, `backend/app/openai_compat.py`, `backend/app/mcp_server.py`, `backend/tests/test_api_contracts.py`, `backend/tests/test_openai_compat.py`, `backend/tests/test_mcp_server.py`.
- **Dependencies:** P4-03.
- **Implementation approach:** Add endpoints/optional fields; keep compatibility wrappers; translate trusted tenant context; version MCP payloads.
- **Acceptance criteria:** Required endpoints return scoped plan/result/action data; old optimize/retrieve and MCP tools still work; OpenAI extensions expose provenance without changing standard fields.
- **Tests required:** Contract snapshots, auth/scoping, restore body, old aliases, OpenAI streaming/non-streaming, MCP bridge failures.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P5-02 Build optimization trace UI
- **Objective:** Make joint decision and recovery understandable in the existing dashboard.
- **Exact files affected:** `frontend/src/App.tsx`, `frontend/src/App.css`, `frontend/src/JudgeDemo.tsx`, `frontend/src/JudgeDemo.css`, `frontend/src/JudgeDemo.polish.css`.
- **Dependencies:** P5-01.
- **Implementation approach:** Add typed execution/recovery data, stable timeline rows, cost decomposition, strategy inspector, and compact benchmark arm table using existing visual language/icons.
- **Acceptance criteria:** Required example trace and metrics are visible; long labels wrap; mobile/desktop have no overlap or horizontal overflow; no nested cards.
- **Tests required:** TypeScript build, Oxlint, Playwright trace/metric assertions, screenshots at desktop/mobile.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P5-03 Enforce metric labels in UI
- **Objective:** Make mock, estimate, measurement, and live-provider provenance impossible to confuse.
- **Exact files affected:** `frontend/src/App.tsx`, `frontend/src/JudgeDemo.tsx`, `frontend/e2e/cora.spec.ts`, `backend/tests/test_api_contracts.py`.
- **Dependencies:** P5-02.
- **Implementation approach:** Central source-to-label mapping and E2E assertions on every cost/quality/token/latency panel.
- **Acceptance criteria:** Mock values always display `Simulated demo data`; estimated/measured/provider-reported values are distinct; host-model usage exclusion remains visible where relevant.
- **Tests required:** Build, Oxlint, source matrix unit/API checks, Playwright labels.
- **Complexity:** S
- **Hackathon requirement:** Yes
- **Startup-only:** No

### Phase 6: Benchmark

#### P6-01 Add balanced optimization dataset
- **Objective:** Cover beneficial, neutral, harmful, and policy-sensitive compression cases.
- **Exact files affected:** `backend/data/benchmarks/cora-context-v1.json` (new), `backend/app/configuration.py`, `backend/app/schemas.py`, `docs/CALIBRATION_PREREGISTRATION_V2.md`, `backend/tests/test_benchmark_credibility.py`.
- **Dependencies:** P4-03.
- **Implementation approach:** Separate development/evaluation splits; include all listed workloads and negative/adversarial fixtures; hash/freeze evaluation before tuning.
- **Acceptance criteria:** Every workload and negative category is represented; originals/expected answers/citations are sufficient for deterministic verification; split integrity is machine-checked.
- **Tests required:** Schema, uniqueness, coverage matrix, frozen hash, no dev/eval leakage.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P6-02 Implement four-arm benchmark runner
- **Objective:** Compare large-original, large-compressed, CORA-original, and full CORA fairly.
- **Exact files affected:** `backend/app/optimization_benchmark.py` (new), `backend/app/benchmark_metrics.py`, `backend/app/engine.py`, `backend/app/main.py`, `backend/tests/test_optimization_benchmark.py` (new), `backend/tests/test_benchmark_credibility.py`.
- **Dependencies:** P6-01, P3-03, P4-03.
- **Implementation approach:** Run paired fixtures with isolated policy/history/cache, count all attempts, and aggregate verified-success economics and paired quality deltas.
- **Acceptance criteria:** Four arms share fixtures/verifiers; failures remain in cost numerator; information-loss/restoration/retry/escalation rates are reported; loss cases are listed.
- **Tests required:** Arm isolation, formulas, all-attempt totals, reproducibility, negative cases, zero-success handling.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P6-03 Publish reproducible benchmark evidence
- **Objective:** Produce honest demo artifacts and dashboard comparisons.
- **Exact files affected:** `backend/data/evidence/cora-context-evaluation-v1.json` (new), `docs/HACKATHON_REVIEW.md`, `README.md`, `frontend/src/App.tsx`, `frontend/e2e/cora.spec.ts`.
- **Dependencies:** P6-02, P5-03.
- **Implementation approach:** Generate from locked evaluation config; include environment/config hashes, source labels, confidence intervals, loss analysis, and exact reproduction command.
- **Acceptance criteria:** No universal savings claim; mock/live clearly separated; artifact regenerates byte-stably except declared timestamps; UI matches artifact.
- **Tests required:** Artifact schema/hash, frontend build/lint/E2E, reproduction smoke test.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

### Phase 7: Optional Headroom adapter

#### P7-01 Run isolated Headroom compatibility/value spike
- **Objective:** Decide whether Headroom adds measurable value over built-ins without contaminating CORA runtime.
- **Exact files affected:** `experiments/headroom/README.md` (new), `experiments/headroom/constraints.txt` (new), `experiments/headroom/benchmark_adapter.py` (new), `docs/HEADROOM_ADAPTER_DECISION.md` (new), `THIRD_PARTY_NOTICES.md` (new only if distribution is approved).
- **Dependencies:** P6-02.
- **Implementation approach:** Separate environment/process; pin reviewed release; disable beacon/offline; benchmark identical fixtures; inspect wheel/SBOM/licenses, startup, memory, native platform, and MCP dependency conflicts.
- **Acceptance criteria:** Written go/no-go with quality-adjusted savings, latency/memory, platform matrix, egress evidence, license/SBOM, and rollback; no Headroom code copied.
- **Tests required:** Offline/network-denial test, deterministic adapter contract, benchmark parity, Windows/Python 3.11 install smoke test.
- **Complexity:** M
- **Hackathon requirement:** No
- **Startup-only:** No

#### P7-02 Add optional adapter only on go decision
- **Objective:** Integrate Headroom as a disabled compression provider with built-in fallback.
- **Exact files affected:** `backend/app/optimizers/headroom_adapter.py` (new), `backend/app/optimizers/registry.py`, `backend/app/settings.py`, `backend/pyproject.toml`, `backend/constraints.txt`, `backend/tests/test_headroom_adapter.py` (new), `compose.yaml`, `THIRD_PARTY_NOTICES.md`.
- **Dependencies:** P7-01 go decision.
- **Implementation approach:** Prefer out-of-process compression-only API because of MCP dependency conflict; map only CORA contracts; set offline/beacon-off; fail open to no-op/built-ins; feature flag default off.
- **Acceptance criteria:** CORA runs with Headroom absent; adapter has no silent egress; errors never bypass safety/verification; version/license visible in health/SBOM; built-in fallback passes.
- **Tests required:** Missing dependency, timeout/malformed result, metric mapping, restore/reference behavior, egress denial, fallback, license artifact.
- **Complexity:** L
- **Hackathon requirement:** No
- **Startup-only:** No

### Phase 8: Hackathon hardening

#### P8-01 Harden limits, privacy, and deterministic operation
- **Objective:** Protect demo and optional live paths from unsafe payloads, leaks, bombs, and budget overruns.
- **Exact files affected:** `backend/app/settings.py`, `backend/app/main.py`, `backend/app/privacy.py`, `backend/app/reference_store.py`, `backend/app/context_optimization.py`, `backend/app/engine.py`, `backend/tests/test_security_limits.py` (new), `backend/tests/test_governance.py`.
- **Dependencies:** P6-03.
- **Implementation approach:** Central limits, deadline propagation, reserved-marker escaping, audit/redaction, atomic ledger checks, deterministic mock seed reset, and fail-closed errors.
- **Acceptance criteria:** Oversized/deep/bomb-like requests stop before expensive work; raw content/secrets absent from logs/default DB; cost/latency/attempt ceilings cannot be exceeded by recovery.
- **Tests required:** Payload/depth/image/reference limits, timeout, injection markers, PII/log scans, concurrent budget check where feasible.
- **Complexity:** L
- **Hackathon requirement:** Yes
- **Startup-only:** No

#### P8-02 Complete validation, deployment, and demo backup
- **Objective:** Make the full demo reproducible locally and in containers with honest operating labels.
- **Exact files affected:** `.github/workflows/ci.yml`, `compose.yaml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example`, `README.md`, `docs/HACKATHON_REVIEW.md`, `frontend/e2e/cora.spec.ts`.
- **Dependencies:** P8-01.
- **Implementation approach:** Add migration/health readiness, test gates, pinned environment examples, resettable demo dataset, recorded fallback screenshots/artifact, and optional-live setup.
- **Acceptance criteria:** Backend Pytest, frontend build/Oxlint, Playwright desktop/mobile, Alembic upgrade, Compose config and available container smoke tests pass; demo works offline in mock mode.
- **Tests required:** Full repository validation commands and clean-database startup.
- **Complexity:** M
- **Hackathon requirement:** Yes
- **Startup-only:** No

### Phase 9: Startup roadmap

#### P9-01 Ship SDK and harden OpenAI gateway
- **Objective:** Provide stable client/gateway integration without duplicating policy.
- **Exact files affected:** `sdk/python/pyproject.toml` (new), `sdk/python/cora/__init__.py` (new), `sdk/python/cora/client.py` (new), `sdk/python/tests/test_client.py` (new), `backend/app/openai_compat.py`, `backend/app/main.py`, `backend/tests/test_openai_compat.py`.
- **Dependencies:** P8-02.
- **Implementation approach:** Generated/versioned DTOs, async client, idempotency, streaming usage/finish handling, retries at transport only, and gateway contract tests.
- **Acceptance criteria:** Example `CoraClient.run()` works; chat/responses conformance and streaming usage pass; SDK never computes routing locally.
- **Tests required:** SDK unit/contract tests, OpenAI compatibility suite, streaming disconnect/idempotency tests.
- **Complexity:** L
- **Hackathon requirement:** No
- **Startup-only:** Yes

#### P9-02 Add enterprise persistence, metering, and MCP expansion
- **Objective:** Replace local stores with production isolation and expose mature tools only after API stability.
- **Exact files affected:** `backend/app/database.py`, `backend/app/reference_store.py`, `backend/app/governance.py`, `backend/app/mcp_server.py`, `backend/migrations/versions/0004_enterprise_context_store.py` (new), `deploy/deploy-azure.ps1`, `docs/ENTERPRISE_OPERATIONS.md` (new), `backend/tests/test_enterprise_isolation.py` (new).
- **Dependencies:** P9-01.
- **Implementation approach:** PostgreSQL/object storage, encryption/KMS, row-level isolation, atomic quotas/metering, lifecycle/legal hold, signed references, audit export, and versioned MCP optimize/route/verify/stats tools.
- **Acceptance criteria:** Multi-instance restore and atomic quotas pass; tenant isolation is defense-in-depth; metering reconciles provider usage; deletion/legal hold and key rotation are documented/tested.
- **Tests required:** Cross-tenant property tests, concurrency/load/failover, migration/backup/restore, key rotation, provider invoice reconciliation, MCP conformance.
- **Complexity:** L
- **Hackathon requirement:** No
- **Startup-only:** Yes

## 15. Test Strategy

Mandatory focused coverage:

- JSON dedup/minification/table round-trip and no-benefit bypass.
- Log exact/template dedup with rare/error/stack preservation.
- RAG exact/near dedup with citations and contradictions.
- Code AST/signature/import/reference preservation and edit/security bypass.
- Provider-aware token counting and source precedence.
- Compression eligibility, all four levels, conservative/high-risk policy, dense/small bypass, and deterministic information-risk reasons.
- Tenant-scoped original restoration, expiry, selective restore, redacted/full/metadata-only behavior.
- Compression-caused verification failure and same-model original retry.
- Original-context model failure and model escalation.
- Output truncation and one-time budget increase; format-only retry.
- Expected and realized total cost including optimization, verification, every failure/retry, restoration, and escalation.
- Global cost/latency/attempt enforcement and circuit-breaker interaction.
- Mock determinism and mandatory `simulated_demo` labels.
- Full end-to-end plan/attempt/recovery trace and API/MCP/OpenAI compatibility.
- Four benchmark arms, negative cases, frozen split, all-failure economics, and reproducibility.
- UI labels, trace, cost decomposition, mobile/desktop fit, and no overlap.

Validation gates:

```powershell
& '.\backend\.venv\Scripts\python.exe' -m pytest '.\backend\tests' -q
Set-Location '.\frontend'; npm run build; npm run lint; npm run test:e2e
Set-Location '..'; & '.\backend\.venv\Scripts\python.exe' -m alembic -c '.\backend\alembic.ini' upgrade head
docker compose config --quiet
```

Run container smoke tests when Docker is available; report inability rather than implying success.

## 16. Critical Path and Parallel Work

Critical path:

`P0-01 -> P1-01 -> P1-02 -> P2-01 -> P2-03 -> P2-04 -> P3-02 -> P3-03 -> P4-01 -> P4-02 -> P4-03 -> P5-01 -> P5-02 -> P6-01 -> P6-02 -> P6-03 -> P8-01 -> P8-02`

Parallel opportunities:

- P1-03 can run alongside P1-02 after P1-01.
- P2-02 can run alongside P2-01 after contracts/tokenization stabilize.
- P3-01 can run alongside P2-02/P2-03.
- P5 UI scaffolding can begin against frozen P5-01 schemas while P6-01 dataset authoring proceeds.
- P5-03 and P6-02 can run in parallel after their dependencies.
- P7-01 is isolated and can run after benchmark contracts exist; it must not delay the hackathon path.
- Security test authoring for P8-01 can begin once reference and recovery contracts are frozen.

Recommended hackathon team lanes:

- **Control loop:** P1-01, P3-02, P3-03, P4-02, P4-03.
- **Optimization:** P1-02, P2-01 through P2-04.
- **Verification/data:** P1-03, P4-01, P6-01, P6-02.
- **Experience/demo:** P5-01 through P5-03, P6-03, P8-02.
- **Security/review:** continuous acceptance review, P8-01, and optional P7 spike.

## 17. Hackathon Demo Flow

1. Open the existing Playground with a repetitive JSON incident/customer workload.
2. Show original task/risk/content inspection and candidate plans, including a rejected aggressive plan.
3. Execute balanced JSON optimization and show locally measured/estimated token fields with simulated-demo provider metrics clearly separated.
4. Show small model and explicit output budget selected by expected verified-success cost.
5. Use a fixture where compressed context omits required evidence; original-evidence verifier fails.
6. Show attribution `compression_loss`, restore the original under tenant policy, and retry the same model.
7. Use a second fixture where original context still fails; escalate to medium and pass.
8. Show every attempt's cost/token/latency, restoration and escalation cost, baseline, net savings or loss, and final verified outcome.
9. Open Benchmark and compare all four arms, including a short dense/no-benefit case and a numerical case where compression is bypassed.
10. End on a high-risk fixture that becomes `REVIEW_REQUIRED` rather than returning an unverified answer.

Backup: a frozen simulated-demo artifact and screenshots may demonstrate the same trace if live provider or Docker access is unavailable. They must be labeled recorded simulated demo data.

## 18. Startup Evolution Roadmap

1. Stabilize versioned API contracts and provider capability registry.
2. Ship the thin Python SDK and production OpenAI-compatible streaming gateway.
3. Move originals/telemetry to encrypted PostgreSQL/object storage with regional tenant isolation.
4. Add authentication federation, atomic quotas, invoice reconciliation, usage export, rate limits, and SLAs.
5. Add OpenTelemetry traces/metrics, alerting, policy versioning, shadow/canary rollout, and kill switches.
6. Calibrate success/risk models from independently verified outcomes; require offline evaluation and promotion gates.
7. Evaluate semantic cache and learned optimization only after poisoning, privacy, and drift controls.
8. Expand MCP tools and SDK languages only from stable service contracts.
9. Offer Headroom or other compressors as reviewed plugins, never as policy owners.

## 19. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Scope exceeds hackathon time | Keep built-ins deterministic; defer learned compression, durable store, SDK, gateway hardening, and Headroom adapter. |
| Quality regression hidden by compressed evidence | Mandatory original-evidence verification and negative fixtures. |
| Retry economics erase savings | Plan expected fallback cost and report cost per verified success with all attempts. |
| Mock metrics undermine trust | Source on every metric, explicit simulated-demo labels, optional separate live benchmark. |
| Existing behavior regresses | Characterization tests and additive schema/endpoint migration. |
| Optimizer corrupts structured data | Invariants, round-trip tests, no-benefit bypass, safe fallback to original. |
| Sensitive original leaks | Metadata-only default, tenant-scoped TTL references, redaction, audit, no raw logs. |
| Planner becomes opaque | Deterministic rules, versioned config, candidate exclusions, cost decomposition, stable tie-breakers. |
| Provider/cache costs are misestimated | Prefer provider usage; label estimates; preserve frozen prefixes; benchmark paired arms. |
| Headroom integration destabilizes build | Isolated spike, optional out-of-process adapter, no MCP extra conflict, pin/review/rollback. |

## 20. Definition of Done

Hackathon completion requires:

- Built-in optimizer protocol, no-op, JSON, log, RAG, conversation, and tool-output strategies with safe code/plain-text policy.
- Task-aware eligibility and None/Conservative/Balanced/Aggressive plans.
- Model-aware token measurement with source labels.
- Explainable joint execution plan covering compression, model/provider, output/reasoning budget, verifiers, and fallback sequence.
- Verification against immutable original evidence.
- Typed attribution and bounded restore/retry/escalation with one total budget ledger.
- Tenant-scoped local restoration and no raw persistence in metadata-only mode.
- API, OpenAI, MCP compatibility and visual trace/cost decomposition.
- Four-arm frozen benchmark with negative cases and cost per verified successful task.
- Mock/estimated/measured/live labels throughout.
- Backend Pytest, TypeScript build, Oxlint, Playwright desktop/mobile, migrations, and Compose configuration passing in available environments.
- README/demo/security/license disclosures accurate; no Headroom dependency shipped by default.

## 21. First Coding Task

**First task:** P1-01, add optimizer contracts and the no-op adapter while preserving current `ContextOptimizer` behavior.

**Exact files:**

- `backend/app/optimization_models.py` (new)
- `backend/app/optimizers/__init__.py` (new)
- `backend/app/optimizers/base.py` (new)
- `backend/app/optimizers/noop.py` (new)
- `backend/app/context_optimization.py`
- `backend/tests/test_optimizer_contracts.py` (new)

**Test command:**

```powershell
& '.\backend\.venv\Scripts\python.exe' -m pytest `
  '.\backend\tests\test_optimizer_contracts.py' `
  '.\backend\tests\test_context_optimization.py' -q
```

Then run the full backend suite to confirm compatibility.

## 22. Final Recommendation and Blocking Questions

- **Recommendation:** Build CORA's deterministic optimizer independently and support both built-in and Headroom implementations through a pluggable provider interface. Do not install Headroom in the MVP.
- **Reasoning:** CORA must own joint policy, original-evidence verification, bounded recovery, privacy, and verified-success economics; built-ins minimize demo and supply-chain risk, while an adapter preserves future access to Headroom's broader compressors if measured value justifies its native/dependency/telemetry footprint.
- **First implementation task:** P1-01 optimizer contracts and no-op adapter.
- **Files modified by first task:** the six files listed in Section 21.
- **Testing:** focused optimizer-contract and current context-optimization tests, followed by full Pytest.
- **Genuinely blocking question:** None for P1-01 or the hackathon built-in path. A legal/security approval and a measured P7-01 go decision are blocking only for distributing or enabling the optional Headroom adapter.