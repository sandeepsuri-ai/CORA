# VAEG Experimental Results

**Evidence date:** 2026-09-19  
**Artifact:** `backend/data/evidence/vaeg-restoration-mechanics-v1.json`  
**Artifact SHA-256 field:** `b3edb71a1e39ffc7e066b4f77cf61710998c990ee2421700e5a4053709ac8e9f`

## Evidence boundary

This is a deterministic fault-injection and restoration-mechanics study over the 18 frozen evaluation fixtures in `cora-superset-v1` version 1.1.0. It removes one highest-priority protected span from each fixture and evaluates five recovery policies.

No live provider calls, invoice reconciliation, human ratings, or end-task quality measurements were performed. Cost and latency are **simulated demo data** derived from configured model metadata. VS Code Copilot host-model usage is excluded. The artifact is not eligible for a savings, superiority, novelty, patentability, or production claim.

## Results

| Policy | Mean policy input tokens | Mean restored tokens | Mean loss-risk upper bound | Total incremental input cost | Total incremental latency |
|---|---:|---:|---:|---:|---:|
| No restoration | 72.1667 | 0 | 0.384590 | $0 | 0 ms |
| Full-context retry | 79.8333 | 79.8333 | 0.055540 | $0.00057480 | 5,040 ms |
| Selective restoration | 82.2778 | 10.3889 | 0.055540 | $0.00059240 | 5,040 ms |
| Direct escalation | 72.1667 | 0 | 0.384590 | $0.00259800 | 11,700 ms |
| Selective restoration then escalation | 82.2778 | 10.3889 | 0.055540 | $0.00355440 | 16,740 ms |

All values in this table are simulated demo data except deterministic span detection and local token estimation.

## Interpretation

The mechanism behaves as intended in the injected cases:

- selective restoration restores substantially fewer source tokens than full retry: 10.3889 versus 79.8333 on average;
- both selective and full restoration reduce the mean conservative loss-risk upper bound from 0.384590 to 0.055540;
- direct escalation does not repair the intentionally omitted evidence and retains the higher risk estimate;
- all unfavorable cases remain in the 90 item rows.

The study also exposes an unfavorable result: the composed selective-retry input is slightly larger than the full original context on average, 82.2778 versus 79.8333 tokens. For these short fixtures, the restoration delimiter and duplicated context outweigh the source-token reduction, producing a slightly higher simulated input cost. VAEG therefore must include a deterministic dominance check and skip selective restoration when its fully composed retry input is not smaller or does not offer an independently estimated quality benefit.

## What is validated

- deterministic extraction of typed protected spans;
- stable opaque span identities scoped by request/tenant/project inputs;
- SHA-256 integrity checks before restoration;
- conservative information-loss upper bounds with provenance;
- hard risk and evidence-confidence constraints in path feasibility;
- explicit selective-restoration nodes and retry edges in an acyclic graph;
- disabled-by-default engine integration;
- verifier-directed same-model retry with `selective_restored` context;
- complete realized attempt accounting through the existing engine ledger;
- shadow/canary/kill-switch calibration boundaries;
- reproducible five-policy artifact generation.

## What is not validated

- that selective restoration improves end-task quality;
- that the risk estimate is statistically calibrated;
- that the extractor generalizes beyond the authored fixture domains;
- that learned planning improves over deterministic planning;
- live-provider savings, latency, or invoice accuracy;
- production-scale concurrency, multi-region restoration, or human-review operations;
- research or legal novelty.

## Research conclusion

The VAEG subsystem is technically differentiated at the implementation level by its explicit protected-span risk constraint and priced selective-restoration action, but the central research hypothesis remains **unresolved**. The mechanics pass deterministic tests; the current fault-injection artifact does not establish a quality-adjusted benefit and reveals cases where selective restoration is dominated by full retry.

The next valid experiment requires a preregistered holdout with natural compression omissions, end-task verification, calibrated risk labels, and the same five policies. Until then, VAEG remains disabled by default and learned planning remains experimental.

## Reproduction

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_vaeg_evidence --check
.\.venv\Scripts\python.exe -m pytest `
  tests/test_vaeg_protected_spans.py `
  tests/test_vaeg_graph.py `
  tests/test_vaeg_calibration.py `
  tests/test_vaeg_evidence.py `
  tests/test_recovery.py `
  tests/test_joint_planning.py -q
```