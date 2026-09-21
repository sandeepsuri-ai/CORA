# Novelty Implementation Dependency Graph

```mermaid
flowchart TD
    A[AgentRunRequest and governed constraints] --> B{VAEG mode}
    B -->|legacy| L[Existing CORA planner]
    B -->|shadow| S[Run bounded VAEG planning only]
    B -->|candidate, approved traffic| C[Protected-span extraction]
    B -->|active| X[Reject until promotion artifact]
    C --> D[Context optimizer registry]
    D --> E[Risk assessment with upper bound]
    E --> F{Hard risk and evidence gates}
    F -->|reject| L
    F -->|accept| G[Existing execution-plan candidate generator]
    G --> H[Bounded VAEG graph adapter]
    H --> I{Planner timeout or size overflow}
    I -->|yes| L
    I -->|no| J[Deterministic path selection]
    S --> K[Redacted shadow trace]
    S --> L
    J --> M[Existing provider execution]
    M --> N[Mandatory deterministic verification]
    N -->|pass| O[Existing persistence and accounting]
    N -->|missing evidence| P[Verifier-directed span selection]
    P --> Q[Integrity check and selective composition]
    Q --> R{Residual risk, budget, context, and dominance gates}
    R -->|reject| T[Full-context retry or escalation]
    R -->|accept| U[Selective-restoration retry]
    U --> N
    T --> M
    N -->|other failure| T
    O --> V[Observed versus predicted VAEG evidence]
```

## Dependency Rules

1. `CoraEngine` remains policy owner. FastAPI, OpenAI-compatible, MCP, CLI, SDK, and frontend transports remain thin.
2. `backend/app/planning` depends on existing pure planner contracts; existing planning must not depend on VAEG.
3. Protected-span extraction and risk assessment run only on request-local content and produce content-free trace metadata.
4. Candidate execution is downstream of every hard constraint. Shadow output is informational and cannot alter provider calls, answers, status, or accounting.
5. Active mode is configuration-invalid until a future signed/versioned promotion artifact exists.
6. Existing optimizer, provider, verifier, cache, reference store, budget ledger, persistence, and benchmark implementations are reused.
7. Evidence generation reads frozen fixtures and current code; it never tunes runtime thresholds or fixtures.
8. Judge Mode consumes only stable existing evidence unless the final merge recommendation changes after all promotion gates pass.

## Failure Dependencies

| Failure | Required response |
|---|---|
| Missing context or no spans | Legacy original-context plan |
| Risk upper bound above request limit | Reject transformed path |
| Evidence confidence below minimum | Legacy original-context plan |
| Planner deadline exceeded | Legacy planner plus redacted timeout reason |
| Candidate/node/path limit exceeded | Deterministic truncation; fallback if complete paths are lost |
| Span hash mismatch | Do not restore; full retry/escalation; security-visible reason without content |
| Selective composition dominated by full retry | Full retry |
| Residual risk remains above limit | Full retry or escalation |
| Candidate traffic not approved | Shadow or legacy behavior |
| Active requested without promotion | Configuration error; no startup |
| Learned estimate missing, stale, shifted, or low confidence | Deterministic estimate |
