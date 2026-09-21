# Benchmark Evidence

## Source

- Artifact: `backend/data/evidence/cora-superset-evaluation-v1.json`
- Dataset: `cora-superset-v1` version 1.1.0
- Evaluation fixtures: 18
- Evidence type: **simulated demo data**
- Primary metric: cost per verified success
- Freshness: superset, context, and routing checks pass

## Root Cause

Five summarization fixtures used an accepted compressed context whose compression-only quality matched large original. Full CORA then selected `mock-small`, which scored 0.9267 and passed the task threshold but missed the preregistered relative-quality floor of 0.9667. The 6% gap was routing quality, not removed context, escalation penalty, evaluator instability, malformed fixtures, or aggregation error.

Affected fixtures:

1. `sup-eval-positive-compression`
2. `sup-eval-redundant-json`
3. `sup-eval-redundant-log`
4. `sup-eval-redundant-tool`
5. `sup-eval-redundant-conversation`

## Containment

The benchmark full-system policy now:

1. Uses large-original quality as the preregistered reference.
2. Retains and charges the completed candidate.
3. Rejects a candidate below the reference minus 2% for claim purposes.
4. Executes a large-tier fallback on the same prepared context.
5. Charges candidate, fallback, verification, recovery, tokens, and latency.
6. Keeps compression acceptance independent from route-quality fallback.

No fixture, threshold, label, evaluator score, or unfavorable case was removed or weakened.

## Final Metrics

| Measure | Large original | Large compressed | Full CORA |
|---|---:|---:|---:|
| Verified successes | 13/18 | 13/18 | 13/18 |
| Average quality | 0.9411 | 0.9411 | 0.9411 |
| Total cost | $0.01467200 | $0.01024200 | $0.01074335 |
| Cost / verified success | $0.00112862 | $0.00078785 | $0.00082641 |
| Total tokens | 3,325 | 2,361 | 4,567 |
| Context tokens saved | 0 | 518 | 518 |

Quality guard:

- Candidate cost: $0.00406735
- Fallback cost: $0.00667600
- Fallback count: 5
- Observed average regression: 0%
- Observed maximum fixture regression: 0%
- Remaining disclosed loss cases: 9
- Refused compression cases: 13
- Raw artifact claim field: `0.2678`
- Claimable simulated full-system reduction: **26.78%**
- 95% deterministic fixture-bootstrap interval for full-CORA cost per verified success: $0.00041140-$0.00144520

The 13 context-optimization refusals are:

- `sup-eval-no-benefit`
- `sup-eval-quality-exact-quote`
- `sup-eval-cache-rejection`
- `sup-eval-failed-routing`
- `sup-eval-negative-savings`
- `sup-eval-tool-call`
- `sup-eval-ad-quality`
- `sup-eval-policy`
- `sup-eval-record-complete`
- `sup-eval-rare-error`
- `sup-eval-rag-contradictory`
- `sup-eval-rag-citation`
- `sup-eval-positive-compression`

## Claim Wording

Approved:

> 26.78% modeled reduction in cost per verified success on the frozen simulated benchmark after five quality-guard fallbacks.

Not approved:

> CORA cuts every AI bill by 26.78%.

There were no live provider calls, invoices, customer workloads, human ratings, or VS Code Copilot host-model costs in this benchmark.