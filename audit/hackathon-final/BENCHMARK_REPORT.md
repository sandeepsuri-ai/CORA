# CORA Hackathon Benchmark Report

## Evidence Classification

All values below are **simulated demo data** produced by deterministic mock execution and actual local optimizer/tokenizer code. There were zero live provider calls, zero human annotators, and no authoritative provider invoice. VS Code Copilot host-model use is excluded.

## Before And After

| Metric | Prior audit | Final artifact |
|---|---:|---:|
| Frozen evaluation fixtures | 13 | 18 |
| Large-original cost / verified success | $0.00112862 | $0.00112862 |
| Large-compressed cost / verified success | No demonstrated gain | **$0.00078785** |
| Compression-only modeled reduction | 0% | **30.19%** |
| Large-original tokens | 3,325 | 3,325 |
| Large-compressed tokens | 3,325 | **2,361** |
| Compression token reduction | 0% | **28.99%** |
| Compression-only average quality | baseline | unchanged |
| Full-CORA cost / verified success | approximately 0.8% modeled gain in prior artifact | **$0.00031287 raw simulated value** |
| Aggregate savings claim | weak result | **Suppressed** |

## Why The New Compression Evidence Is Defensible

The benchmark runner uses canonical built-in optimizer output and measures actual tokenizer/provider-input changes. It does not apply fixture-specific cost discounts. The frozen corpus adds realistic repeated JSON, logs, RAG text, tool output, and conversation context while retaining no-benefit, exact-quote, numerical-completeness, contradictory-RAG, rare-error, cache-rejection, and failed-routing cases.

Four curated scenarios show actual optimization changes. The strongest visible case is `sup-eval-redundant-json`: 459 to 288 context tokens using reversible JSON table packing, with compression quality delta 0.0.

## Quality Gate

The preregistered maximum fixture regression is 2%. Full CORA's maximum fixture regression is 6%, caused by cheaper verified routing tiers rather than compression-only degradation. Therefore:

- raw full-CORA economics remain visible;
- `claimable_full_cora_vs_large_original_savings` is null;
- Judge Mode displays **Claim suppressed**;
- no aggregate quality-preserving full-CORA savings claim is made.

This is the correct responsible-AI outcome.

## Reproducibility

- Dataset: `cora-superset-v1` v1.1.0, frozen timestamp and fixed seeds.
- Artifact: `backend/data/evidence/cora-superset-evaluation-v1.json`.
- Generator: `python -m scripts.generate_superset_benchmark_evidence --check`.
- Dataset, routing, model, evaluator, fixture-ID, optimizer-version, artifact IDs, losses, CIs, and provenance are embedded.
- Freshness check passes.

## Learned Routing Evidence

`experimental-routing-calibration-v1.json` contains 32 deterministic observations over 16 fixtures with fixed train/validation/holdout partitions, calibration/ECE, deterministic baseline comparison, canary metadata, kill switch, and hard-constraint guard tests. It is explicitly experimental and not a trained production router.

## Claim Decision

CORA may claim: **“On this frozen simulated corpus, actual built-in compression reduced token volume by 28.99% and modeled cost per verified success by 30.19% without changing average quality.”**

CORA may not claim full-CORA aggregate savings, live provider ROI, customer savings, or market-wide compression performance.