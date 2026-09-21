# Novelty Implementation Gap Analysis

**Compared:** `research/vaeg/TECHNICAL_SPECIFICATION.md` against current source  
**Gate:** `research/vaeg/NOVELTY_GATE.md`  
**Rule:** Reuse existing CORA components; implement only gaps needed for narrowed N2+N3 and safe evaluation.

| Component | Classification | Current evidence | Required action |
|---|---|---|---|
| Existing joint planner | Already implemented and conformant infrastructure | `backend/app/execution_planning.py` enumerates context/model/verifier attempts and minimizes expected cost per verified success. | Reuse; do not claim as novel. |
| Typed protected spans | Already implemented and conformant | `planning/protected_spans.py` has 13 deterministic categories, priorities, confidence, hashes, and bounded extraction. | Add bound/timeout observability and broader negative tests only. |
| Stable scoped span identity | Implemented differently | IDs include tenant/project/run/segment plus offsets/category/content hash; `EXTRACTOR_VERSION` is not in the ID. | Preserve current opacity; include extractor version in graph/provenance, not content. |
| Span sensitivity/expiry/reference linkage | Implemented but incomplete | `ProtectedSpan` has optional `reference_id` but no sensitivity or expiry; engine restores from in-memory original text rather than authorized per-span references. | Do not add durable storage for research preview; document that candidate mode requires request-local original content and existing tenant boundary. |
| Risk point estimate and upper bound | Already implemented and conformant for deterministic preview | Weighted omitted-span risk plus confidence-derived margin in `protected_spans.py`. | Keep labelled deterministic, not statistically calibrated. |
| Calibrated chance constraint | Placeholder/mock only | Bounds are policy margins, not holdout calibration. | Do not claim calibration; learned component remains shadow-only and inactive. |
| Planning-time hard risk constraint | Already implemented and conformant | `execution_planning._infeasibility_reasons` rejects risk/confidence violations. | Preserve. |
| Recovery-time risk recheck | Missing | Selective composed context is checked only for token dominance, not residual risk/confidence. | Reassess restored context and reject if still above request risk limit. |
| Explicit graph node/edge types | Already implemented and conformant | `planning/nodes.py` and `graph.py`. | Preserve as product infrastructure. |
| Rejected-candidate explanations | Implemented but incomplete | Existing candidate graph has rejection reasons, but VAEG trace summary exposes only feasible path count and selected ID. | Add redacted rejected-path counts/reason codes. |
| Selective-restoration node | Already implemented and conformant | `ContextRestoration` plus `MISSING_EVIDENCE` and unrolled retry edges. | Preserve. |
| Verifier-directed restoration | Already implemented and conformant | Engine passes failed mandatory evaluator names to `select_restoration_spans`; end-to-end recovery test exists. | Add residual-risk and transition assertions. |
| Restoration authorization | Implemented differently | Current candidate path uses request-local original text; durable reference store separately enforces tenant/project/run scope and hashes. | Candidate mode must remain request-local; no cross-tenant lookup. Add explicit trace provenance. |
| Restoration integrity | Already implemented and conformant | Constant-time SHA-256 compare before selecting content. | Preserve and test tamper fail-closed. |
| Restoration dominance | Already implemented and conformant | Planner and engine skip selective retry when composed token count is not smaller than full retry. | Record rejection reason in trace/experiment. |
| Restoration expected cost | Implemented but incomplete | Expected restoration input cost is added using floats; transformation/cache/verifier costs include constants or zeros. | Preserve existing planner arithmetic for compatibility; report simulated estimates and verify decomposition. Exact money remains authoritative in realized persistence, not research estimates. |
| Realized all-attempt accounting | Already implemented and conformant | Engine totals every failed, retried, restored, and escalated provider attempt. | Add explicit restoration category from observed retry deltas where possible. |
| Verification authority | Already implemented and conformant | Mandatory deterministic checks control completion; TruLens is advisory. | Preserve. |
| Escalation economics | Already implemented and conformant infrastructure | Reach-weighted fallback attempts and realized costs. | Reuse; no novelty claim. |
| Operational mode `legacy` | Implemented implicitly | `vaeg_enabled=False`. | Replace boolean semantics with explicit mode while accepting the old flag as compatibility input. |
| Operational mode `shadow` | Missing at engine level | Calibration has a shadow enum; engine does not produce a non-authoritative VAEG decision while executing legacy. | Implement planner-only shadow trace with no response effect. |
| Operational mode `candidate` | Implemented implicitly | `vaeg_enabled=True` executes VAEG for any request. | Restrict to explicit benchmark/demo traffic marker or mock mode plus request opt-in. |
| Operational mode `active` | Contradicted by evidence gate | No promotion evidence; active must not be available. | Validate configuration rejects active mode until an explicit future promotion artifact/version is configured. |
| Deterministic fallback | Already implemented and conformant | No feasible VAEG path rebuilds original-context plans. | Add mode/timeout/overflow reasons and equivalence tests. |
| Planner timeout | Missing | No deadline around extraction/planning. | Add monotonic deadline checks in bounded loops and fallback on timeout. |
| Graph/search-size bounds | Implemented but incomplete | Request attempts <=3 and spans <=512; no explicit max candidate/node/path settings. | Add configurable limits and deterministic truncation/fallback. |
| Cancellation propagation | Implemented differently | Synchronous engine/provider API has request timeout but no cancellation token. | Do not invent async cancellation in this bounded patch; verify planner timeout and existing SDK stream cancellation. Document transport limitation. |
| Trace redaction | Already implemented and conformant | Graph summary has counts/categories/opaque IDs; tests check original content absent. | Add mode, timing, bounds, rejection codes, predicted/observed separation. |
| Estimate provenance | Already implemented and conformant | `EstimateProvenance` plus plan fields. | Preserve; label all mock economics simulation. |
| Learned calibration | Implemented but incomplete and unnecessary now | `ConstrainedCalibrationLayer` has split, ECE, drift, shadow, canary, and kill switch; no sufficient data. | Do not integrate into execution authority. Expose only experimental boundary in docs/tests. |
| Cache planning | Implemented differently | Graph includes cache node, but cache is still executed before full VAEG planning in engine. | Unnecessary for narrowed N2+N3; do not refactor. |
| Decimal persistence | Already implemented elsewhere | Production money uses `Decimal`/`Numeric(20,8)`; planning estimates remain floats. | Do not rewrite shared planner for a research preview; verify realized totals and disclose estimate rounding. |
| API compatibility | Already implemented and conformant | VAEG nested under optional `execution_plan.vaeg`; request risk constraint additive. | Add optional mode/preview request fields only if required; preserve defaults. |
| SDK compatibility | Implemented but incomplete | Risk limit is typed; no VAEG mode or trace type. | Add optional mode/preview fields and generic trace type without breaking clients. |
| Frontend/Judge integration | Unnecessary for selected contribution before promotion | Current UI has no VAEG view; Judge Mode is stable. | Keep Judge Mode untouched. At most expose research data through API/trace, not default UI. |
| Five-policy mechanics experiment | Already implemented but insufficient | 18 fixtures, synthetic omission, no end-task quality; selective composed retry is larger than full retry. | Preserve as negative evidence. |
| Natural-omission end-task experiment | Missing and currently blocked | Existing frozen fixtures influenced extractor/implementation and cannot independently establish generalization. | Add protocol and runner contract; do not fabricate independent holdout. Report blocked/unresolved. |
| Baselines/ablations | Implemented but incomplete | Existing superset has large/small/routing/compression arms; VAEG artifact has five restoration policies. | Produce a crosswalk; do not manufacture meaningless ten-arm comparisons. |
| Planner overhead metrics | Missing | No direct timing/candidate counts in response/artifact. | Add local measured planner duration and graph counts; preregister p95 <=25 ms for deterministic local corpus. |
| Independent review | Missing | Prior validation was lead-authored; read-only audit found both true gaps and one false finding. | Run an independent post-change review and resolve every finding explicitly. |

## Confirmed Defects To Fix

1. Boolean VAEG activation does not implement required `legacy`, `shadow`, `candidate`, and blocked `active` modes.
2. No explicit VAEG planner timeout or candidate/node/path bound is enforced.
3. Selectively restored context is not reassessed against the critical-loss hard constraint before retry.
4. VAEG trace omits mode, planner overhead, configured bounds, rejected reasons, and predicted-versus-observed separation.
5. Current experiment cannot answer the approved end-task hypothesis and must remain negative/inconclusive evidence.

## Deliberately Excluded Work

- A new general joint planner, router, verifier, cache, provider gateway, or cost objective.
- Learned active policy or expanded calibration claims.
- A Judge Mode redesign or default VAEG demonstration.
- New third-party dependencies.
- Live/provider/human evidence without credentials, invoices, consent, and independent raters.
- Patent drafting or claim language.
