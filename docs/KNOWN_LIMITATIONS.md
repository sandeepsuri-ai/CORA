# Known Limitations

Evidence date: 2026-09-18

## Release status

CORA is **hackathon ready with limitations** and is not approved for a customer production release. The initial independent audit scored hackathon readiness 82/100, production readiness 34/100, and startup customer-pilot readiness 41/100. Later remediation improved specific controls and deployment evidence; it did not establish a 100% score or live customer ROI.

## Evidence limitations

- Every reported mock cost, token, latency, quality, and savings metric is simulated demo data.
- There were no live provider calls, independent provider invoices, production users, or human quality raters.
- VS Code Copilot host-model usage is outside CORA provider telemetry and excluded from savings calculations.
- The frozen superset evaluation contains 18 fixtures. It cannot establish broad workload, language, model, or customer generalization.
- Full CORA's 26.78% modeled cost-per-verified-success reduction is eligible only for the frozen simulated benchmark after five paid quality-guard fallbacks. It is not live-provider, invoice, or customer evidence.
- The five initial route candidates that missed the 2% relative-quality floor remain visible, as do nine cases where full CORA cost more than large original.
- Experimental routing contains only 16 fixtures and 32 observations. It is not a production router.
- Phase 1 route outcome memory applies only to an exact normalized prompt/context family under the same tenant, project, and behavior version. It does not generalize semantically to similar requests, and its focused 36-to-18 token reduction is simulated demo data from one deterministic regression scenario rather than workload-level savings evidence.
- VAEG's paired 18-fixture simulated-demo study produced no candidate/legacy decision differences, no natural critical-span omissions, and 0% cost-per-verified-success improvement. It demonstrates neither advantage nor broad equivalence.
- VAEG defaults to `legacy`; `shadow` cannot change execution, `candidate` is restricted to mock or fixture traffic, and `active` is rejected pending qualifying evidence.

## Performance limitations

- The exercised SQLite smoke had 0 errors but p95 latency of 904.2 ms against a 500 ms target. The SLO gate failed.
- Final-polish uncached PostgreSQL validation had 0 errors but p95 latency of 987.16 ms against a 500 ms target. A subsequent exact-cache run passed at p95 451.75 ms; it does not establish uncached routing performance.
- The novelty release run also failed its isolated PostgreSQL SLO at p95 730.71 ms with 2% errors.
- The clean TLS deployment and repeated successful migration-0012 backup/restore drills do not prove high availability, autoscaling, multi-region recovery, or an RPO/RTO.
- After database round-trip reduction and explicit two-core API/PostgreSQL limits, the latest isolated TLS production smoke passed at p95 402.98 ms with 0% errors over 50 authenticated uncached requests. This short local run does not establish sustained target-environment capacity.

## Integration limitations

- B1-B5 runtime integration exists for LLMLingua, LiteLLM, TruLens, Semantic Router, and OTLP, but optional adapter packages are absent from the default install and all adapters default disabled.
- Optional adapters have not contributed benchmark results in the frozen superset artifact.
- Live Azure/provider behavior and provider billing reconciliation were not exercised.
- MCP environment authentication is implemented, but deployment owners must provide either `CORA_API_KEY` or `CORA_BEARER_TOKEN` when the API requires auth.

## Quality and Responsible AI limitations

- Deterministic verification is narrower than independent semantic or domain review.
- The benchmark is not a fairness study and has no demographic subgroup evidence.
- `REVIEW_REQUIRED` is a software boundary; no staffed human-review operation was tested.
- Pattern-based PII redaction is not complete de-identification.
- Learned routing is experimental, sparse, and defaults to 0% canary allocation. Exact-family route outcome memory is a separate deterministic control and does not establish semantic learning quality.

## Security limitations

- Security scans were limited by unavailable tools and Docker authentication. No complete container critical/high result, SBOM review, secrets-history scan, penetration test, or certification exists.
- Audit chaining applies to new events; migrated historical records remain explicitly `legacy-unverified`.
- Encrypted local reference storage is not a managed KMS/HSM deployment.
- Key rotation, sustained adversarial load, incident alerts, and live-provider prompt-injection testing require further evidence.

## Browser validation boundary

Frontend build and Oxlint passed. Latest Playwright execution produced 32 passes and 8 intentional project skips with no retries. Intentional project skips are not executed test passes. A separate 20-repeat Judge batch passed 80/80 checks with zero retries.

See [Release Readiness](RELEASE_READINESS.md) for the current decision and exit criteria.