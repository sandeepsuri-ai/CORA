# VAEG Ablations

Only ablations that isolate the approved N2+N3 mechanism are meaningful.

| Ablation | Mechanism removed | Expected diagnostic | Status |
|---|---|---|---|
| Legacy planner | Protected-span risk and selective-restoration planning | Primary product baseline | End-to-end arm |
| Shadow planner | Authority to change execution | Detects side effects and decision disagreement | End-to-end arm |
| No restoration | Recovery action | Measures unresolved injected information risk | Mechanics artifact |
| Full-context retry | Span selectivity | Strongest restoration baseline | Mechanics artifact |
| Direct escalation | Context repair | Tests whether a stronger model can compensate for missing evidence | Mechanics artifact |
| Selective restoration | N3 selective action | Measures token/risk effect | Mechanics artifact |
| Selective restoration then escalation | N3 plus fallback | Measures compounded cost | Mechanics artifact |
| Without protected-span risk | N2 hard gate | Approximated by legacy; a separate production arm would duplicate existing planning | Baseline crosswalk only |
| Global threshold | Per-request risk policy | Current fixtures use the request default; no independent variation exists | Blocked pending preregistered diverse risk labels |
| Without verifier-cost accounting | Accounting integrity | Meaningless/unsafe because it knowingly violates the objective | Negative invariant test only |
| Without escalation-cost accounting | Accounting integrity | Meaningless/unsafe because it knowingly violates the objective | Negative invariant test only |
| Learned uncertainty | Deterministic estimator | Not applicable; data is insufficient and learned policy is not execution-authoritative | Excluded |
| Fixed versus adaptive graph | Graph adaptation | Not specific to approved contribution and broad graph planning is known | Excluded |

## Interpretation rule

Ablations that deliberately omit accounting or hard constraints are used only to prove that the system rejects invalid evidence. They are not presented as competitive systems and cannot support a savings claim.
