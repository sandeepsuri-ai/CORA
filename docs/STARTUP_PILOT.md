# Startup Pilot

## Ideal customer profile

An AI platform or engineering team that:

- Operates repeated, mixed-difficulty LLM workflows across at least two model tiers or deployments.
- Can provide permissioned shadow traffic and task-specific verification rules.
- Tracks provider usage and accepts a pre-registered quality gate.
- Needs provider-neutral policy, auditability, retention, or private deployment.
- Has an accountable technical and domain owner for pilot decisions.

This is an ICP hypothesis, not validated market demand.

## First use case

Start with repetitive support or operations workflows that mix structured classification/extraction with harder grounded summarization or reasoning. Run CORA in shadow mode beside the customer's existing route. Do not serve CORA outputs until live provider usage, quality, and safety gates pass.

## Pilot journey

1. **Qualify:** Inventory providers, model tiers, workload volume, data classes, current routing, verification rules, and decision owners.
2. **Baseline:** Freeze a representative evaluation set and measure the current route's provider-reported usage, wall-clock latency, verified success, retries, and failures.
3. **Integrate:** Deploy local/private or customer-cloud CORA, configure API/OIDC auth, retention, TLS, allowlists, and optional adapters after review.
4. **Shadow:** Replay permissioned traffic without changing user responses. Include every failed, retried, recovered, and escalated attempt in totals.
5. **Review:** Compare paired outcomes, worst-case regressions, security/privacy events, and operator burden. Obtain independent domain review.
6. **Canary:** If all gates pass, enable a small operator-controlled allocation with an immediate fallback to the deterministic route.
7. **Decide:** Expand, revise, or stop using the pre-registered acceptance criteria. Do not retroactively tune the holdout.

## ROI model

Use customer evidence only. No market or savings value is assumed.

```text
baseline_verified_unit_cost = baseline_total_provider_cost / baseline_verified_successes
cora_verified_unit_cost = cora_total_provider_cost / cora_verified_successes
monthly_provider_savings = monthly_verified_tasks *
  (baseline_verified_unit_cost - cora_verified_unit_cost)
monthly_net_value = monthly_provider_savings
  - cora_subscription_fee
  - incremental_infrastructure_cost
  - incremental_operations_and_review_cost
roi_percent = 100 * monthly_net_value /
  (cora_subscription_fee + incremental_infrastructure_cost + incremental_operations_and_review_cost)
```

Report no ROI when a denominator is zero, verified success degrades outside policy, invoice reconciliation is unavailable, or the customer-workload claim gate fails. The current 26.78% value is frozen simulated benchmark evidence, not a pilot ROI input. VS Code Copilot host-model usage is outside CORA provider telemetry and must not be included in provider savings.

## Deployment options

- **Local evaluation:** SQLite mock/demo stack for workflow review only.
- **Customer-managed private deployment:** Production-posture containers with PostgreSQL `verify-full` TLS, API/OIDC auth, encrypted references, and customer-managed secrets.
- **Customer-cloud deployment:** Same controls adapted to the customer's approved container, database, identity, key-management, logging, and network services.
- **Managed service:** Future option only after multi-tenant isolation, operational SLOs, incident response, billing reconciliation, and legal/security approval.

## Pricing hypothesis

**Hypothesis, not a current offer:** a fixed platform subscription plus a usage band based on verified tasks, with a paid implementation/evaluation package for private deployments. Avoid pricing as a percentage of estimated savings until live invoices and independent quality evidence make savings auditable. Test willingness to pay during design-partner discovery; no price point is asserted here.

## Privacy posture

- Default pilots to `metadata_only`; enable content retention only for an approved purpose.
- Define tenant/project scope, retention duration, legal hold, deletion, export, and reviewer access before traffic begins.
- Use customer-managed TLS certificates, secrets, identity, and encryption keys in private/customer-cloud deployments.
- Treat `pii_redacted` as bounded pattern redaction, not guaranteed de-identification.
- Review every optional adapter for data egress, telemetry, package/model downloads, license, and kill-switch behavior.

## Risks and mitigations

| Risk | Pilot mitigation |
|---|---|
| Quality loss from routing or compression | Paired holdout, original-evidence verification, worst-fixture gate, restore-first recovery |
| Misleading economics | Provider usage plus invoice reconciliation; all attempts included; host model excluded |
| Sensitive-data exposure | Private deployment, metadata-only default, allowlists, encrypted references, deletion drill |
| Sparse routing evidence | Shadow only; 0% learned-routing default; explicit promotion and rollback |
| Operational latency | Treat the final uncached p95 987.16 ms result as a failed 500 ms gate; profile and revalidate before canary |
| Optional-adapter supply chain | Pin/review separately; keep default disabled; test fallback |
| Unsupported compliance inference | Customer legal/security review; no certification claim |

## Roadmap

### Pilot entry

- Passing uncached PostgreSQL SLO, sustained load, failover, and capacity evidence.
- Complete security toolchain/SBOM/container scan and threat-model review.
- Live provider usage capture and independent quality rubric.
- Repeated backup/restore and deletion/legal-hold drills.

### Shadow proof

- Paired customer workload with frozen holdout.
- Provider invoice reconciliation.
- Independent human/domain review and error taxonomy.
- Alerting, runbook, and operator rollback exercise.

### Canary and expansion

- Explicit policy promotion record and kill switch.
- Drift, cost, quality, latency, and review-rate monitoring.
- Key rotation and incident-response exercise.
- Broader workload evidence before adding tenants or providers.

Current mock benchmark values are simulated demo data, not pilot ROI evidence. See [Release Readiness](RELEASE_READINESS.md).