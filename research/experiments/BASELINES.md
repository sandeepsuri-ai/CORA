# VAEG Baselines

## Required and applicable

| Requested baseline | Existing CORA equivalent | N2+N3 relevance | Execution decision |
|---|---|---|---|
| Large model only | Superset `large_original` | Quality/cost reference | Reuse frozen artifact |
| Small model only | Existing routing benchmark `small_only` | Weak-model boundary | Reuse existing evidence; not rerun for restoration claim |
| Compression only | Superset `large_compressed` | Separates transformation effect | Reuse frozen artifact |
| Routing only | Superset `cora_original` | Separates routing effect | Reuse frozen artifact |
| Fixed small-to-large cascade | Existing CORA/fixed route tests and routing evidence | Cascade prior-art control | Infrastructure only; not a new N2+N3 arm |
| Compression followed by routing | Superset `full_cora` | Current production-style composition | Reuse frozen artifact |
| Routing followed by compression | Not a valid current architecture order; model fit is evaluated for both context candidates inside planning | Not independently meaningful | Excluded with rationale |
| Independently optimized components | Existing legacy execution planner | Strongest relevant product baseline | Execute as `legacy` |
| Existing CORA planner | VAEG `legacy` mode | Primary paired baseline | Execute |
| Selected novelty planner | VAEG `candidate` mode | Experimental arm | Execute only on mock fixture traffic |

## Shadow control

`shadow` executes exactly the legacy plan while recording VAEG’s proposed decision. It detects unintended side effects and reports decision disagreement without changing response, cost, status, or provider calls.

## Restoration-policy controls

The five policies required by the novelty gate remain in `vaeg-restoration-mechanics-v1.json`. They are deterministic fault-injection mechanics, not end-task quality evidence.

## Strongest baseline rule

For promotion, candidate is compared against the cheaper verified result among relevant paired controls, with existing CORA legacy/full-context recovery as the minimum required comparator. A candidate cannot claim advantage by comparing only against direct large execution when legacy is cheaper.
