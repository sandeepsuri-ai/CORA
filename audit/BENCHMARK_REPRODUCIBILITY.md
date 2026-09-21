# CORA Benchmark Reproducibility

## Verdict

**PASS for deterministic simulated-demo reproducibility. FAIL as live customer ROI evidence.**

## Frozen Inputs

- Dataset: `backend/data/benchmarks/cora-superset-v1.json`
- Dataset version: 1.0.0
- Frozen at: 2026-09-18T00:00:00Z
- Dataset SHA-256 asserted by test: `d2dab3a4cbef16c1daf1f262ff986f95cffd03931a132e387d2dc2fbcf47ebda`
- Dataset seed: 20260918; fixed fixture assignment; 17 total fixtures, 4 development and 13 evaluation.
- Provenance says synthetic authored fixtures, deterministic expected answers, and host-model usage excluded.

## Independent Audit Run

The audit invoked `tests/test_superset_benchmark.py::_run_frozen_evaluation` twice against separate temporary SQLite databases. The complete returned objects were identical.

- Result SHA-256: `ca49d8b37ded8172ad1811fdeca6a8575063b310a519a0dee2384e4f488cea82`
- Arm-items: 65 (13 fixtures x 5 executed arms)
- Unfavorable cases: 10
- Disclosed loss cases: 8
- Metric source: `simulated_demo` for every executed arm

| Arm | Passed | Success | Average quality | Estimated cost | Tokens | Average latency |
|---|---:|---:|---:|---:|---:|---:|
| large_original | 8/13 | 61.54% | 0.9226 | $0.00359800 | 944 | 650 ms |
| large_compressed | 8/13 | 61.54% | 0.9226 | $0.00359800 | 944 | 650 ms |
| cora_original | 8/13 | 61.54% | 0.9180 | $0.00356905 | 1,738 | 740 ms |
| full_cora | 8/13 | 61.54% | 0.9180 | $0.00356905 | 1,738 | 740 ms |
| cache_only | 8/13 | 61.54% | 0.9180 | $0.00512665 | 2,389 | 1,063.85 ms |

The simulated estimated cost reduction from large-original to full-CORA is approximately 0.8%, with identical success and slightly lower average simulated quality. Compression produced no token, cost, quality, or outcome improvement in this run. Cache-only includes warmup/setup cost and is more expensive.

## Methodology Checks

- Equivalent fixture IDs/verifiers are declared for all comparable arms.
- Cache setup cost is included.
- Failed request cost is reported and nonzero.
- Wilson 95% success intervals are reported (0.3552 to 0.8229 for 8/13).
- Unfavorable tags include no-benefit, quality degradation, cache rejection, failed routing, negative savings, exact quote, numerical completeness, rare logs, contradictory RAG, and citation RAG.
- Adapter arm is correctly marked not run rather than assigned invented metrics.

## Limitations

- Mock outcomes, latency, quality, token use, and prices are simulated demo data.
- Quality is deterministic verifier/fixture behavior, not independent human or live-model judgment.
- The benchmark does not establish broad statistical power; 13 evaluation cases produce wide confidence intervals.
- No live provider run, paid call, independently generated invoice, or customer workload was available.
- No LLMLingua/LiteLLM/TruLens/Headroom adapter arm was executed.
- Compression equality indicates no demonstrated compression benefit on this executed set.
- The separate 50-request load smoke failed its p95 target and must not be conflated with benchmark latency.

## Savings Decision

CORA may state only that the current frozen simulation is reproducible and shows a small modeled cost difference with disclosed losses. It must not claim validated provider savings, customer ROI, Headroom superiority, production latency improvement, or authoritative billing savings.