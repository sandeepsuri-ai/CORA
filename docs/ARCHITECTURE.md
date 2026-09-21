# Architecture

## Purpose

CORA is a provider-neutral inference control plane. For each request it profiles the task, applies governance constraints, evaluates context variants, selects a model/provider plan, verifies the response against original evidence, performs bounded recovery or escalation, and records complete attempt-level accounting.

```mermaid
flowchart LR
    A[HTTP, OpenAI, MCP, CLI, SDK] --> B[CoraEngine]
    B --> C[Profile and inspect]
    C --> D[Governance and candidate filtering]
    D --> E[Context and execution planning]
    E --> F[Provider or cache]
    F --> G[Deterministic verification]
    G -->|pass| H[Persist result and evidence]
    G -->|fail| I[Restore, retry, escalate, or review]
    I --> F
    B --> J[Plugin registry]
    J --> K[Built-ins and optional adapters]
    H --> L[SQLite demo or PostgreSQL production]
```

## Ownership boundaries

- FastAPI, OpenAI-compatible endpoints, MCP, CLI, and the Python and TypeScript SDKs translate transport contracts. Routing behavior belongs to `CoraEngine`.
- `CoraEngine` owns the request state machine and composes profiling, content inspection, planning, provider execution, verification, recovery, accounting, and persistence.
- Provider, optimizer, verifier, task-profiler, telemetry, and storage contracts remain provider-neutral.
- The React frontend displays API evidence; it does not recompute savings.

## Request lifecycle

1. Validate the request, tenant/project scope, and hard cost, latency, quality, provider, and tier constraints.
2. Profile task complexity and risk, then inspect context for optimization eligibility and information risk.
3. Generate original and eligible optimized context variants. Exact or risky content can bypass compression.
4. Filter and rank feasible execution plans using configured cost and pass-probability evidence. For persisted non-fixture traffic, exact-family route outcome memory can prune an economically dominated lower tier after repeated deterministic failures and a verified stronger-tier success.
5. Execute through cache or a provider. Every failed, retried, recovered, and escalated attempt remains in totals.
6. Verify against immutable original evidence. Recovery is bounded by the request budget and can restore context, adjust output/format, change model, or produce `REVIEW_REQUIRED`.
7. Persist run, attempt, verification, optimization, recovery, token, cost, and audit evidence.

### Route outcome memory

Phase 1 route outcome memory is a conservative exact-family optimization, separate from the experimental learned-routing artifact. It stores tenant/project-scoped hashes and attempt metadata, never raw prompt or context. The signature also binds the behavior version, so quality constraints, routing configuration, evaluator configuration, model registry, policy identity, expected answer, and other request behavior cannot share outcomes across incompatible policies.

A lower tier is considered for pruning only after at least three deterministic verification failures and only when a stronger eligible tier has a prior verified success. CORA combines the configured pass prior with observed outcomes using a prior strength of two, then skips the lower tier only when its posterior pass probability is no greater than the break-even probability `(candidate attempt cost + verification cost) / fallback cost`. Provider transport failures are excluded, every historical attempt remains accounted for, and current outcomes expire after 30 days. The trace records each memory-based skip and its evidence.

## Built-ins and plugins

Built-in deterministic optimization, routing, verification, caching, and telemetry work without third-party adapter packages. B1-B5 runtime integration exists for LLMLingua, LiteLLM, TruLens, Semantic Router, and OTLP export. The corresponding optional packages are absent from the default dependency set and every adapter defaults disabled. Missing packages produce capability/readiness information rather than becoming a core dependency.

The experimental learned-routing artifact is not a production control path. It contains only 16 fixtures and 32 observations, and its default canary allocation is 0%.

## Data and trust

- Local demo: SQLite telemetry and in-process/local services.
- Production posture: PostgreSQL with `sslmode=verify-full`, a configured CA file, API authentication, explicit hosts, and encrypted local reference objects.
- Monetary persistence: Python `Decimal` and SQL `Numeric(20, 8)` fields, quantized to eight decimal places.
- Audit integrity: per-tenant/project SHA-256 chains bind sequence, prior digest, event metadata, and canonical details. Pre-chain records are reported as `legacy-unverified`; they are not represented as cryptographically verified.
- Retention: a dry-run/apply lifecycle performs tenant/project-scoped hard deletion across run content, caches, route outcome metadata, references, replays, reviews, and assignments. Route outcomes also expire by TTL. Legal hold blocks deletion. Audit and financial evidence are preserved.

## Deployment topology

The local stack contains backend and frontend services. Production overlays add PostgreSQL 17, CA-verified database TLS, a non-root/read-only application posture, dropped capabilities, encrypted object storage, required API auth, and signed webhook delivery. The frontend proxies API traffic to the backend.

The clean production drill reached healthy frontend and backend services and completed backup/restore at migration 0012. A separate PostgreSQL-backed 50-request, concurrency-5 smoke passed the 500 ms gate at 472.8 ms p95 with 0 errors. This proves the exercised local configuration, not high availability.

## Evidence boundary

All mock-mode cost, token, latency, and quality metrics are simulated demo data. VS Code Copilot host-model usage is outside CORA provider telemetry and is excluded from cost and savings claims. See [Benchmark Methodology](BENCHMARK_METHODOLOGY.md), [Benchmark Results](BENCHMARK_RESULTS.md), and [Known Limitations](KNOWN_LIMITATIONS.md).