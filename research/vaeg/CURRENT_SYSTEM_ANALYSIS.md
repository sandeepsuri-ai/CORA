# VAEG Current System Analysis

**Audit date:** 2026-09-19  
**Scope:** Read-only analysis before VAEG production changes

## Executive finding

CORA is not merely a sequential compression-then-routing heuristic. The current implementation already enumerates candidate combinations of context representation, model/provider, output budget, reasoning effort, verifier strategy, and bounded fallback attempts. It ranks feasible paths by expected cost per verified success with deterministic tie-breaking.

That result narrows the VAEG research hypothesis. A broad claim for "joint planning" or "cost per verified success" would overlap both the existing CORA implementation and substantial published work. The unimplemented technical gap is more specific:

1. Critical information is not represented as stable, typed spans with per-span integrity, sensitivity, and task relevance.
2. Information-loss risk is a configured heuristic multiplied into model success probability, not a calibrated chance constraint enforced per request.
3. Restoration is a fallback label that restores the complete original context. Selective span restoration is supported by the reference-store API but is not represented and scored as a graph action.
4. Candidate paths do not carry estimate provenance or uncertainty intervals for every metric.
5. Learned estimates are experimental and do not yet satisfy the requested drift, shadow, canary, rollback, and no-leakage protocol as one integrated planner contract.

## Repository state and instructions

No `AGENTS.md` exists in the workspace. The applicable repository instruction is [`.github/copilot-instructions.md`](../../.github/copilot-instructions.md): keep FastAPI and MCP thin, retain routing behavior in the engine, label mock metrics simulated demo data, count failed/escalated attempts, exclude VS Code host-model usage, preserve provider-neutral contracts, and validate backend changes with Pytest.

Git reports `No commits yet on master`; every repository path is untracked. Therefore every existing file is treated as pre-existing user work. No files were staged, committed, deleted, or rewritten during this audit.

## Current request lifecycle

1. API, OpenAI-compatible, and MCP transports validate and translate requests. [main.py](../../backend/app/main.py), [openai_compat.py](../../backend/app/openai_compat.py), and [mcp_server.py](../../backend/app/mcp_server.py) are transport surfaces.
2. `CoraEngine.run` creates the run and trace, applies tenant/project scope and governed constraints, and profiles task complexity, risk, output format, and token estimates. See [engine.py](../../backend/app/engine.py#L1167).
3. Content inspection detects structure, redundancy, density, exactness signals, high-risk work, source code, and reserved markers. See [content_inspection.py](../../backend/app/content_inspection.py#L18).
4. The optimizer produces original and, when eligible, optimized context variants with an estimated information-risk value and reversible references. See [optimization_models.py](../../backend/app/optimization_models.py#L92) and [engine.py](../../backend/app/engine.py#L900).
5. Model filtering enforces health, task, tool, structured-output, tier, provider, context-window, budget, and latency constraints. See [engine.py](../../backend/app/engine.py#L200).
6. `build_execution_plans` enumerates context/model/output-budget/reasoning/verifier attempt candidates and builds bounded fallback paths. See [execution_planning.py](../../backend/app/execution_planning.py#L197).
7. Each path is priced by reach probability. Expected cost includes context analysis/compression/cache overhead, generation, verification, fallback escalation, review, and terminal failure. See [execution_planning.py](../../backend/app/execution_planning.py#L262).
8. Feasibility rejects paths that exceed worst-case cost, worst-case latency, attempt count, or minimum success probability. Selection minimizes expected cost per verified success with deterministic tie-breaking. See [execution_planning.py](../../backend/app/execution_planning.py#L398).
9. Cache hits are re-verified. A miss executes the selected model route, records all provider retries, verifies against immutable original evidence, attributes failures, and applies bounded recovery. See [verification.py](../../backend/app/verification.py#L141) and [recovery.py](../../backend/app/recovery.py#L16).
10. A successful verified answer completes. Exhausted high-risk work becomes `REVIEW_REQUIRED`; other exhausted work fails. Run, attempt, verifier, cost, token, latency, trace, cache, and optimization metadata are persisted.

## Existing joint-planning behavior

The planner's unit of choice is an `AttemptCandidate` containing:

- context variant and compression strategy;
- model and provider;
- output token budget;
- reasoning effort;
- verifier strategy;
- predicted success probability.

`build_candidate_graph` creates one path per primary candidate and attaches higher-success fallback candidates up to the global attempt limit. `evaluate_candidate_path` computes reach-weighted generation, verification, escalation, review, and failure costs. `select_candidate_plan` uses this deterministic order:

1. expected cost per verified success;
2. expected total cost;
3. expected latency;
4. information risk;
5. original context before optimized context;
6. provider, model, output cap, reasoning effort, and plan ID.

This is genuine bounded joint selection over the dimensions represented in the candidate model. It is not yet a general execution graph: fallback generation is greedy, graph node/edge types are implicit, and cache/restoration/abstention are not independently enumerable actions.

## Information preservation and restoration

`ContentSegment` already carries a stable segment ID and SHA-256 hash. `LocalReferenceStore` enforces tenant, project, optional run scope, TTL expiry, size limits, retention mode, and hash verification. Its plugin advertises `selective_restore` because callers may request a subset of reference IDs. See [reference_store.py](../../backend/app/reference_store.py#L18).

Current limitations:

- Segments are coarse content units, not typed critical spans.
- There is no extractor for numbers, dates, identifiers, negations, instructions, contract terms, code symbols, stack traces, JSON keys, schema constraints, citations, evidence, tool parameters, or safety constraints.
- Trace output must not expose content, but it also lacks redacted span-category counts and span-level provenance.
- Recovery chooses `restore_original_context`; the engine switches to the full original context rather than selecting relevant spans.
- Restoration cost is a constant fallback transition cost, not token- and latency-priced content reintroduction.

## Learning and calibration

Static routing priors live in [routing.json](../../backend/config/routing.json). [intelligence.py](../../backend/app/intelligence.py) blends local historical outcomes only after a minimum sample threshold. [routing_model.py](../../backend/app/routing_model.py) and [learning.py](../../backend/app/learning.py) are experimental; current benchmark evidence documents 16 fixtures and 32 observations with a 10/3/3 train/validation/holdout split and 0% default canary.

This is insufficient evidence for production learned planning. VAEG must retain deterministic estimates as the authority and treat learned estimates as advisory until calibration error, uncertainty, workload generalization, drift, and rollback gates pass.

## Accounting and evidence invariants

The following invariants are already implemented and must remain true:

- Failed, retried, restored, and escalated attempts contribute to token, monetary-cost, and latency totals.
- Verification of optimized requests uses immutable original evidence.
- Hard governance constraints can only tighten request constraints.
- Tenant/project boundaries apply to stored references and run retrieval.
- Cache hits are re-verified against current policy.
- Missing or unreliable evidence fails safely; unresolved high-risk work requires review.
- Mock cost, token, latency, and quality values are simulated demo data.
- VS Code Copilot host-model usage is excluded from CORA provider savings.
- Benchmark loss cases and failed claim gates remain visible.

## Baseline benchmark interpretation

The frozen `cora-superset-v1` evaluation set has 18 fixtures and five arms. The recorded full-CORA arm has lower simulated demo cost per verified success than large-original but fails the maximum per-fixture quality-regression gate (6% versus a 2% limit), so the aggregate savings claim is suppressed. See [BENCHMARK_METHODOLOGY.md](../../docs/BENCHMARK_METHODOLOGY.md) and [BENCHMARK_RESULTS.md](../../docs/BENCHMARK_RESULTS.md).

This is evidence-governed reporting, not evidence of production savings or novelty.

## Security and Responsible AI boundary

The current design provides tenant/project scoping, retention modes, scoped references, integrity hashes, deterministic verification, bounded recovery, audit records, and a high-risk review boundary. [SECURITY_AND_PRIVACY.md](../../docs/SECURITY_AND_PRIVACY.md) and [RESPONSIBLE_AI.md](../../docs/RESPONSIBLE_AI.md) also disclose limits: pattern-based PII handling is incomplete de-identification, local reference storage is not a multi-region production store, and deterministic verifiers are not human or independent semantic judgments.

VAEG must not weaken these controls. A learned estimator may rank feasible paths but may never authorize a path rejected by policy, tenancy, privacy, safety, capability, context-window, budget, regional, or evidence constraints.

## Research gate implications

- **Already present:** bounded joint context/model/output/verifier planning; expected cost per verified success; deterministic constraints and tie-breaking; original-evidence verification; full-context restoration; outcome-informed pass priors; trace and accounting.
- **Product extensions, not presumed novel:** explicit graph types, richer trace schemas, feature flags, calibration operations, and dashboard views.
- **Research hypothesis to test:** whether typed protected spans plus a calibrated critical-information-loss chance constraint and verifier-directed selective restoration improve cost per verified success relative to no restoration, full retry, and direct escalation without violating quality gates.
- **Patent posture:** unresolved. Published applications cover dynamic prompt compression/selection, restoration of abbreviated content, graph orchestration, model routing, verification, and feedback. No patentability claim is made.
