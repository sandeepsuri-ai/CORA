# VAEG Experimental Results

**Evidence date:** 2026-09-19  
**Artifact:** `backend/data/evidence/vaeg-end-to-end-v1.json`  
**Evidence type:** simulated demo data

## Conclusion

**NO TECHNICAL ADVANTAGE DEMONSTRATED.**

The paired 18-fixture experiment did not exercise the narrowed N2+N3 mechanism. Legacy, shadow, and candidate produced identical end-task outcomes and complete costs. This is a valid negative result, not evidence of equivalence on broader workloads.

## Results

| Metric | Legacy | Shadow | Candidate |
| --- | ---: | ---: | ---: |
| Verified successes | 13/18 | 13/18 | 13/18 |
| Verified-success rate | 72.22% | 72.22% | 72.22% |
| 95% Wilson interval | [49.13%, 87.50%] | [49.13%, 87.50%] | [49.13%, 87.50%] |
| Total cost | $0.00412535 | $0.00412535 | $0.00412535 |
| Cost per verified success | $0.00031733 | $0.00031733 | $0.00031733 |
| Average quality | 0.900611 | 0.900611 | 0.900611 |
| p95 simulated latency | 1050 ms | 1050 ms | 1050 ms |
| Hard-constraint violations | 0 | 0 | 0 |

Every cost, token, quality, and end-to-end latency value in this table is simulated demo data.

## Paired Analysis

- Complete cost-per-verified-success improvement: 0% against the preregistered 5% minimum.
- Verified-success delta: 0.
- Average and maximum quality regression: 0.
- Decision differences: 0/18.
- Natural critical-span omissions: 0/18.
- Mean candidate regret: $0.00000000 in simulated demo data.
- Paired 2,000-sample bootstrap interval for cost delta: [0, 0]. It does not exclude zero.
- Measured-local planner timing over 360 samples: p50 0.4292 ms, p95 1.0243 ms, maximum 1.7074 ms; no fallbacks or truncations. The 25 ms overhead gate passed.

## Gate Decision

Safety, quality non-regression, verified-success noninferiority, and planner-overhead gates passed. Cost improvement, confidence-interval, and mechanism-exercise gates failed. `promotion_eligible` is therefore `false`.

VAEG remains disabled by default. `active` mode remains unavailable, and candidate execution remains restricted to mock or fixture traffic. The stable Judge Mode remains on legacy behavior.

## Interpretation

The implementation establishes bounded mechanics and a falsifiable evaluation path. It does not establish end-task savings, quality improvement, natural-omission recovery, generalization, research novelty, patentability, or production benefit. A new claim requires an independently sourced natural-omission holdout, at least one genuine candidate/legacy decision difference, and all frozen gates passing without fixture or threshold changes after inspection.
