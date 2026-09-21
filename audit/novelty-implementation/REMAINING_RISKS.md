# Novelty Implementation Remaining Risks

| Priority | Risk | Consequence | Required exit evidence |
| --- | --- | --- | --- |
| P0 | No natural omissions or candidate/legacy decision differences in the frozen corpus | N2+N3 has no demonstrated causal end-task effect | Independently sourced natural-omission holdout with exercised restoration and all frozen gates passing |
| P1 | PostgreSQL passed one local resource-bounded smoke at p95 402.98 ms with 0% errors after earlier failures | Sustained target-environment capacity and failure behavior remain unknown | Repeated soak and failure-injection runs below the configured latency and error thresholds |
| P0 | Active mode has no qualifying promotion artifact | Enabling it would bypass the evidence gate | Signed/frozen promotion evidence plus explicit release approval; active must remain rejected meanwhile |
| P1 | Corpus and mechanism were authored together | Selection and implementation bias limit generalization | External or independently curated evaluation with blinded analysis |
| P1 | All provider outcomes and economics are simulated demo data | No live cost, quality, or savings claim is supportable | Provider-reported usage, reconciled invoices, and independent quality judgments |
| P1 | Production TLS run was unavailable | Deployment posture was not validated end to end | Valid `CORA_POSTGRES_TLS_DIR` material and a clean release-like TLS deployment run |
| P1 | Protected-span extraction is deterministic and category bounded | Unseen domains may omit critical information | Domain-specific recall study and adversarial omission corpus |
| P1 | Calibration remains deterministic/shadow-only | Risk estimates are not empirically calibrated for live workloads | Sufficient holdout outcomes, calibration/drift monitoring, rollback, and kill-switch evidence |
| P2 | Repository has no commit or tracked baseline | Exact source provenance and rollback are weaker | Commit the reviewed state after owner approval and attach artifact hashes to the release record |
| P2 | No configured backend formatter/linter/type-check command | Some static defects may escape the current gates | Add repository-owned commands and enforce them in CI |

## Current Controls

Legacy remains the default. Shadow cannot affect execution. Candidate is mock/fixture-only, active configuration fails closed, planner failures execute legacy, and all mock metrics are labeled simulated demo data.
