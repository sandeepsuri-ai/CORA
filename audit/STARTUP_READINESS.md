# CORA Startup And Customer-Pilot Readiness

## Score

**41/100 - not ready for a customer pilot.**

## Assessment

| Dimension | Score | Evidence |
|---|---:|---|
| Deployment readiness | 3/10 | Images build and backend is ready, but production health, SLO, backup, and Azure topology fail. |
| Onboarding/time to first request | 7/10 | Compose demo works and UI is usable; Python SDK requires install, MCP production auth is absent, and frontend health is misleading. |
| Pricing/metering readiness | 3/10 | All attempts are estimated and visible, but money uses float and no authoritative invoice/customer contract exists. |
| Measurable customer ROI | 3/10 | Reproducible simulation shows only ~0.8% modeled difference and no compression gain; no live workload evidence. |
| Auditability | 5/10 | Rich traces and scoped audit events exist; audit records are not tamper-resistant and repository has no baseline commit. |
| Enterprise security | 4/10 | Strong crypto/scope tests and RBAC exist; TLS, retention deletion, authenticated MCP, scans, and Azure controls are incomplete. |
| Operational burden | 4/10 | Single service core is understandable, but backup, restore, health, alerts, queues, and keys need operator work. |
| Vendor lock-in | 7/10 | Provider-neutral contracts and OpenAI/MCP surfaces are strengths; production storage/KMS adapters are local-only. |
| Legal/license exposure | 5/10 | Optional projects are isolated and not installed, but no current SBOM/license scan or legal approval artifact exists. |
| Differentiation | 7/10 | Verified-task expected-cost routing, recovery, governance, and evidence attribution are coherent; adapter breadth is not integrated and learned routing is not yet a trained model. |

## Customer Value Evidence

The product demonstrates request analysis, model candidate routing, deterministic verification, escalation, traces, and complete estimated attempt accounting in mock mode. The current frozen benchmark does not show material compression benefit and provides no authoritative provider savings. The strongest differentiator is therefore the control/governance loop, not a validated cost-reduction percentage.

## Competitive Position

- **Versus generic gateways/LiteLLM:** stronger verification, recovery, expected-path accounting, and policy evidence; much weaker provider breadth and production operations because LiteLLM is not wired.
- **Versus LLMLingua/Headroom:** broader governance and routing objective; no executed external compressor comparison and no demonstrated compression gain in the current superset run.
- **Versus Semantic Router:** broader economic and safety policy; Semantic Router adapter is not integrated.
- **Versus observability tools:** richer local decision semantics; no production OTLP export path or mature alerting.

## Pilot Preconditions

1. Close all P0 findings: decimal money, tamper-evident audit, retention deletion/legal hold, PostgreSQL TLS.
2. Fix production health, backup/restore, p95 SLO, and Azure topology.
3. Add authenticated MCP and stable full Playwright execution.
4. Integrate only the Phase B adapters required by the design partner and execute their failure/egress tests.
5. Run a preregistered customer workload with live providers and provider invoices; publish losses and confidence intervals.
6. Complete security/SBOM/license scans and an external threat review.

## Recommended Commercial Scope

Continue local hackathon demonstrations and design-partner discovery without customer-sensitive data or savings commitments. Do not offer production SLA, authoritative billing, automated learned routing, or compliance claims until the preconditions pass an independent re-audit.