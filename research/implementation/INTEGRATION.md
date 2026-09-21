# VAEG Integration

## Ownership boundary

`CoraEngine` remains the lifecycle and policy owner. The VAEG package provides pure extraction, estimation, graph, and bounded-selection helpers. FastAPI, OpenAI-compatible endpoints, MCP, CLI, SDKs, and frontend do not make routing decisions.

## Data flow

```mermaid
sequenceDiagram
    participant T as Transport
    participant E as CoraEngine
    participant V as VAEG planner
    participant L as Legacy planner
    participant P as Provider
    participant R as Verifier

    T->>E: governed request
    E->>E: profile, optimize, extract spans
    alt legacy
        E->>L: build plans
    else shadow
        E->>L: build executable plan
        E->>V: build bounded informational plan
        V-->>E: redacted proposed decision
    else candidate mock/demo
        E->>L: build fallback plans
        E->>V: build bounded candidate plan
        V-->>E: selected plan or typed fallback error
    end
    E->>P: selected context/model call
    P-->>E: candidate response and usage
    E->>R: mandatory verification against original evidence
    alt missing evidence and safe selective retry
        E->>E: select/hash-check/reassess restored spans
        E->>P: selective-restored retry
    else unsafe, dominated, or unavailable
        E->>P: full-context retry or escalation
    end
    E-->>T: answer plus complete accounting and redacted trace
```

## Compatibility

- Existing request fields and route strategies are unchanged.
- The critical-loss risk constraint is optional with a conservative default.
- VAEG metadata remains nested under optional `execution_plan.vaeg`.
- SDKs continue to accept unknown additive response fields.
- The old boolean feature flag remains recognized.
- Legacy mode uses the same existing planner and provider route.
- Judge Mode does not opt into candidate mode.

## Safety controls

- Active mode is invalid in this release.
- Candidate mode is limited to mock/demo or fixture-scoped traffic.
- Shadow mode cannot change provider calls, answer, status, or realized costs.
- Planning timeout, cancellation, or bounds fall back to legacy.
- Selective restoration requires integrity, residual-risk, confidence, budget, and dominance checks.
- Traces contain no original or restored content.

## Rollback

Runtime rollback is immediate: set `CORA_VAEG_MODE=legacy` and leave `CORA_VAEG_ENABLED=false`. No database migration is introduced. Since the repository has no commit history, no source-level branch rollback can be represented honestly.
