# CORA Phase B Integration Evidence

**Date:** 2026-09-18  
**Scope:** B1 through B6  
**Status:** Verified, optional integrations disabled by default

## Completed Tasks

| Task | Result |
|---|---|
| B1 | LLMLingua optimizer with bounded execution, citation/quality gates, and lossless fallback |
| B2 | LiteLLM transport with explicit provider/model/host controls and normalized usage |
| B3 | TruLens evaluator that cannot override CORA's mandatory verifier |
| B4 | Bounded, tenant-isolated, recursively redacted OTLP/HTTP exporter |
| B5 | Advisory Semantic Router task-profile feature with base-profile fallback |
| B6 | Benchmark-only Headroom JSON-stdio worker with sanitized environment and limits |

The production adapter aggregate contains five disabled registrations. Headroom
is intentionally absent because it is a benchmark comparison, not a production
plugin. Optional package availability is inspected without importing the packages.

## Verification

| Gate | Result |
|---|---|
| Focused adapter and plugin suites | 83 passed |
| Current full backend regression gate | 291 passed; 91.44% coverage after C1-C3 |
| Backend warning | One upstream Starlette/AnyIO deprecation warning |
| Frozen context evidence | Reproducibility check passed |
| Disabled Headroom smoke | 0 attempted; benchmark-only; no configured executable |
| Python dependencies | `pip check` passed |
| Whitespace | `git diff --check` passed |

These are local adapter-off results. No optional model package was installed, no
live provider or evaluator was called, and no Headroom comparison score was
produced. Mock-mode cost, token, latency, and quality values are simulated demo
data. VS Code Copilot host-model usage is excluded from all CORA savings claims.

The earlier orchestration summary reported 355 tests, but a later direct
`pytest --collect-only` established that count was impossible for the repository.
The reproducible count above supersedes it; no test deletion was used to obtain it.

## Safety Properties

- Optional dependencies are late-bound and all adapters default disabled.
- Failures degrade to explicit fallback, rejection, or non-blocking telemetry loss.
- LiteLLM remains transport-only; CORA owns routing and rejects unapproved targets.
- TruLens cannot approve a response rejected by mandatory CORA verification.
- OTLP accepts metadata-only, redacted, tenant-scoped envelopes through validated endpoints.
- Semantic Router adds advisory profile fields and does not choose a model.
- Headroom uses `shell=False`, bounded JSON stdio, a reduced environment, and no
  production registration. Its offline environment is best-effort and is not an
  OS-level network sandbox.

## Independent Audit

The read-only Phase B audit found zero Critical or High issues. Three Medium
observations were accepted as non-blocking: Semantic Router profile extension
clarity, estimated TruLens cost attribution on timeout, and OTLP's deterministic
drop-newest queue policy. Five Low notes cover explicit LiteLLM allowlist setup,
Headroom sandbox documentation, lexical LLMLingua retention, deferred telemetry
feedback, and keeping benchmark labels synchronized.

## Residual Risks

- Live dependency/API compatibility remains unverified until each optional extra
  is tested in an isolated, pinned environment.
- Headroom requires container or OS controls for enforced network isolation.
- LLMLingua's local retention gate is lexical; semantic verification remains separate.
- Sustained OTLP overflow drops newest events and reports the drop count.
- TruLens timeout costs are estimates pending later billing reconciliation.