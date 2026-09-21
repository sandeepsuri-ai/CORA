# Responsible AI

## Position

CORA is a control and evidence layer, not an authority on truth or safety. Its current evidence is a deterministic mock demonstration. There were no live provider calls, human raters, or production users in the reported evaluation.

## Design controls

- **Constrained selection:** Cost optimization cannot relax request or project quality, budget, latency, provider, or tier constraints.
- **Original-evidence verification:** Optimized context is checked against the original content rather than treated as its own ground truth.
- **Bounded recovery:** A failed check can restore original context, retry format/output policy, escalate model/provider, fail, or enter `REVIEW_REQUIRED`.
- **High-risk boundary:** Unverified high-risk work does not receive a successful answer or savings claim. The software can create review-required records, but no staffed human-review operation was exercised.
- **Evidence provenance:** Mock-mode cost, token, latency, and quality metrics are explicitly simulated demo data. Local optimizer measurements are distinguished from simulated provider outcomes.
- **Loss disclosure:** Benchmark reports retain unfavorable fixtures and suppress the aggregate savings claim when a quality gate fails.
- **Operator control:** Experimental routing defaults to 0% canary allocation and has a kill switch to the deterministic CORA strategy.

## Fairness and quality limits

The 18-fixture synthetic evaluation is not a demographic fairness study and cannot support claims across languages, domains, user groups, or live models. Deterministic verifiers check schemas, labels, exact values, grounding, lengths, and configured business rules; they are not independent semantic judges. Tier-based mock quality values are simulated demo data.

Before a customer pilot, evaluation should use customer-approved workloads, explicit prohibited and required outcomes, subgroup/error analysis where people may be affected, independent quality review, and a documented appeal or override path. High-impact decisions should remain outside autonomous deployment until domain owners approve validation and review procedures.

## Transparency

Operators should expose:

- Selected model/provider and context variant.
- Verification and recovery results.
- Metric provenance and whether a value is measured, provider-reported, estimated, or simulated.
- Failed and escalated attempts included in totals.
- Any suppressed claim and the failed gate.

VS Code Copilot host-model usage is outside CORA provider telemetry and is excluded from all savings claims.

## Data responsibility

Use `metadata_only` unless retained content is required. `pii_redacted` applies bounded pattern redaction and is not a complete de-identification system. Production posture supports encrypted reference objects, tenant/project scoping, hard-deletion lifecycle, and legal hold, but these controls do not establish regulatory certification.

## Pilot acceptance gates

1. Replace mock outcomes with live provider usage and wall-clock evidence.
2. Obtain independent domain/human quality review with a documented rubric.
3. Pass average and worst-fixture quality gates on representative customer data.
4. Repeat the passing local PostgreSQL latency/error SLO under sustained and failure-injection load.
5. Complete privacy, security, and legal review for the deployment and optional adapters.