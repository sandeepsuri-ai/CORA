# Verified Adaptive Execution Graph Technical Specification

**Version:** 0.1 research implementation  
**Date:** 2026-09-19  
**Status:** Approved for disabled-by-default implementation and controlled experiments  
**Novelty posture:** Research hypothesis only; no patentability claim

## 1. Problem statement

CORA already jointly ranks bounded combinations of context representation, model/provider, output budget, reasoning effort, verifier strategy, and fallback attempts. Its remaining technical weakness is that context-loss risk and restoration are coarse:

- information risk is a point estimate that reduces predicted success but is not a hard constraint;
- critical information is not represented as typed spans;
- restoration retries the full original context;
- restoration cost and expected benefit are not represented as distinct candidate actions;
- estimate confidence and provenance are not uniformly attached to planning values.

VAEG extends, rather than replaces, the existing planner to test whether critical-span-aware selective restoration improves complete cost per verified success without reducing safety or verified quality.

## 2. Technical hypothesis

For context-transforming requests, a deterministic constrained planner that:

1. extracts typed, integrity-bound critical spans;
2. estimates an upper bound on critical-information-loss probability;
3. rejects transformations above a per-request risk threshold;
4. represents selective restoration as an explicit priced graph action; and
5. uses verifier evidence to choose relevant omitted spans;

will reduce complete expected and realized cost per verified success relative to full-context retry and direct escalation while preserving existing quality, latency, privacy, tenancy, safety, and budget gates.

This is falsified if holdout evaluation violates any preregistered gate in [NOVELTY_GATE.md](NOVELTY_GATE.md).

## 3. Non-goals

- Claiming that execution graphs, compression, routing, verification, cascades, restoration, or online learning are individually novel.
- Replacing `CoraEngine` or moving policy into FastAPI, OpenAI-compatible, or MCP transports.
- Using an unrestricted LLM as policy authority.
- Promoting learned planning without sufficient independent data and calibration evidence.
- Persisting raw protected content in traces, metrics, or metadata-only retention mode.
- Rewriting provider adapters, cache implementations, or the existing optimizer registry.
- Claiming live savings from mock execution.

## 4. Terminology

- **Execution graph:** Directed acyclic graph of feasible typed actions for one request. Conditional recovery edges may return to model execution but are unrolled to the request's finite attempt limit.
- **Candidate path:** One finite root-to-terminal sequence through the unrolled graph.
- **Protected span:** A typed interval in original content that may be necessary for task success and has a stable opaque ID plus an integrity hash.
- **Critical-information loss:** Omission or mutation of a protected span in a transformed context beyond its preservation rule.
- **Selective restoration:** Reintroduction of only identified omitted protected spans before retry.
- **Verified success:** A terminal result satisfying every mandatory deterministic verifier and any policy-required evidence gate.
- **Estimate:** A value, confidence, uncertainty bound, and provenance tuple.
- **Fallback:** The current deterministic CORA planner and full-context recovery behavior.

## 5. Graph representation

The graph is immutable after construction and contains:

```text
ExecutionGraph
  graph_id
  request_fingerprint
  policy_version
  nodes: tuple[ExecutionNode, ...]
  edges: tuple[ExecutionEdge, ...]
  candidate_paths: tuple[CandidatePath, ...]
  rejected_paths: tuple[RejectedPath, ...]
```

Every node has `node_id`, `node_type`, redacted parameters, and metric estimates. Every edge has `source`, `target`, `edge_type`, condition, and transition estimates. IDs are deterministic hashes of canonical non-secret fields. Candidate and trace ordering is deterministic.

## 6. Node types

- `InputContext`: immutable original bundle and request fingerprint.
- `ProtectedSpanExtraction`: deterministic typed spans and aggregate coverage metadata.
- `ContextTransformation`: original/no-op or optimizer-produced representation.
- `ContextRestoration`: a declared subset of protected span IDs and insertion policy.
- `CacheLookup`: exact or semantic lookup with policy scope.
- `ModelExecution`: provider/model, output cap, reasoning effort, and tool/format capabilities.
- `DeterministicVerification`: mandatory CORA verifier chain against original evidence.
- `SemanticVerification`: optional advisory verifier; never overrides mandatory failures.
- `Escalation`: transition to a different model/provider or human-review boundary.
- `Abstain`: controlled non-answer when constraints cannot be satisfied.
- `Finalization`: verified response and complete accounting.

## 7. Edge types

- `SEQUENCE`: unconditional next action.
- `CACHE_HIT`: verified cache terminal path.
- `CACHE_MISS`: continue to model execution.
- `VERIFIED`: mandatory verification passed.
- `MISSING_EVIDENCE`: verifier result supports selective restoration.
- `RETRY`: same model/provider under a changed context or output policy.
- `ESCALATE`: stronger or alternate compatible model/provider.
- `REVIEW`: high-risk unresolved work to human review.
- `ABSTAIN`: no feasible or sufficiently evidenced path.

## 8. Protected-span model

A protected span contains:

```text
span_id               deterministic opaque identifier
category              typed preservation reason
start/end             offsets in the original segment only
segment_id            stable source segment identifier
content_sha256         integrity hash of exact bytes
reference_id           optional authorized restoration-store reference
priority               deterministic policy priority
confidence             extractor confidence
sensitivity            non-content policy label
expires_at             inherited reference retention boundary
extractor_version      rule/model version
```

Initial deterministic categories:

- numbers and monetary values;
- dates and times;
- identifiers, UUIDs, emails, URLs, and citation markers;
- named entities when deterministically recognizable;
- negations;
- explicit instructions and modal obligations;
- contractual conditions;
- code symbols and source locations;
- stack-trace frames and exception names;
- JSON keys and schema-required markers;
- retrieved evidence/citation references;
- tool-call names and parameters;
- safety and policy constraints.

Overlapping detections are merged only when preservation semantics are compatible. Content is never emitted in traces. Trace summaries contain category, count, hashes truncated for correlation, confidence, and restoration decision.

## 9. Feasibility constraints

A candidate path is feasible only if deterministic code confirms all applicable constraints:

- allowed tenant, project, region, provider, and deployment;
- retention and data-egress policy;
- model health, task, format, tool, and context-window capability;
- worst-case monetary budget;
- worst-case latency budget;
- global attempt limit;
- minimum verified-success probability;
- maximum upper-bound critical-information-loss risk;
- minimum evidence confidence;
- required verifier availability;
- safety and review policy.

Learned estimates may rank feasible paths but cannot alter feasibility results.

## 10. Objective function

For path $p$ and request $x$:

$$
p^* = \arg\min_{p \in \mathcal{P}_{feasible}(x)}
\frac{\mathbb{E}[C_{total}(p\mid x)]}
{\max(P(S_{verified}=1\mid p,x), \delta)}
$$

where $\delta$ is a numerical floor used only to avoid division by zero. Complete expected cost is:

$$
C_{total} = C_{analysis} + C_{transformation} + C_{cache}
+ \sum_i P(reach_i)(C_{generation,i}+C_{verification,i})
+ C_{retry} + C_{escalation} + C_{restoration}
+ C_{review} + C_{failure} + C_{operational}.
$$

Costs must not be double-counted: category values are views over the same attempt ledger, while `total` is the authoritative sum of atomic charges.

Constraints include:

$$
P(S_{verified}=1\mid p,x) \ge q_{min},
$$

$$
U_{1-\alpha}\left[P(L_{critical}>\epsilon\mid p,x)\right] \le r_{max},
$$

$$
E[T(p\mid x)] \le T_{max},
$$

plus the hard constraints in section 9. $U_{1-\alpha}$ is a conservative upper confidence bound; missing calibration yields `1.0`, forcing original-context fallback when $r_{max}<1$.

## 11. Estimate and uncertainty representation

Each estimate carries:

```text
value
lower_bound
upper_bound
confidence
provenance
model_version
sample_count
workload_key
observed_at
```

Allowed provenance values:

- `deterministic_formula`;
- `historical_calibration`;
- `learned_prediction`;
- `provider_measurement`;
- `replay_estimate`;
- `simulation`.

Mock provider estimates use `simulation`. Local token counts and elapsed optimizer time may use deterministic or measured-local provenance, but they do not convert downstream mock metrics into measured provider evidence.

## 12. Critical-information-loss estimator

The deterministic initial estimator compares protected spans with transformed content using exact normalized matching and transform-declared preservation mappings.

For $n$ protected spans with weights $w_i$ and losses $z_i \in \{0,1\}$:

$$
\hat r = \frac{\sum_i w_i z_i}{\sum_i w_i}.
$$

Until calibrated data is sufficient, the planner uses a conservative upper bound:

$$
r_{upper} = \min(1, \hat r + m_{policy}),
$$

where `m_policy` is versioned and non-decreasing for lower-confidence extraction. A lossless transform with verified invariants may use zero margin only for the invariants it proves. The estimate records extractor and transform versions.

## 13. Planner algorithm

1. Canonicalize the request without retaining secret content in identifiers.
2. Build the immutable original `ContentBundle`.
3. Extract protected spans and optionally store authorized span references.
4. Generate original and eligible transformed contexts.
5. Calculate protected-span coverage and risk bounds per transformation.
6. Generate compatible model/provider/output/verifier attempts.
7. Add zero or more unrolled recovery actions: no retry, full retry, selective restoration, direct escalation, selective restoration then escalation.
8. Reject paths violating hard constraints.
9. Compute complete expected cost, verified-success probability, information-loss upper bound, and latency.
10. Sort by objective, then total cost, latency, risk, original-context preference, provider, model, action sequence, and path ID.
11. Execute only the selected path through `CoraEngine`'s global budget ledger.
12. If estimates are absent, stale, incompatible, or below confidence, select the deterministic original-context fallback or abstain/review.

Enumeration is bounded by configured context variants, model count, restoration candidates, and attempt limit. The initial implementation must cap every dimension before Cartesian expansion.

## 14. Deterministic fallback

The fallback is the existing CORA behavior:

- original context;
- current deterministic model filtering and ranking;
- mandatory deterministic verification;
- full-context retry when the existing recovery policy selects restoration;
- bounded model escalation;
- `REVIEW_REQUIRED` for unresolved high-risk work;
- no optimization claim when evidence gates fail.

Any VAEG exception, malformed estimate, hash mismatch, missing reference, stale calibration, or graph-size limit triggers this fallback and a redacted trace event.

## 15. Selective restoration behavior

Selective restoration is eligible only when:

- the primary attempt used transformed context;
- a mandatory verifier indicates missing evidence, grounding, required-field, numeric, citation, schema, or policy failure;
- omitted protected spans exist;
- each selected reference passes tenant/project/run authorization, TTL, and integrity verification;
- the restored request fits remaining cost, latency, attempt, and context-window budgets.

The selector ranks omitted spans by verifier-to-category mapping, explicit required evidence, task type, priority, and source order. It restores the smallest deterministic prefix that fits the restoration budget. Restored content is appended in a delimited evidence section; original offsets are not exposed to providers unless policy permits.

If selective restoration cannot be authorized or priced, use full-context fallback. If selective restoration fails verification, follow the selected path's escalation edge; do not loop indefinitely.

## 16. Verification contract

- Mandatory deterministic verifiers remain authoritative.
- Verification receives immutable original evidence and the exact set of restored span IDs.
- Optional semantic verification is advisory unless a future policy explicitly requires it in addition to deterministic gates.
- A pass requires all mandatory checks and the request quality threshold.
- Verification results may identify missing-evidence categories but cannot directly relax constraints.
- Hash mismatch is a hard failure and security event.

## 17. Escalation and abstention

Escalation changes model/provider only when capability and remaining budgets permit. Restoration and escalation are separately charged. High-risk unresolved output enters `REVIEW_REQUIRED`; lower-risk work returns `FAILED` or an explicit `Abstain` result when no path is feasible. No unverified answer is returned as completed.

## 18. Online-learning boundary

The initial VAEG planner is deterministic. An experimental estimator may later predict success, loss risk, verifier failure, escalation, latency, and cost only under these controls:

- immutable versioned records and feature schema;
- grouping by workload before train/validation/holdout split to prevent leakage;
- frozen benchmark fixture exclusion from training;
- calibration metrics including Brier score, expected calibration error, reliability diagrams, and upper-bound coverage;
- uncertainty intervals and minimum sample counts;
- workload and subgroup evaluation;
- drift tests against a versioned reference window;
- shadow mode before canary mode;
- deterministic percentage assignment and rollback;
- environment kill switch;
- fallback on missing, stale, shifted, or low-confidence estimates.

The learned component never changes hard constraints or restoration authorization.

## 19. Trace format

The additive VAEG trace object contains:

```json
{
  "graph_id": "opaque",
  "feature_flag": "vaeg",
  "planner_version": "vaeg-0.1",
  "selected_path_id": "opaque",
  "nodes_considered": 0,
  "paths_feasible": 0,
  "paths_rejected": 0,
  "objective": {"value": 0.0, "provenance": "deterministic_formula"},
  "critical_information": {
    "span_count": 0,
    "categories": {},
    "loss_risk_upper_bound": 0.0,
    "evidence_confidence": 0.0
  },
  "restoration": {
    "policy": "none|full|selective|direct_escalation|selective_then_escalation",
    "span_ids": [],
    "estimated_tokens": 0
  },
  "rejections": [{"path_id": "opaque", "reason_codes": []}]
}
```

No raw span content, prompt text, secrets, provider credentials, tenant identifiers, or full hashes appear in the trace.

## 20. Failure behavior

- Extraction failure: original-context fallback.
- Unsupported content type: original-context fallback.
- Missing estimate or confidence below threshold: original-context fallback.
- Risk bound above threshold: reject transformed path.
- Reference missing/expired/unauthorized: do not restore; full-context fallback if locally available and policy permits, otherwise escalate/review.
- Integrity mismatch: delete/quarantine reference, emit security audit, and fail closed.
- Budget exhaustion: do not attempt restoration or escalation.
- Graph bound exceeded: deterministic truncation by stable ordering, then fallback if no complete candidate remains.
- Planner exception: current CORA route with a redacted degraded trace event.

## 21. Computational complexity

Let $S$ be protected spans, $C$ context variants, $M$ models, $B$ output budgets, $E$ reasoning settings, $V$ verifier strategies, $R$ restoration choices, and $A$ maximum attempts.

Deterministic span extraction is $O(nk)$ for input length $n$ and bounded rule families $k$. Candidate generation is bounded by $O(CMBEVR)$. Naive path enumeration is exponential in $A$; implementation therefore uses fixed $A \le 3$, bounded restoration choices, dominance pruning, and stable top-$K$ fallback generation. The current planner's greedy fallback construction remains the deterministic fallback.

## 22. Security and tenancy requirements

- Every reference is bound to tenant, project, run, retention mode, expiry, and content hash.
- Cross-scope lookup returns no content and no existence oracle.
- Metadata-only mode stores no restorable raw span.
- PII-redacted mode stores only policy-approved redacted content.
- Trace IDs are opaque and content-free.
- Constant-time digest comparison is used for restored content.
- Provider and region restrictions are applied before scoring.
- Optional adapters cannot silently egress content.
- Deletion and legal-hold behavior follow existing retention policy.
- Logs and telemetry contain counts/categories, never protected content.

## 23. Feature flag and compatibility

- Environment flag: `CORA_VAEG_ENABLED=false` by default.
- Existing requests and responses remain valid.
- Additive request constraint: maximum critical-information-loss risk.
- Additive response data is nested under the existing execution-plan/trace surfaces.
- Disabling VAEG restores byte-for-byte policy semantics of the current planner, excluding unavoidable timestamps/run IDs.
- No database migration is required for the first bounded implementation; only redacted trace metadata is persisted through existing JSON fields.

## 24. Experimental design

Primary comparison uses the same immutable fixtures and provider/verifier configuration across five policies:

1. no restoration;
2. full-context retry;
3. selective restoration;
4. direct escalation;
5. selective restoration followed by escalation.

Primary endpoint:

$$
\text{complete cost per verified success} =
\frac{\sum C_{all\ attempts+verification+restoration}}{\# verified\ successes}.
$$

Mandatory secondary endpoints:

- verified success and quality regression;
- critical-span survival recall and weighted loss;
- restoration precision and recall;
- restored versus full-context tokens;
- planner and end-to-end latency;
- escalation and abstention rates;
- Brier score, expected calibration error, and interval coverage;
- result by task type, risk level, span category, and held-out workload;
- all loss cases.

No aggregate improvement claim is allowed unless existing quality gates and preregistered risk/calibration gates pass.
