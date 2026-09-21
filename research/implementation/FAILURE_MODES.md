# VAEG Failure Modes

| Failure | Detection | Response | User-visible evidence |
|---|---|---|---|
| No context or no protected spans | Empty extraction | Original-context planning | Span count and deterministic provenance only |
| Extraction limit reached | Stable top-priority truncation | Mark truncated; use bounded set | Configured span limit and truncation flag |
| Planner deadline exceeded | Monotonic deadline | Legacy planner | Redacted timeout class, no content |
| Cancellation requested | Cancellation callback | Abort VAEG and return to caller/legacy boundary | Cancellation reason code |
| Candidate limit exceeded | Candidate count | Stable top-$K$ truncation | Candidate count and limit |
| Graph node limit exceeded | Node count before graph return | Legacy planner | Limit reason code |
| Missing/low-confidence risk estimate | Estimate gate | Original-context fallback | Confidence and provenance |
| Transformation above risk limit | Feasibility gate | Reject transformed path | Risk upper bound and reason code |
| Span hash mismatch | Constant-time SHA-256 check | Do not restore; full retry/escalation | Integrity failure category only |
| Selective context still unsafe | Residual-risk recheck | Full retry/escalation | Risk rejection reason |
| Selective context not cheaper | Composed token dominance | Full retry | Dominance reason |
| Remaining cost/latency insufficient | Existing global ledger | Stop, fail, or review | Existing budget trace |
| Mandatory verification failure | Existing verifier chain | Bounded recovery/escalation | Evaluator names and scores |
| High-risk exhaustion | Existing policy | `REVIEW_REQUIRED` | Existing review trace |
| Candidate mode on unapproved traffic | Mode/traffic gate | Downgrade to shadow | Informational-only reason |
| Active mode configured | Settings validation | Fail startup/config construction | Promotion-gate error |
| Learned artifact stale/shifted | Calibration boundary | Deterministic estimate | Drift/calibration reason |
| Optional adapter unavailable | Existing plugin registry | Built-in fallback | Adapter status/reason |
| Cross-tenant reference request | Existing reference store | Return no content/existence detail | Scoped rejection only |

## Residual risks

- Regex extraction is deterministic but incomplete and not a semantic ground truth.
- Conservative bounds are not statistically calibrated on an independent natural-omission holdout.
- Synchronous transports do not provide end-to-end client-disconnect cancellation to the planner.
- Forward-looking planning economics use configured estimates and compatibility floats; they are not invoice values.
- Request-local selective restoration does not prove multi-region reference availability.
- The current synthetic corpus cannot establish domain, language, model, or customer generalization.
