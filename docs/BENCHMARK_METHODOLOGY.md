# Benchmark Methodology

## Question

The benchmark asks whether a CORA execution policy reduces configured mock cost per verified successful task without crossing quality-regression gates. It does not estimate live-provider savings.

## Frozen dataset

- Dataset: `cora-superset-v1`
- Version: 1.1.0
- Split: fixed evaluation split
- Fixtures: 18
- Frozen: 2026-09-18
- Coverage includes beneficial, neutral, bypass, information-risk, failure, and recovery cases.

The experimental routing study is separate. It contains 16 unique fixtures and 32 paired observations split 10/3/3 across train, validation, and holdout. It is too small for production promotion.

## Arms

Each completed arm uses the same frozen fixture IDs and verifier configuration:

1. Large original: unoptimized context and the configured large model.
2. Large compressed: built-in compression and the same large model.
3. CORA original: adaptive routing with original context.
4. Full CORA: built-in compression, adaptive routing, and verification.
5. Cache only: built-in cache with routed misses.

The optional-adapter arm is recorded as not run because no optional adapter result was configured. No absent adapter is silently treated as a successful arm.

## Execution and accounting

- Mock-provider behavior is deterministic for a fixture/configuration pair.
- Tokenization and optimizer execution run locally.
- Verification uses the configured deterministic evaluator chain and original evidence.
- Total tokens, cost, and latency include failed attempts, retries, recovery, and escalation.
- Cost per verified success is total configured mock cost divided by verified successes.
- Confidence intervals use a deterministic 2,000-sample fixture bootstrap for cost per verified success and Wilson intervals for success rates.
- Four curated cases expose actual built-in optimizer execution for JSON, logs, RAG text, and conversation text. Their provider cost and quality outcomes remain simulated demo data.

## Claim gate

An aggregate full-CORA savings claim is allowed only when verified success is retained and both quality conditions pass:

```text
average quality regression <= 2%
maximum per-fixture quality regression <= 2%
```

For the full-system arm, large-original quality is the preregistered reference. A completed cheaper candidate that falls below the reference minus 2% is retained as a rejected attempt and followed by a large-tier fallback using the same accepted context. Candidate and fallback tokens, cost, latency, verification, and recovery remain in the totals. Compression acceptance and route-quality fallback are reported separately.

The current artifact invokes this guard on five fixtures. Their initial `mock-small` candidates were 6% below the large-original reference; compression-only quality loss was zero. After the five paid fallbacks, observed average and maximum per-fixture regression are both 0%, so the simulated full-system claim is eligible.

## Provenance and exclusions

Every mock cost, token, latency, quality, and savings value is labeled **simulated demo data**. The study contains:

- No live provider calls.
- No provider invoice reconciliation.
- No human annotators or human quality ratings.
- No production PostgreSQL performance measurements.
- No VS Code Copilot host-model usage in provider cost or savings calculations.

Local optimizer token changes are execution measurements; they do not turn mock downstream outcomes into live evidence.

## Reproduction

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_superset_benchmark_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_routing_policy_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_context_evidence --check
```

The commands verify current output against the committed artifacts instead of rewriting results. See [Benchmark Results](BENCHMARK_RESULTS.md) for the reported values.