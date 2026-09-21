# VAEG Algorithm

## Scope

VAEG implements the narrowed N2+N3 product/research mechanism approved by the novelty gate. Existing context optimization, joint execution planning, verification, fallback, and cost-per-verified-success ranking are reused infrastructure and are not claimed as new.

## Inputs

- Original request-local context.
- Existing `TaskProfile` and governed constraints.
- Existing optimizer result, if one changed the context.
- Existing model/provider registry and pass-probability model.
- VAEG operational mode and bounded-planning settings.

## Deterministic procedure

1. Extract at most `vaeg_max_protected_spans` typed spans from original context.
2. Bind each span to tenant/project/run/segment scope, byte offsets, category, and SHA-256.
3. Compare normalized protected content with the candidate transformed context.
4. Compute priority/confidence-weighted loss risk and a conservative upper bound.
5. Generate existing CORA execution plans.
6. Reject transformed paths above the request risk bound or below evidence confidence.
7. Bound candidate plans, build the typed execution graph, and reject timeout/cancellation/node overflow.
8. Rank complete feasible plans deterministically by cost per verified success, total cost, risk, original-context preference, provider, model, and plan ID.
9. On verifier-attributed missing evidence, select omitted spans by evaluator/category relevance, priority, and source order.
10. Verify every selected span hash, compose the selective retry, and recompute residual risk.
11. Execute selective retry only if risk/confidence pass and composed tokens are lower than full retry; otherwise restore full context or escalate.

## Operational modes

- `legacy`: execute only the existing planner.
- `shadow`: compute and record a bounded VAEG decision, then execute the legacy plan.
- `candidate`: execute VAEG only for mock/demo or explicitly fixture-scoped traffic.
- `active`: rejected in this release because no promotion artifact satisfies the gates.

`CORA_VAEG_ENABLED=true` remains a compatibility alias for candidate mode. `CORA_VAEG_MODE=legacy` remains the default.

## Complexity and bounds

If $C$ is context variants, $M$ models, $B$ output budgets, $E$ reasoning settings, and $V$ verifier strategies, attempt candidate generation is bounded by $O(CMBEV)$. Path length remains bounded by the existing global attempt limit, currently at most three.

Additional hard bounds:

- protected spans;
- candidate plans retained;
- graph nodes;
- wall-clock planner deadline;
- optional cancellation callback.

Bound or deadline failure raises a typed planning error and returns control to the legacy planner.

## Cost treatment

Existing CORA realized accounting is authoritative and includes every provider attempt, including failure, retry, restoration retry, and escalation. VAEG expected restoration cost uses reach probability, restored input tokens, and configured provider input price. Planning estimates remain API floats for compatibility and are labelled with provenance; production persisted money remains quantized `Decimal`/`Numeric(20,8)` in existing billing paths.

No VAEG result may claim savings from only the final successful call.

## Determinism

For identical request content, tenant/project/run scope, policies, model registry, estimator version, and seed:

- extraction ordering is stable;
- plan truncation is stable;
- graph/node/path identities are stable;
- tie-breaking is stable;
- canary buckets are stable;
- fallback reason codes are stable.
