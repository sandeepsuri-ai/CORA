# Benchmark Results

Evidence date: 2026-09-18

## Evidence boundary

Every cost, token, latency, and quality result below is **simulated demo data** from deterministic mock-provider execution. There were no live provider calls, provider invoices, or human ratings. VS Code Copilot host-model usage is outside CORA provider telemetry and is excluded from every cost and savings comparison.

The frozen `cora-superset-v1` dataset version 1.1.0 contains 18 evaluation fixtures. All arms use the same fixture IDs and verifier configuration. Thirteen fixtures were verified successfully in both the large-original and full-CORA arms.

## Compression-only result

| Arm | Cost per verified success | Total tokens | Average quality | Verified successes |
|---|---:|---:|---:|---:|
| Large original | $0.00112862 | 3,325 | 0.9411 | 13/18 |
| Large compressed | $0.00078785 | 2,361 | 0.9411 | 13/18 |

All values in this table are simulated demo data. Compression-only reduced the configured mock cost per verified success and token total while average quality was unchanged. This is evidence for this frozen synthetic dataset, not a production savings claim.

## Full CORA result and claim gate

Before the quality guard, full CORA's candidate path cost **$0.00406735**. Five completed `mock-small` candidates were 6% below their large-original quality references even though compression-only quality loss was zero. CORA retained those attempts, rejected them for the full-system claim, and paid **$0.00667600** for five `mock-large` fallbacks.

After guardrails, full CORA cost **$0.01074335** in total, or **$0.00082641 per verified success**, versus **$0.01467200** and **$0.00112862** for large original. Both arms verified 13/18 fixtures. Average quality was 0.9411 in both arms, and observed average and maximum per-fixture regression were 0%.

The aggregate full-CORA claim is therefore **eligible: 26.78% modeled reduction in cost per verified success on this frozen simulated benchmark after five quality-guard fallbacks**. This is not a live-provider, invoice, or customer savings claim. Nine loss cases remain disclosed, and all rejected-candidate and fallback costs remain included.

## Curated optimizer evidence

Four curated cases record actual execution of built-in optimizers; their downstream model outcomes remain simulated demo data:

| Scenario | Optimizer method | Original context tokens | Optimized context tokens | Quality delta |
|---|---|---:|---:|---:|
| Redundant JSON | Reversible JSON table | 459 | 288 | 0.00 |
| Repeated logs | Consecutive log deduplication | 157 | 67 | 0.00 |
| Redundant RAG text | Exact paragraph deduplication | 156 | 52 | 0.00 |
| Redundant conversation | Exact paragraph deduplication | 107 | 81 | 0.00 |

Optimizer token measurements are local execution evidence. Cost and quality deltas are simulated demo data.

## Experimental routing evidence

The learned-routing artifact contains only 16 unique fixtures and 32 paired observations. It is an offline Laplace-smoothed calibration table with a 10/3/3 train/validation/holdout split. It is explicitly experimental, defaults to 0% canary allocation, and is not a trained or promoted production router. All its outcomes are simulated demo data.

## Reproduction

From the repository root:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_superset_benchmark_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_routing_policy_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_context_evidence --check
```

Source artifacts:

- `backend/data/evidence/cora-superset-evaluation-v1.json`
- `backend/data/evidence/experimental-routing-calibration-v1.json`

These artifacts are the quantitative source of truth for the submission.