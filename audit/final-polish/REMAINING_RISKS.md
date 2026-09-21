# Remaining Risks

## P0

No open judge-visible P0 finding was found in the final validated demo path.

## P1

1. **Uncached production latency:** PostgreSQL p95 was 987.16 ms against 500 ms at 50 requests/concurrency 5. The cached repeat does not close this finding.
2. **No live economic evidence:** all cost, token, latency, quality, and savings benchmark values are simulated demo data.
3. **No independent quality evidence:** no human raters, customer domain reviewers, or live-provider comparison were used.
4. **Incomplete security scanning:** `pip-audit`, Bandit, Trivy, and Gitleaks were unavailable. npm runtime audits found zero vulnerabilities, but this is not a complete security assessment.

## Other Limitations

- Eighteen frozen fixtures do not prove broad workload, language, model, or customer generalization.
- Experimental learned routing has 16 fixtures and 32 observations and remains at 0% canary allocation.
- Optional LLMLingua, LiteLLM, TruLens, Semantic Router, and OTLP packages are absent/default-disabled; deterministic fallback behavior is tested.
- One local backup/restore drill and healthy TLS stack do not prove high availability, RPO/RTO, failover, or multi-region recovery.
- Pattern-based PII redaction is not complete de-identification.
- `REVIEW_REQUIRED` is a software boundary; no staffed review operation was exercised.
- The repository has no commit baseline; Git reports every file untracked, so provenance and clean-diff claims cannot be made.

## Required Before Pilot Canary

1. Profile and reduce synchronous database commits and audit serialization until the uncached PostgreSQL gate passes repeatedly.
2. Run a permissioned shadow workload with provider-reported usage and independent quality review.
3. Reconcile provider invoices and preserve all-attempt accounting.
4. Complete dependency, container, secret, and penetration-test coverage.
5. Exercise failover, key rotation, incident response, and sustained load.