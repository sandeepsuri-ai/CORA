# VAEG Experimental Protocol

**Frozen before new end-to-end execution:** 2026-09-19  
**Status:** Exploratory simulated-demo study; not independent novelty evidence

## Central question

On paired context-transforming workloads under identical hard constraints, does typed critical-span risk refusal plus verifier-directed selective restoration reduce complete cost per verified successful task versus the existing CORA planner with full-context recovery, without reducing verified success or violating quality/safety constraints?

## Evidence boundary

- Dataset: frozen `cora-superset-v1` 1.1.0 evaluation split, 18 fixtures.
- Provider: deterministic mock only.
- No live calls, invoices, human ratings, or customer data.
- The corpus and extraction rules were developed in the same repository; results are exploratory and cannot establish independent generalization.
- Every numeric mock cost, quality, latency, token, and savings value is simulated demo data.

## Paired arms

1. `legacy`: existing planner and recovery behavior.
2. `shadow`: VAEG proposes a plan but legacy executes.
3. `candidate`: bounded VAEG executes for mock fixture traffic.

The existing five-policy mechanics artifact remains the restoration ablation:

1. no restoration;
2. full-context retry;
3. selective restoration;
4. direct escalation;
5. selective restoration followed by escalation.

No unrelated routing-order arm is presented as evidence for N2+N3.

## Frozen configuration

- Optimization mode: balanced for every arm.
- Same fixture prompt, original context, expected answer, allowed tiers, quality threshold, and max attempts.
- Static `PASS_MODEL`; isolated database/engine per arm to prevent historical-outcome contamination.
- Mock provider outcome remains fixture/model hash based.
- VAEG bounds: 512 protected spans, 64 candidate plans, 512 graph nodes, 25 ms planner timeout.
- Bootstrap seed: `20260919`.
- Bootstrap samples: 2,000.
- Quality reference: paired legacy fixture result.

## Metrics

Per arm and paired fixture:

- task/verified success;
- quality and worst paired quality regression;
- hard-constraint violations;
- complete cost and cost per verified success;
- input/output tokens;
- failed/retry/fallback/restoration attempt cost;
- restoration actions and estimated restored tokens;
- escalation and refusal rate;
- average/p50/p95 end-to-end simulated latency;
- measured-local planner overhead p50/p95;
- graph node and candidate count;
- VAEG/legacy decision disagreement;
- prediction error when an observed binary success is available;
- calibration metrics only when a genuine calibrated estimate is used;
- regret against the cheapest observed verified arm for the same fixture.

## Practical-significance and safety gates

These gates were fixed before executing the new end-to-end artifact:

- candidate complete cost per verified success at least 5% lower than legacy;
- candidate verified-success count not lower than legacy;
- average and maximum paired quality regression no more than 2%;
- zero tenant, integrity, safety, policy, budget, context-window, or evidence violations;
- p95 measured-local planner overhead no more than 25 ms;
- every failed, restored, retried, and escalated call charged;
- 95% paired bootstrap interval reported for cost-per-verified-success delta;
- no aggregate advantage claim if the confidence interval crosses zero;
- no promotion if candidate decisions do not differ from legacy on at least one applicable fixture, because no causal technical effect was exercised.

## Failure interpretation

- If candidate is worse or equivalent, retain VAEG as experimental product differentiation or reject the execution mode.
- If natural compression produces no omitted critical spans, the experiment cannot validate N3 even if overall cost improves.
- If the current corpus is underpowered, report uncertainty; do not relax gates or add favorable fixtures after inspection.
- Active mode remains unavailable regardless of exploratory outcome because independent natural-omission and live/human evidence are absent.

## Statistical analysis

- Pair rows by fixture ID.
- Use deterministic 2,000-sample paired fixture bootstrap for mean cost-per-success and cost delta.
- Use Wilson intervals for success proportions.
- Report paired quality deltas and maximum regression directly.
- Report sample size prominently; no asymptotic significance language for 18 fixtures.
