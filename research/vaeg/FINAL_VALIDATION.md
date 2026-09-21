# VAEG Final Validation

**Date:** 2026-09-19  
**Implementation status:** Experimental, disabled by default  
**Research status:** Mechanics validated; end-task benefit unresolved  
**Legal status:** No patentability or freedom-to-operate conclusion

## Delivered scope

- Phase 1 current-system and baseline audit.
- Primary-source prior-art matrix across compression, routing, cascades, selective prediction, joint planning, gateways, and published patent documents.
- Six-candidate novelty gate separating product differentiation, research contribution, and legal uncertainty.
- Technical specification for a bounded extension of the existing CORA planner.
- Provider-neutral protected-span extraction with stable opaque IDs and SHA-256 integrity.
- Conservative critical-information-loss upper bound and evidence confidence.
- Hard planner constraints for risk and confidence.
- Explicit typed VAEG nodes/edges and deterministic graph IDs.
- Selective-restoration action with expected and realized token/cost accounting.
- Dominance fallback to full-context retry when selective restoration is not smaller.
- Disabled-by-default `CORA_VAEG_ENABLED` engine integration.
- Shadow/canary/kill-switch calibration boundary with leakage and drift gates.
- Reproducible five-policy restoration-mechanics artifact.
- Additive Python SDK, TypeScript SDK, frontend, environment, README, and CI contracts.

## Validation results

| Gate | Result | Evidence |
|---|---:|---|
| Backend full suite and coverage | Pass | 411 passed, 3 skipped, 2 warnings in 137.57 s; 91.71% coverage, above 90%. |
| Focused protected-span tests | Pass | Extraction, scoped IDs, risk upper bound, verifier-directed selection, and tamper rejection pass. |
| Focused graph/planner tests | Pass | Typed graph, deterministic IDs, hard risk/confidence rejection, expected restoration accounting, and uncompressed VAEG path pass. |
| Engine selective-restoration test | Pass | Failed optimized attempt retries the same model with `selective_restored` context and opaque span IDs. |
| Calibration controls | Pass | Split/benchmark leakage rejection, shadow mode, deterministic canary, kill switch, drift, and ECE gate pass. |
| VAEG evidence tests | Pass | Deterministic 18-fixture, 90-row, five-policy artifact; claim suppression asserted. |
| Context evidence freshness | Pass | Official `--check` exited 0. |
| Superset evidence freshness | Pass | Official `--check` exited 0. |
| Routing evidence freshness | Pass after regeneration | Initial baseline was stale; official generator rewrote it, then `--check` exited 0. Artifact still contains 32 observations, 16 fixtures, 6 holdout observations, and original limitations. |
| VAEG evidence freshness | Pass | Official `--check` exited 0. |
| TypeScript SDK | Pass | Build and 8 tests passed. |
| Python SDK | Pass after environment correction | First checkout invocation failed collection because `cora_sdk` was not on `PYTHONPATH`; rerun with `PYTHONPATH=src` passed 9 tests. |
| Frontend | Pass | TypeScript/Vite build passed with 2,426 modules; Oxlint passed. |
| Compose syntax | Pass | `docker compose config --quiet` exited 0. |
| Editor diagnostics | Pass | No diagnostics in changed backend, test, script, or research files. |

## Security properties validated

- Span IDs do not contain protected content and change across tenant scope.
- Restoration recomputes and constant-time compares SHA-256 before using span content.
- VAEG trace summaries contain categories, counts, estimates, and opaque IDs only.
- Existing tenant/project/run reference-store authorization remains unchanged.
- Metadata-only retention still creates no durable restorable content.
- Mandatory deterministic verification remains authoritative.
- Learned calibration cannot override feasibility and defaults disabled/shadow-only.
- Kill switch, drift, low confidence, missing estimates, and calibration failure return deterministic fallback estimates.

## Experimental result

The fault-injection study restores 10.3889 source tokens on average for selective restoration versus 79.8333 for full retry, and both reduce mean conservative loss-risk upper bound from 0.384590 to 0.055540. However, the complete selective retry input averages 82.2778 tokens versus 79.8333 for full retry because short-context delimiter and duplication overhead dominates. The runtime and planner therefore suppress selectively restored paths when composed token count is not lower.

These are mechanics and simulated demo metrics. They do not demonstrate end-task quality improvement or provider savings.

## Novelty outcome

- N1 joint planning: product feature only.
- N2 critical-information risk constraint: narrowed research hypothesis.
- N3 selective restoration as planned action: narrowed research hypothesis.
- N4 cost per verified successful task: product feature only.
- N5 evidence-governed optimization: product feature only.
- N6 outcome-adaptive planning: narrowed, advisory, experimental only.

No invention or patentability claim passed this work. Close patent documents include US20240394477A1, US20240394479A1, US20240296315A1, US20250069595A1/US12525230B2, and US20250259075A1. Specialist claim-chart review remains required before any filing or legal conclusion.

## Remaining scientific work

1. Preregister a natural-omission benchmark with immutable train/validation/holdout groups.
2. Obtain independent labels for whether omitted spans are task-critical.
3. Calibrate risk bounds and report Brier score, ECE, interval coverage, and workload drift.
4. Run the five recovery policies with actual end-task verification and complete all-attempt costs.
5. Retain all unfavorable and abstained cases.
6. Run live-provider and invoice-reconciled evaluation before any production savings statement.
7. Require security/privacy/legal review before customer data or patent activity.

## Final decision

**GO** for continued local research and disabled-by-default shadow evaluation.  
**NO-GO** for learned-policy canary, production enablement, customer savings claims, research novelty claims, or patentability claims.
