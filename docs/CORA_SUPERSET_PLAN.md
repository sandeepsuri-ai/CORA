# CORA Inference Optimization Platform Plan

**Status:** Implementation-ready, updated 2026-09-18  
**Current implementation checkpoint:** Phases A-D verified; implementation plan complete
**Evidence rule:** Mock-mode cost, token, latency, and quality values are simulated demo data. VS Code Copilot host-model usage is excluded from CORA provider savings.

CORA should evolve by preserving its working provider-neutral control loop and extracting stable plugin contracts around it. The recommended path is built-in-first for the hackathon, optional adapter packages for specialized capabilities, direct OpenTelemetry export as the interoperability layer, and total expected cost per verified successful task as the routing objective. The existing demo remains the rollback baseline; all third-party integrations default off.

## 1. Repository Assessment

- Core orchestration in `backend/app/engine.py` implements profiling, content inspection, optimization planning, compression, model filtering, joint context/model execution planning, provider invocation, deterministic verification, bounded recovery, escalation, accounting, and persistence.
- A1 extracted `Generation`, `Provider`, `ProviderError`, and `ProviderRegistry` into `backend/app/providers/` while preserving imports from `app.engine`. Validation: 155 backend tests passed at 92% coverage.
- Stable boundaries include `OptimizerProvider`, `OptimizerRegistry`, provider contracts, pass-probability models, execution planning, recovery, local reversible storage, and Pydantic request/result contracts.
- Working context optimization includes no-op, JSON, logs, RAG, conversation, tool output, plain text, code, and image paths; four compression levels; safety bypasses; token accounting; and restoration references.
- Working surfaces include FastAPI, OpenAI-compatible chat/responses, CLI, MCP, React dashboard, SQLite telemetry, exact cache, experimental semantic cache, replay/shadow paths, Docker Compose, Azure OpenAI, and generic OpenAI-compatible providers.
- Prototype-only areas include live providers, active provider health, semantic cache, shared memory, failure learning, reversible storage, and historical routing. Grounding is mainly lexical; mock rubric quality is simulated. Tool calls are shaped but not executed.
- Customer-pilot gaps include encrypted durable reference storage, atomic distributed quotas/cache, rate limiting, webhook delivery, human review, provider billing reconciliation, OTLP export, retention deletion, production PostgreSQL validation, and calibrated learned routing.
- Hardcoded or frozen policy includes pass priors, tier rubric scores, cache TTL, retry/attempt limits, model health, benchmark fixtures, and mock token/latency assumptions.
- Demo risks include historical state changing repeated `/demo` routes and optional/live paths obscuring simulated versus measured evidence. Preserve mock defaults, metric labels, all-attempt accounting, and host-model exclusion.

The workspace now exposes Git commands, but the plan does not assume a remote or authoritative CI run. Capture a clean baseline commit before broad implementation.

## 2. Current CORA Capability Map

| Area | Status today | Reusable implementation | Main gap |
|---|---|---|---|
| Adaptive context analysis | Implemented | `content_inspection.py`, optimizer registry | Calibration and more content forms |
| Deterministic compression | Implemented | `optimizers/*` | Broader AST/table fidelity |
| Reversible context | MVP | `reference_store.py`, restore APIs | Encrypted durable lifecycle |
| Joint planning | Foundation implemented | `execution_planning.py`, `ExecutionPlan` | Cache/verifier/provider alternatives in one graph |
| Quality-aware routing | Priors plus history | `engine.py`, `intelligence.py` | Calibrated per-task/provider models |
| Verification/recovery | Implemented | `verification.py`, `recovery.py` | Strong grounding and human workflow |
| Exact cache | Implemented | SQLite cache | Versioning, stampede control, distribution |
| Semantic cache | Experimental | `HashedSemanticCache` | Embeddings, poisoning controls, persistence |
| Governance | MVP | auth, quota, policy, audit, retention | RPS, residency, deletion, encryption |
| Telemetry | Rich local records | normalized records/dashboard | OTLP and distributed correlation |
| Benchmarks | Reproducible mock suites | frozen corpora/four-arm studies | Adapter and live evidence |
| SDKs | Internal package only | HTTP/Pydantic contracts | Public Python and TypeScript SDKs |
| OpenAI gateway | Partial | chat/responses/models/SSE | Strict conformance and tools |
| MCP | Broad surface | `mcp_server.py` | Lifecycle/auth conformance |
| Deployment | Demo-ready | Compose/Azure script | Production topology and load evidence |

## 3. Open-Source Landscape and Due Diligence

These are engineering findings, not legal advice. Recheck the selected tag, actual license files, transitive dependencies, SBOM, and security advisories before adoption.

| Project | Maintainer and purpose | License/distribution | Runtime, deployment, and data | Recency/security | Weight, evidence, limits | Recommendation |
|---|---|---|---|---|---|---|
| Headroom | Headroom Contributors; context optimization, proxy, wrappers, MCP, memory | Apache-2.0; retain LICENSE/NOTICE and modification notices | Python/Rust plus TS; local/Docker; optional model downloads; anonymous beacon defaults on | v0.37.0, 2026-08-27; active; SECURITY policy and recent high CSWSH advisory | Native wheels, ONNX, tree-sitter, optional Torch; useful but self-authored workload-sensitive benchmarks | No MVP dependency; isolated optional adapter/benchmark after review |
| LLMLingua | Microsoft Research; learned prompt and long-context compression | MIT; retain notice | Python/Hugging Face; CPU possible, GPU useful; model download unless mirrored | v0.2.2, 2024-04-09; MSRC policy | Torch/Transformers; peer-reviewed LLMLingua family; lossy and workload-sensitive | Default optional learned compressor |
| GPTCache | Zilliz; exact/semantic cache | MIT | Python; local or external embeddings/vector stores | v0.1.44, 2024-08-01; low recent activity; no visible security policy | Broad dependency matrix; cache benchmarks but compatibility caveats | Not default; adapter only for proven customer need |
| RouteLLM | LMSYS; learned strong/weak routing | Apache-2.0 | Python/LiteLLM/HF; some routers require OpenAI embeddings | No GitHub releases; slow activity; no visible security policy | Research-oriented two-model routing; transfer needs calibration | Offline experimental learner, not online policy |
| Semantic Router | Aurelio AI; semantic intent routing | MIT | Python; local or hosted encoders/vector stores | v0.2.0.dev1 in 2026; active; v0.1.15 patched CVE-2026-42208 | Fast intent classification, not complete economic routing | Optional task-profile feature |
| LiteLLM | BerriAI; provider SDK/gateway | MIT outside `enterprise/`; review directory boundary | Python/TS/Rust; proxy/Docker/Helm/Terraform; sends requests to configured providers | stable v1.101.0, 2026-09-15; active; signed images; recent auth/SSRF/MCP advisories | Heavy, fast-moving, broad conformance and operational surface | Optional downstream model gateway, pinned and allowlisted |
| DeepEval | Confident AI; LLM/agent/RAG evaluation | Apache-2.0 | Python/TS; local metrics and optional cloud sync | Python 4.2.0 in 2026; active | Broad metrics; judge outputs require calibration | Documented evaluation alternative |
| Ragas | Vibrant Labs; RAG metrics/test generation | Apache-2.0 | Python; local/custom/hosted judges; analytics opt-out available | v0.4.3, 2026-01-13 | Strong RAG focus, narrower than CORA verification | Optional RAG-only evaluator |
| TruLens | TruEra/Snowflake; OTEL-native trace/evaluation | MIT | Modular Python; local or OTLP; configured judges may egress | v2.14.0 in 2026; active | Trace, RAG, agent, citation, schema, datasets, judge alignment | Default optional advanced evaluator |
| Guardrails AI | Guardrails AI; input/output validation | Apache-2.0 | Python/server/Docker; validators now direct PyPI packages | v0.11.0, 2026-08-14; advisory policy | Validator quality/dependency varies; ecosystem migration | Alternative after validator-specific review |
| Phoenix | Arize AI; tracing/evals/datasets/prompts/MCP | Elastic License 2.0; managed-service restriction | Python/TS clients, Docker/Helm; local; analytics opt-out | v20.14.0, 2026-09-18; active; security policy | Full platform is heavy; strong OTEL/OpenInference support | Generic OTLP compatibility; do not bundle without legal approval |
| Langfuse | ClickHouse/Langfuse; LLM engineering platform | MIT outside `ee/`; review enterprise boundary | TS platform plus Python/TS SDK; cloud or heavy self-host; telemetry opt-out | v4.38.0, 2026-09-18; active; recent RBAC/OAuth advisories | Mature platform, overlaps CORA UI/gateway | OTLP/export destination, not bundled default |
| OpenLIT | OpenLIT; OTEL tracing/cost/evals/prompts | Apache-2.0 | Python/TS/Go SDK and ClickHouse stack | v2.1.0 in 2026; active; security policy and prior CI advisory | SDK can be light; platform heavy; broad overlap | Direct OTLP default; optional backend compatibility |
| vLLM | vLLM community; high-throughput serving | Apache-2.0 | Accelerator-heavy OpenAI-compatible server | v0.29.0 in 2026; extremely active; security policy | Strong systems evidence; operationally outside CORA | External provider endpoint only |
| SGLang | LMSYS; serving and prefix caching | Apache-2.0 | GPU/cluster-heavy OpenAI-compatible server | v0.5.19 in 2026; extremely active | RadixAttention/prefix caching; not application policy | External provider endpoint only |
| Serena | Oraios AI; MCP/LSP code retrieval | v2 app GPL-3.0-or-later; SolidLSP MIT; v1.7.0 final MIT release | Local Python MCP plus language servers | Active v2 transition | Adjacent product, not compressor; GPL distribution implications | Document interoperability; do not bundle |

## 4. Headroom Capability-Parity Matrix

Evidence comes from Headroom's repository tree, README, `pyproject.toml`, release notes, and security pages rather than marketing alone.

| Capability | Headroom evidence | CORA today | Build | Integrate | Defer | Required test |
|---|---|---|---|---|---|---|
| Python library | `compress(messages)`, PyPI | Internal server package | Public `CoraClient` | No | No | Async/sync SDK contract |
| TypeScript SDK | `sdk/typescript`, npm | None | Typed OpenAPI client | No | Phase C | Node/browser contract |
| Drop-in proxy | OpenAI/Anthropic proxy | OpenAI chat/responses partial | Complete CORA gateway | LiteLLM downstream | No | Protocol/SSE conformance |
| Agent wrappers | Many `wrap` targets | Narrow CLI/proxy | Official documented integrations | No unsafe patching | Broad wrappers | Reversible setup smoke |
| MCP server | compress/retrieve/stats | Broad tool set | Canonical tools and aliases | No | No | Real stdio/auth lifecycle |
| Tool-output compression | Content router | Built-in | Harden invariants | Optional Headroom comparison | No | Nested tools/errors/citations |
| JSON compression | SmartCrusher | Deterministic built-in | Extend nested/table cases | No | No | Property/round-trip tests |
| Log compression | Log transforms | Built-in | Preserve chronology/errors | No | No | Adversarial incidents |
| Code compression | Multi-language AST | Python/basic code handling | Safe language-aware slicing | Serena only upstream | Broad AST languages | Syntax/semantic preservation |
| Prose compression | Kompress model | Conservative built-in | Keep lossless default | LLMLingua | No | Dense/unfavorable quality |
| RAG compression | Router/relevance | Built-in RAG optimizer | Citation-aware scoring | LLMLingua plus optional Ragas | No | Recall/faithfulness/citation |
| Conversation reduction | Live zones/history | Built-in conversation optimizer | Prefix-stable segmentation | LLMLingua | No | Multi-turn instruction retention |
| Image optimization | ML router/OCR | Pillow recompression | Metadata-safe deterministic path | No | ML/OCR routing | Visual quality/token proxy |
| Reversible retrieval | CCR/TTL/hash | Local scoped store | Durable encrypted contract | External store | No | Auth/TTL/tamper/delete |
| Cross-agent memory | Shared provenance/dedup | Process-local | Provider-neutral memory contract | External store later | Durability | Tenant/provenance/search |
| Deduplication | Context/memory/cache | Implemented | Version/hash semantics | No | No | Collision/cross-tenant |
| Prompt-cache preservation | CacheAligner/live zones | Partial `cache_frozen` support | Prefix-stability policy | Provider metadata via LiteLLM | No | Byte-prefix/cache-token accounting |
| Output verbosity | Output shaper | Partial | Provider mapping | LiteLLM normalization | No | Clamp-only/unsupported models |
| Reasoning effort | OpenAI/Anthropic mapping | Partial plan field | Provider mapping and cost | LiteLLM normalization | No | Fallback/accounting |
| Savings dashboard | Local dashboard | Context/benchmark views | Attribution/Pareto panels | OTLP | No | Simulated/measured labels |
| Offline benchmarks | Seeded suites | Frozen studies | Expand workloads/arms | Adapter arms | No | Reproducibility/unfavorable cases |
| Local-first | Local transforms/store | Yes | Preserve default | Optional local models | No | Network-deny test |
| Failure learning | Session mining | Recommendations | Shadow-only learner | RouteLLM experiment | Auto-promotion | Holdout/drift/rollback |
| Configuration | Env/config/CLI | JSON/settings/env | Versioned plugin/policy manifests | No | No | Drift/backward compatibility |
| Health diagnostics | Doctor/perf/debug | Partial | Plugin readiness/degradation | No | No | Missing dependency/outage |
| Docker | Published image/Compose | Compose | Optional profiles only | External services separate | Kubernetes Phase D | Health/non-root/config |

## 5. Competitor and Tool Comparison

- Headroom is strongest as a broad local context layer and agent proxy. CORA should match useful categories while differentiating on verified-task economics, governance, recovery, and evidence attribution.
- LLMLingua is the strongest focused learned compressor candidate, but it is lossy and heavier than CORA built-ins.
- RouteLLM is useful research for learned two-model routing. CORA should consume predictions, not surrender final policy.
- Semantic Router is an intent classifier, not a complete cost/quality router. Its route/confidence should become profiler features.
- LiteLLM is the best optional provider gateway. CORA remains the control plane and treats LiteLLM as transport.
- TruLens best matches CORA's trace-level verified-task objective. DeepEval and Ragas remain alternatives.
- Direct OTLP avoids coupling CORA to Phoenix, Langfuse, or OpenLIT.
- vLLM and SGLang are serving engines, not CORA policy competitors.

## 6. License and Security Findings

- MIT and Apache-2.0 are permissive, not copyleft. Preserve notices and Apache NOTICE/modification/patent terms.
- Headroom has default-on anonymous telemetry, native/model supply-chain surface, recent security history, and a current MCP `<2.0` constraint conflicting with CORA `mcp>=2.2,<3`. Isolate it.
- LiteLLM's OSS/enterprise boundary and recent auth/SSRF/MCP advisories require pinned versions, signed-image verification, allowlists, disabled request-controlled upstreams, and recurring review.
- Phoenix ELv2 restricts offering substantial functionality as a managed service. Embedding or bundling needs legal approval.
- Langfuse OSS excludes enterprise directories. Do not package `ee` content; disable telemetry for private deployments.
- Serena v2 application code is GPL-3.0-or-later. Do not vendor or distribute it without legal review.
- GPTCache's age and absent visible security policy make it unsuitable as CORA's default production cache.
- Model adapters require pinned artifacts, trusted registries, offline mirrors, model cards, and `trust_remote_code=false`.
- Every adapter must declare data egress, telemetry defaults, secrets, downloads, SPDX/license metadata, SBOM, and a kill switch.

## 7. Build-Versus-Integrate Decisions

**Build internally:** plugin contracts and registry; joint policy; content inspection; deterministic optimizers; reference access policy; exact cache; verification and recovery; governance; accounting and attribution; experiments; API contracts; mock benchmark; OTLP event schema.

**Integrate optionally:** LLMLingua for learned text/RAG compression; LiteLLM for provider breadth; TruLens for advanced evaluation; Semantic Router for intent features; generic OTLP destinations; vLLM/SGLang as external endpoints.

**Defer or exclude:** mandatory Headroom; GPTCache default; RouteLLM online control; multiple evaluation/observability stacks; GPU serving inside CORA; image OCR/model routing; autonomous instruction writes; unsafe agent patching; Phoenix or Serena bundling; billing claims without reconciliation.

## 8. CORA Superset Definition

CORA's meaningful superset is a closed-loop inference control plane, not merely more compressors. It analyzes context, chooses cache/context/model/provider/output/reasoning/verification/fallback policy, validates against original evidence, attributes failure, recovers within hard constraints, and reports complete cost per verified outcome. It remains functional with every adapter disabled.

Headroom-style coverage should include Python/TS clients, gateway, MCP optimize/restore/stats, content-aware optimization, reversible references, deduplication, prefix preservation, verbosity/reasoning controls, local-first operation, diagnostics, benchmark/dashboard evidence, shared-memory contracts, and failure evidence.

CORA extends beyond this with capability/residency filtering, total-path-cost routing, deterministic and advanced verification, original-evidence recovery, quality-aware caching, governance, human review, complete attempt accounting, replay/shadow/A-B experiments, governed learning, and component attribution.

## 9. Target Architecture

```mermaid
flowchart TD
    Clients[Dashboard / SDKs / OpenAI clients / MCP agents] --> Transports[Thin HTTP, OpenAI, MCP and CLI transports]
    Transports --> Engine[CoraEngine policy and state machine]
    Engine --> Profiler[TaskProfiler and ContextAnalyzer]
    Engine --> Planner[JointPlanner and ModelRouter]
    Engine --> Verify[ResponseVerifier and RecoveryPolicy]
    Planner --> Plugins[Versioned plugin registry]
    Plugins --> Builtins[Built-in and no-op implementations]
    Plugins --> Adapters[Optional adapters]
    Adapters --> External[LLMLingua / LiteLLM / TruLens / OTLP]
    Engine --> Data[(Tenant-scoped cache, references and telemetry)]
```

- Transports validate and translate only.
- `CoraEngine` owns state transitions and policy.
- Plugins expose typed, versioned contracts and never own global routing policy.
- Tenant/project context is mandatory on data-plane calls.
- Normalized events preserve source and implementation attribution.
- Adapter failures degrade according to explicit policy, never silently.

## 10. Plugin Interfaces

Protocols should be immutable and async-capable, with `plugin_id`, semantic `version`, `capabilities`, and `health`. Plugins receive scoped settings and do not write telemetry independently.

```python
class ContextAnalyzer(Protocol):
    def analyze(self, content: ContentBundle, profile: TaskProfile) -> ContentInspection: ...

class ContextOptimizer(Protocol):
    async def analyze(self, content: ContentBundle, profile: TaskProfile) -> CompressionPlan: ...
    async def compress(self, content: ContentBundle, plan: CompressionPlan) -> CompressionResult: ...

class ReversibleStore(Protocol):
    async def put(self, request: ReferencePutRequest) -> ContentReference: ...
    async def get(self, request: RestoreRequest) -> RestoredContent: ...
    async def delete(self, request: ReferenceDeleteRequest) -> None: ...

class CacheProvider(Protocol):
    async def get(self, request: CacheLookup) -> CacheMatch | None: ...
    async def put(self, request: CacheWrite) -> None: ...
    async def invalidate(self, request: CacheInvalidation) -> int: ...

class TaskProfiler(Protocol):
    def profile(self, request: AgentRunRequest) -> TaskProfile: ...

class ModelRouter(Protocol):
    def rank(self, context: RoutingContext, candidates: list[ModelCandidate]) -> list[RoutingDecision]: ...

class ModelProvider(Protocol):
    def generate(self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile) -> Generation: ...
    def health(self) -> bool: ...

class ResponseVerifier(Protocol):
    async def verify(self, request: VerificationRequest) -> VerificationReport: ...

class GuardrailProvider(Protocol):
    async def check_input(self, request: GuardrailRequest) -> GuardrailResult: ...
    async def check_output(self, request: GuardrailRequest) -> GuardrailResult: ...

class TelemetryExporter(Protocol):
    async def export(self, events: list[NormalizedEvent]) -> ExportResult: ...

class RoutingPolicyLearner(Protocol):
    async def train(self, dataset: TrainingDataset) -> PolicyCandidate: ...
    async def evaluate(self, candidate: PolicyCandidate) -> PolicyEvaluation: ...
```

The registry is keyed by contract kind and plugin ID. Built-in/no-op implementations are always available. Missing optional extras produce diagnostics, not startup failure.

## 11. Joint Optimization Algorithm

1. Normalize the request and apply governance constraints.
2. Inspect content and produce original plus eligible optimized variants. Preserve exact and cache-frozen segments.
3. Probe exact cache, then eligible semantic cache. Include similarity, age, policy/version provenance, and re-verification cost.
4. Filter models/providers by task capability, context window, tool/format/reasoning support, allowlists, residency, health, and remaining budgets.
5. Enumerate feasible tuples of context optimizer/level, cache policy, model/provider, output budget, reasoning effort, verifier, and fallback sequence.
6. Estimate full path cost including routing, compression, cache, input/output, verification, retries, escalation, and review/failure penalties.
7. Reject candidates violating hard quality, latency, budget, privacy, safety, or reliability constraints.
8. Choose minimum expected cost per verified success and record runner-up explanations and uncertainty.
9. Execute through the existing budget ledger; update actual totals after each attempt.
10. Verify against original evidence and attribute failures.
11. Recover in bounded order: restore original, increase output, reduce compression, strict-format retry, change model, change provider, human review.
12. Emit measured/provider-reported/estimated/simulated provenance and feed outcomes to offline learning only.

For a plan $p$:

$$
C_p = C_{analysis}+C_{compression}+C_{cache}+C_{input}+C_{output}+C_{verification}
      +\sum_i P_i(C_{retry,i}+C_{escalation,i})+P_{review}C_{review}+P_{failure}C_{failure}
$$

Rank feasible plans by:

$$
J(p)=\frac{\mathbb{E}[C_p]}{P(verified\ success\mid p)}
$$

All failed and escalated attempts are included. Copilot host-model usage is excluded.

## 12. API, SDK, Proxy, and MCP Plan

- Keep existing `/api/v1/agent/run`, context optimize/restore, benchmark, runs, models, capabilities, and governance endpoints backward-compatible.
- Add plan evaluation, plugins, experiments, replay, and review endpoints by phase.
- Python SDK exposes sync/async `CoraClient.run`, optimize, restore, verify, runs, and stats without depending on server internals.
- TypeScript SDK mirrors OpenAPI types and supports Node/browser cancellation and streaming.
- Complete `/v1/chat/completions` and `/v1/responses` parameter propagation, streaming/backpressure, tools, retrieval, and CORA extensions.
- CORA remains the public policy proxy; LiteLLM is an optional downstream transport.
- Canonical MCP tools are `cora_run`, `cora_optimize`, `cora_route`, `cora_verify`, `cora_restore`, and `cora_stats`; retain aliases through deprecation.
- Agent integrations use documented base URLs, callbacks, SDKs, or MCP. Do not patch unsupported third-party internals.

## 13. Data Model

Retain normalized run, attempt, verification, optimization, plan, recovery, and cache records. Add additive tables:

- `plugin_registrations`: kind, ID, version, capabilities, config hash, health, enablement, license/security metadata.
- `policy_versions`: immutable policy payload, parent, status, promotion, and rollback timestamps.
- `reference_objects`: tenant/project, hash, encrypted object URI, key version, expiry, deletion state, dedup scope.
- `cache_entries_v2`: tenant/project namespace, exact/semantic key, model/prompt/policy/schema versions, confidence, verification, expiry/invalidation.
- `experiments` and `assignments`: deterministic arms, holdouts, stop conditions.
- `human_review_items`: risk, reason, evidence references, status, resolution, audit chain.
- `provider_usage_reconciliation`: request ID, reported usage/cost, invoice period, status.
- `routing_training_examples` and `model_health_samples`: redacted features, outcomes, provenance, retention.

Use additive Alembic migrations: expand, dual-write, backfill, switch reads, contract. Production content uses envelope encryption. Tenant isolation requires negative tests for every query path.

## 14. UI Changes

- Decision inspector: selected plan, rejected alternatives, expected versus actual component cost, confidence, and fallback sequence.
- Context view: analyzer result, implementation/version, level, information risk, bypass reason, reversibility, expiry, and restore authorization.
- Pareto/Experiments view: quality, cost, latency, and verified-success tradeoffs.
- Plugins/Health view: implementation, status, version, data egress, telemetry, license review, and degraded reason.
- Cache view: exact/semantic confidence, verification, invalidation, and tenant namespace without content leakage.
- Human review queue only in startup phase.
- Preserve simulated-demo labels and suppress savings for failed/review-required runs.
- Extract frontend contracts and fetch logic into `frontend/src/api/types.ts` and `frontend/src/api/client.ts` before new screens.

## 15. Benchmark Methodology

Arms:

1. Unoptimized large-model baseline.
2. Compression-only or Headroom-compatible arm.
3. Routing-only arm.
4. Cache-only arm.
5. CORA built-in full optimization.
6. CORA with selected adapters.

Workloads cover repetitive JSON, logs, code/search, RAG, long conversations, dense prose, numerical/tabular records, tools, ad quality, and high risk.

Unfavorable strata include short/dense/exact-quote inputs, all-row numerical data, adversarial logs, rare cache queries, provider outages, distribution shift, compression-induced evidence loss, and retry cascades.

Primary endpoint: cost per verified successful task. Secondary metrics: input/output/cache tokens; router/compressor/cache/verifier overhead; total and TTFT latency; quality and confidence interval; cache precision/recall; retries; escalation; human review; failure taxonomy; and provider health.

Separate simulated, estimated, provider-reported, invoiced, and human-rated evidence. Freeze datasets and policies before evaluation. Use paired comparisons, deterministic seeds, Wilson/bootstrap intervals, and disclose loss/direct-large cases. Attribute every adapter's overhead and savings to its ID/version.

## 16. Hackathon MVP Boundary

Included: built-in deterministic optimization, local restoration, routing, deterministic verification, bounded recovery/escalation, exact cache, normalized telemetry, dashboard, OpenAI/MCP surfaces, mock benchmarks, plugin contracts, and demo reproducibility.

Excluded from the hackathon runtime: LLMLingua/Torch, LiteLLM proxy, RouteLLM, GPTCache, full observability platforms, GPU serving, embedding semantic cache, learned promotion, public billing, distributed storage, webhooks, and review UI.

## 17. Startup Roadmap

- **Phase A, Hackathon hardening:** extract contracts, freeze baseline, protect demo determinism, complete provenance and plan explanations, strengthen reference behavior and benchmarks.
- **Phase B, Extended prototype:** LLMLingua, LiteLLM, TruLens, OTLP, Semantic Router, and one isolated Headroom comparison.
- **Phase C, Developer platform:** Python/TS SDKs, strict OpenAI proxy, canonical MCP, semantic cache, durable replay/shadow/A-B, vLLM/SGLang and agent documentation.
- **Phase D, Startup platform:** PostgreSQL/object storage/KMS, strong auth, tenancy, rate limits, durable queues, billing reconciliation, residency/retention/legal hold, private deployment, and governed learned routing.

## 18. File-by-File Backlog

| ID | Phase | Objective and implementation | Exact files/directories | Dependencies | Decision | Acceptance criteria/tests | Size | Hackathon | Startup | Review |
|---|---|---|---|---|---|---|---|---|---|---|
| A0 | A | **Verified:** freeze baseline evidence and plan | repo root, `docs/CORA_SUPERSET_PLAN.md`, `docs/CORA_BASELINE_EVIDENCE.md` | First | Build/docs | 159 backend tests at 91.95%; build/lint/audit; 17 E2E pass/5 skip; Compose/evidence green | S | Yes | Yes | No |
| A1 | A | **Verified:** extract provider contract/registry | `backend/app/providers/*`, `engine.py`, `test_provider_contract.py` | A0 | Build | 159-test baseline preserved; provider package fully covered | S | Yes | Yes | No |
| A2 | A | **Verified:** define plugin contracts, manifests, no-ops, registry | `backend/app/plugins/{__init__,contracts,registry,manifest}.py`; `backend/tests/test_plugin_contracts.py` | A1 | Build | 14 focused contract tests; 163 full tests at 92.18%; graceful degradation verified | M | Yes | Yes | Yes |
| A3 | A | **Verified:** adapt built-ins while engine retains policy | `optimizers/*`, `verification.py`, `intelligence.py`, `reference_store.py`; `test_builtin_plugins.py` | A2 | Build | 40 focused tests; 174 full tests at 92.17%; evidence reproducible | M | Yes | Yes | No |
| A4 | A | **Verified:** joint candidate graph/cost decomposition | `execution_planning.py`, `benchmark_metrics.py`, `engine.py`; `test_joint_planning.py` | A3 | Build | Full expected-path ranking; request attempt cap integrated; combined 201-test gate | L | Yes | Yes | No |
| A5 | A | **Verified:** harden references: selective restore, hashes, TTL, deletion, tenancy | `reference_store.py`; `test_reference_store_hardening.py` | A3 | Build | 40 focused security/regression tests; combined gate green | M | Yes | Yes | Security |
| A6 | A | **Verified:** frozen superset benchmark and unfavorable cases | `cora-superset-v1.json`, `optimization_benchmark.py`; `test_superset_benchmark.py` | A3 | Build | Six-arm manifest, 17 cases, deterministic output, evidence preserved | M | Yes | Yes | No |
| A7 | A | **Verified:** deterministic judge demo and provenance | `JudgeDemo.tsx`, JudgeDemo CSS, `a7-demo.spec.ts` | A4 | Build | Repeated API-backed route/metrics identical; unsupported restore proof disclosed | S | Yes | No | No |
| A8 | A | **Verified:** typed API client and decision UI | `frontend/src/api/*`; `App.tsx`, CSS, `a8-ui.spec.ts` | A2/A4 | Build | Build/lint clean; full Playwright 23 pass/9 intentional skip | M | Yes | Yes | No |
| B1 | B | **Verified:** optional LLMLingua optimizer | `adapters/llmlingua.py`; aggregate registry/tests | A2/A6 | Integrate | Disabled default, bounded daemon timeout, citation/quality fallback | M | No | No | Yes |
| B2 | B | **Verified:** optional LiteLLM model provider | `adapters/litellm_provider.py`; aggregate registry/tests | A1/A4 | Integrate | Transport only; provider/host allowlists and SSRF tests | L | No | Yes | Yes |
| B3 | B | **Verified:** optional TruLens verifier | `adapters/trulens_verifier.py`; aggregate registry/tests | A2/A6 | Integrate | Mandatory CORA gate preserved; bounded optional evaluation | M | No | No | Yes |
| B4 | B | **Verified:** redacted bounded OTLP exporter | `telemetry/{base,otlp}.py`; aggregate registry/tests | A2 | Build/OTel | Tenant isolation; export failure never blocks runs | M | No | Yes | Security |
| B5 | B | **Verified:** Semantic Router profile feature | `adapters/semantic_router_profiler.py`; aggregate registry/tests | A2/A6 | Integrate | Advisory feature only; CORA remains final router | M | No | No | Yes |
| B6 | B | **Verified:** isolated Headroom benchmark worker | `adapters/headroom_worker.py`; benchmark script/tests | A6 | Experiment | Benchmark-only; sanitized process, telemetry off, attribution | M | No | No | Yes |
| C1 | C | **Verified:** Python SDK | `sdk/python/`; package/tests/docs | A4 | Build | Sync/async, cancellation, typed errors, wheel/PEP 561 | M | No | Yes | No |
| C2 | C | **Verified:** TypeScript SDK | `sdk/typescript/`; package/tests/docs | A4 | Build | Node/browser Fetch, cancellation, SSE, typed errors | M | No | Yes | No |
| C3 | C | **Verified:** supported OpenAI and MCP conformance | `openai_compat.py`, `mcp_server.py`, `main.py`, `engine.py`, tests/docs | A4 | Build | Chat/Responses params and SSE; uniform errors; canonical MCP tools/auth | L | No | Yes | Security |
| C4 | C | **Verified:** persistent semantic cache and defenses | `backend/app/cache/`; `intelligence.py`; migration/API/tests | A2/A5 | Build | Tenant/project/version namespace, TTL/capacity, invalidation, mandatory reverify | L | No | Yes | Security |
| C5 | C | **Verified:** durable replay/shadow/A-B | `database.py`, `experiments.py`, migration, API/UI/tests | A4/B4 | Build | Salted deterministic assignment, metered shadow, idempotency, stop/rollback | L | No | Yes | Security |
| D1 | D | **Verified:** encrypted object store/PostgreSQL | `storage/*`; database/migration/Compose/tests | A5 | Build/cloud | AEAD, deletion, tenancy, concurrency, SQLite/PostgreSQL migrations | L | No | Yes | Legal/security |
| D2 | D | **Verified:** OIDC/RBAC/RPS/residency/retention | governance/settings/database/migration/tests | D1 | Build/identity | OIDC claims, atomic limits, residency, legal hold, audit | L | No | Yes | Legal/security |
| D3 | D | **Verified:** durable webhooks and review queues | `webhooks.py`; workers/database/migration/API/tests | D1 | Build | HMAC, idempotency, leases, bounded retry/DLQ, review lifecycle | L | No | Yes | Security |
| D4 | D | **Verified:** billing reconciliation/metering | invoice records/API/migration/tests | B2/D1/D2 | Build/provider API | Scoped idempotent provider invoice reconciliation | L | No | Yes | Legal/security |
| D5 | D | **Verified:** governed learned routing | policy records/API/experiments/migrations/tests | C5/D1/D4 | Build | Evidence guardrails/integrity, promotion, drift pause, rollback | L | No | Yes | Security/RAI |
| D6 | D | **Verified:** production deployment/SLOs | hardened images, Compose/Azure, SLO/backup/runbook/tests | D1-D4 | Build | Non-root, read-only, secrets, autoscale, restore, SLO smoke | L | No | Yes | Security |

## 19. Critical Path and Ownership

Critical path:

```text
A0 -> A1 -> A2 -> A3 -> A4 -> A7/A8 -> C1/C2/C3 -> D1 -> D2/D4 -> D5/D6
```

Parallel work:

- A4, A5, and A6 after A3.
- B1, B3, B4, and B5 after A2/A6; B2 after A1/A4; B6 isolated.
- C1 and C2 after API freeze.
- D2 and D3 after D1.

Ownership:

- `engine.py`: sequencing, state machine, and joint policy only.
- `plugins/` and models: stable contracts/manifests.
- `optimizers/`, `providers/`, `adapters/`, `cache/`, `telemetry/`: implementations without global routing policy.
- `main.py`, `openai_compat.py`, `mcp_server.py`, CLI/SDKs: thin transports.
- `database.py` and migrations: persistence and tenant-scoped queries.
- Frontend: renders backend metrics; never recomputes authoritative totals.

## 20. Migration and Rollback Strategy

- Commit/tag the current mock demo baseline.
- Keep v1 schemas compatible; add optional fields before requiring them.
- Feature-flag every adapter and isolate dependency groups.
- Use additive expand/dual-write/backfill/read-switch/contract migrations.
- Make policy versions immutable with parent and rollback target.
- Shadow routers/optimizers before serving.
- Roll back on verified-success degradation, budget overrun, latency breach, cache precision loss, or drift.
- Add dataset IDs rather than rewriting frozen evidence.

## 21. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Compression quality loss | Risk/exactness bypass, original evidence, mandatory verification, restore-first recovery |
| Candidate explosion | Hard-filter first, cap candidates, memoize analysis, record omitted alternatives |
| LiteLLM duplicates policy | CORA chooses target; LiteLLM transports and reports actual deployment |
| Semantic-cache poisoning | Tenant/version namespaces, source trust, confidence, TTL, invalidation, re-verification |
| Supply-chain compromise | Pins/hashes, SBOM, signed images, artifact allowlists, recurring advisory review |
| Telemetry leakage | Redact before export, metadata-only default, opt-in content, egress allowlist |
| Learned-router regression | Temporal holdout, calibration, drift, shadow/A-B, explicit promotion and rollback |
| Misleading savings | Include all attempts/overheads, source labels, no failed-task savings, invoice reconciliation |
| Demo regression | Adapter-off baseline, deterministic fixtures, repeated-demo E2E |
| License exposure | No copying, preserve notices, isolate ELv2/GPL tools, legal review |

## 22. Definition of Done

**Hackathon:** baseline gates pass; all mock metrics say simulated demo data; repeated demo is deterministic; plugin extraction changes no public behavior; requested benchmark strata reproduce; all attempts and overhead are counted; Copilot host usage is excluded.

**Extended prototype:** LLMLingua, LiteLLM, TruLens, and OTLP install independently, default off, expose health/egress/version, pass contract tests, fall back safely, and attribute benchmark impact.

**Developer platform:** Python/TS SDKs, OpenAI/MCP conformance, semantic cache, replay/shadow/A-B, and external serving/observability compatibility pass end-to-end tests.

**Startup platform:** authenticated multi-tenant distributed deployment, encrypted lifecycle storage, atomic limits, billing reconciliation, durable queues, SLO/load/chaos evidence, governed learned routing, and legal/security signoff.

## 23. Next Implementation Task

Phases A-D are complete. There is no remaining implementation task in this plan.
Future work is governed maintenance: managed KMS/blob adapters, live-provider chaos
coverage, external identity discovery/JWKS rotation, and recurring SLO/restore drills.

Exact files:

- Keep dependencies, images, and provider adapters patched and pinned.
- Exercise PostgreSQL backup/restore and encrypted-object integrity quarterly.
- Re-run live-provider and SLO evidence before every production promotion.
- Rotate OIDC, API, webhook, and encryption keys under the runbook.

Implementation constraints:

- Do not reinterpret mock metrics as live provider or invoice evidence.
- Do not auto-promote learned policies without fresh experiment guardrails.
- Treat migrations as additive evidence-preserving changes.
- Preserve provider-neutral contracts and thin transports.
- Keep optional Phase B adapters disabled and Headroom out of production registration.
- Continue labeling every mock metric as simulated demo data and exclude Copilot host usage.

Verification:

1. Run the complete backend, SDK, frontend, browser, migration, and Compose gates.
2. Run PostgreSQL concurrency and production-container SLO smoke checks.
3. Run full backend Pytest with coverage at least 90%.
4. Run frontend build, lint, audit, Playwright, evidence, and Compose validation.
5. Repeat independent security and operations review for material changes.

## Final Selection Summary

**Exact Headroom capabilities CORA should implement:** Python and TypeScript clients; drop-in OpenAI gateway; official/reversible agent integrations; MCP run/optimize/route/verify/restore/stats; adaptive optimization for tool output, JSON, logs, code/search, prose, RAG, conversations, and tables; reversible references; dedup/shared-memory contract; prefix-cache preservation; output verbosity/reasoning controls; dashboard; offline benchmarks; local-first mode; diagnostics; configuration; and failure evidence.

**Capabilities CORA should deliberately exclude:** copied Headroom source, branding, tests, or architecture; mandatory Headroom dependency; unsafe agent patching; uncontrolled autonomous instruction writes; GPU serving inside CORA; simultaneous duplicate tools for one concern; image ML/OCR until customer value is demonstrated; and superiority claims without reproducible evidence.

**Selected default optional integrations and rationale:**

- LLMLingua: focused MIT-licensed learned compression with peer-reviewed evidence.
- LiteLLM: broad active provider/gateway surface, with CORA retaining policy and pinning a reviewed stable build.
- TruLens: OTEL-native trace/evaluation model and judge-alignment capabilities fit verified-task optimization.
- Direct OpenTelemetry/OTLP: avoids observability lock-in and supports Phoenix, Langfuse, OpenLIT, and standard collectors.
- Semantic Router: fast active intent/profile feature, but not the final economic router.

**What makes CORA materially broader than Headroom:** joint context/cache/model/provider/output/reasoning/verifier/fallback optimization; capability and governance filtering; original-evidence verification; failure-attributed recovery; human-review boundaries; complete successful-task accounting; quality-aware cache acceptance; experiment/replay/drift controls; and component-level evidence attribution.