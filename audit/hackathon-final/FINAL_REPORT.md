# CORA Hackathon Final Report

**Final verdict:** **HACKATHON READY WITH LIMITATIONS**  
**Audit date:** 2026-09-18  
**Live local demo:** http://localhost:5173  
**Judge Mode:** http://localhost:5173/demo

## Scores

| Dimension | Previous | Final | Evidence-based change |
|---|---:|---:|---|
| Hackathon readiness | 82/100 | **95/100** | Four P0s closed; Judge Mode, compression evidence, plugins, trust UI, healthy deployment, restore, and five-viewport E2E added. |
| Production readiness | 34/100 | **72/100** | Decimal billing, audit chain, retention job, verify-full TLS, healthy Compose, PostgreSQL SLO, and backup/restore proven. No HA/chaos/full scans/live provider proof. |
| Startup/customer-pilot readiness | 41/100 | **68/100** | Strong integration and ROI methodology; no customer traffic, authoritative invoices, independent human quality study, or managed deployment proof. |

No 100/100 score is awarded. The evidence is simulated demo data, the aggregate full-CORA savings claim is suppressed by its quality gate, and production-scale/security evidence remains incomplete.

## Closed P0 Findings

1. **Monetary precision:** authoritative quota, usage, and invoice amounts use `Decimal` and SQL `Numeric(20,8)` with explicit `ROUND_HALF_UP` quantization.
2. **Audit integrity:** new audit events form canonical SHA-256 tenant/project chains. Mutation, deletion, reordering, concurrent append, and transient read/append races are detected or serialized. Legacy rows remain explicitly unverified.
3. **Retention enforcement:** an executable dry-run/apply lifecycle hard-deletes scoped content, respects legal hold, is idempotent, removes encrypted objects before metadata, and audits applications.
4. **PostgreSQL TLS:** production posture requires PostgreSQL, `sslmode=verify-full`, a matching CA path, and an existing CA file. A certificate-backed local production drill passed.

## Closed Judge-Visible P1 Findings

- B1-B5 hooks are part of the real engine runtime and diagnostics: LLMLingua candidate, LiteLLM transport, TruLens advisory verifier, OTLP terminal export, and Semantic Router advisory profiling. All remain default-off and external packages were not installed.
- MCP forwards one environment-configured API key or bearer token and redacts errors.
- Frontend container health is green and proxies backend readiness with an allowed internal Host header.
- PostgreSQL 17 client tools are in the backend image; backup archive validation and restore to a fresh database passed.
- PostgreSQL-backed 50-request/concurrency-5 p95 is 472.8 ms with 0 errors, passing the unchanged 500 ms target.
- The stateful Playwright flake was removed through one-worker isolation, fresh database IDs, accessible role selectors, audit read/append serialization, and unique Judge request nonces. Retries remain zero.
- Learned routing is no longer presented as production ML; a versioned deterministic empirical calibration artifact includes train/validation/holdout evidence, ECE, canary metadata, hard-constraint guards, fallback, and kill-switch behavior.

## Final Product Evidence

- Backend: **392 passed, 3 skipped, 0 failed**, **91.52% coverage**.
- PostgreSQL-only: **2 passed** after clean migration through revision `0012_financial_audit_retention`.
- Python SDK: clean wheel install, `py.typed`, **9 passed**.
- TypeScript SDK: **8 passed**, package dry-run passed, production audit 0 vulnerabilities.
- Frontend: TypeScript/Vite production build, Oxlint, and production npm audit passed.
- Browser: **44 passed, 56 intentional cross-project skips, 0 failed, 0 retries** across 1440x900, 1280x720, 1024x768, 768x1024, and 390x844.
- Judge Mode: three consecutive runs completed in **940 ms, 839 ms, and 854 ms**, with fresh run IDs and stable small-pass/escalation evidence.
- Production drill: TLS PostgreSQL, backend, and frontend healthy; backup and fresh restore passed at revision 0012.
- SLO: PostgreSQL p95 **472.8 ms**, 0% errors; SQLite convenience profile p95 **904.2 ms**, 0% errors.

## Benchmark Decision

The strongest claimable benchmark result is compression-only on the frozen simulated corpus:

- Cost per verified success: **$0.00112862 -> $0.00078785** (30.19% modeled reduction).
- Tokens: **3,325 -> 2,361** (28.99% reduction).
- Average quality: unchanged.

Full CORA has a lower raw simulated cost per verified success of **$0.00031287**, but the aggregate claim is suppressed because maximum fixture quality regression is **6%**, above the preregistered **2%** gate. This suppression is a responsible-AI result, not a hidden failure.

## Remaining Limitations

- Zero live/paid provider calls, human annotators, customer workloads, or authoritative invoices.
- External optional packages are absent; enabled integration is proven with injected deterministic dependencies.
- Audit chains have no external immutable anchor; a fully privileged database attacker could rewrite both events and head.
- Retention execution requires an operator/scheduler to invoke the documented job.
- Azure live-provider deployment is intentionally fail-closed; the checked-in Azure path is a labeled demo topology, not a production environment.
- No sustained capacity, high availability, provider chaos, in-flight restart, alert delivery, or disaster-recovery timing campaign.
- Python/container CVE, SAST, dedicated secret, and SBOM scans remain unavailable or blocked; npm production audits are clean.
- First cold browser navigation measured 4.51 seconds; subsequent local navigations were 1.64-1.79 seconds.

## Submission Decision

**Submit CORA to the hackathon.** Demonstrate only the local mock experience with the visible simulated-data badge. Lead with verified-task economics, actual optimizer token reductions, automatic escalation, and the quality-claim refusal. Do not describe CORA as customer-production ready or quote full-CORA savings as validated ROI.