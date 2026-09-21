# Novelty Claim Traceability

| Claim | Evidence | Allowed statement | Prohibited inference |
| --- | --- | --- | --- |
| Narrowed contribution | `research/vaeg/NOVELTY_GATE.md`; `planning/NOVELTY_IMPLEMENTATION_CONTRACT.md` | CORA implements typed critical-span risk constraints and verifier-directed selective restoration as a priced action. | Broad joint planning, routing, verification, restoration, or cost-per-success is novel. |
| Integrity and tenancy | Protected-span hash, scope, tamper, and cross-tenant tests | Restoration is integrity checked and scope constrained in tested paths. | Formal confidentiality, complete de-identification, or production security certification. |
| Bounded planning | Planner limit, timeout, cancellation, fallback tests; local timing run | Candidate generation is deterministically bounded and falls back to legacy on planning failure. | End-to-end production latency or availability is proven. |
| Selective restoration mechanics | Five-policy mechanics artifact and recovery tests | The restoration action is represented, priced, verified, and executable in controlled tests. | Natural workload benefit or end-task advantage is demonstrated. |
| Paired end-task result | `backend/data/evidence/vaeg-end-to-end-v1.json` | Candidate matched legacy on the authored 18-fixture simulated study. | Equivalence, superiority, generalization, customer ROI, or live savings. |
| Promotion decision | Frozen protocol gates and artifact `promotion_eligible=false` | No technical advantage was demonstrated; active promotion is denied. | The negative result disproves all narrower variants or external implementations. |
| Planner overhead | 360 measured-local samples, p95 1.0243 ms | Local deterministic planning passed the 25 ms engineering gate. | Provider or production request latency is below 25 ms. |
| Stable demo safety | Default legacy mode and 20-repeat Judge proof | The current Judge Mode remained on legacy behavior and passed repeated local validation. | Production readiness or live-provider correctness. |
| Legal novelty | Prior-art matrix and novelty gate | The implementation is a narrowed research hypothesis requiring specialist review. | Patentability, freedom to operate, inventorship, or legal novelty. |

All experiment economics and provider outcomes are simulated demo data. Detailed legal claim construction is intentionally deferred to qualified counsel.
