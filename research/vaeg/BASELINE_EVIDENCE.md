# VAEG Baseline Evidence

**Captured:** 2026-09-19  
**Environment:** Windows, Python 3.11.0, repository virtual environment  
**Evidence mode:** Local execution; no live or paid provider calls

## Baseline verdict

The implementation test baseline is green, but the complete reproducibility baseline is not clean because the committed experimental routing-policy artifact is stale.

| Gate | Result | Evidence |
|---|---:|---|
| Git status | Pass | Command exited 0; repository has no commits and all paths are untracked. |
| Backend Pytest and coverage | Pass | 394 passed, 3 skipped, 2 warnings in 147.00 s; 91.63% total coverage against a 90% gate. |
| Frozen context evidence | Pass | `scripts.generate_context_evidence --check` exited 0. |
| Superset benchmark evidence | Pass | `scripts.generate_superset_benchmark_evidence --check` exited 0. |
| Experimental routing evidence | **Fail** | `scripts.generate_routing_policy_evidence --check` exited 1: `Routing evidence artifact is stale; regenerate without --check.` |

No stale artifact was regenerated because this phase records the baseline and must not rewrite unfavorable evidence.

## Reproduction commands

From the repository root:

```powershell
# Worktree state
git status --short --branch

Set-Location backend

# Full backend behavior and coverage gate
.\.venv\Scripts\python.exe -m pytest `
  --cov=app `
  --cov-report=term-missing `
  --cov-fail-under=90

# Frozen evidence checks; these verify and do not rewrite artifacts
.\.venv\Scripts\python.exe -m scripts.generate_context_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_superset_benchmark_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_routing_policy_evidence --check
```

## Observed backend result

```text
394 passed, 3 skipped, 2 warnings in 147.00s
Required test coverage of 90% reached. Total coverage: 91.63%
```

Relevant component coverage included:

| Component | Coverage |
|---|---:|
| `app/engine.py` | 92% |
| `app/execution_planning.py` | 97% |
| `app/optimization_models.py` | 100% |
| `app/content_inspection.py` | 97% |
| `app/reference_store.py` | 95% |
| `app/recovery.py` | 87% |
| `app/verification.py` | 97% |
| `app/intelligence.py` | 94% |
| `app/routing_model.py` | 94% |

Coverage percentage is not evidence that the VAEG hypotheses are true; it establishes regression protection for the current behavior.

## Behavioral checks already in the suite

[test_joint_planning.py](../../backend/tests/test_joint_planning.py) demonstrates that:

- the cheapest initial call is not selected when its cost per expected success is worse;
- failed attempts, verifier work, fallback transitions, review, and terminal failure costs are included;
- cost and latency infeasible plans are rejected;
- no-feasible-plan behavior is explicit;
- ties are deterministic independent of candidate input order;
- candidate generation spans context variant, output budget, reasoning effort, and provider;
- the global attempt limit is honored;
- negative savings are retained and escalation is not double-counted.

The complete suite also exercises optimization, reference storage, original-evidence verification, retention, tenant isolation, failure recovery, API contracts, provider adapters, benchmark claim gates, and experimental routing.

## Quantitative artifact baseline

The committed [BENCHMARK_RESULTS.md](../../docs/BENCHMARK_RESULTS.md) reports the following simulated demo data for the frozen 18-fixture `cora-superset-v1` evaluation set:

| Arm | Cost per verified success | Total tokens | Average quality | Verified successes |
|---|---:|---:|---:|---:|
| Large original | $0.00112862 | 3,325 | 0.9411 | 13/18 |
| Large compressed | $0.00078785 | 2,361 | 0.9411 | 13/18 |
| Full CORA | $0.00031287 | Not separately asserted here | 1.66% regression vs baseline | 13/18 |

The full-CORA maximum per-fixture quality regression is 6%, exceeding the 2% gate. The aggregate savings claim is therefore suppressed. These values are deterministic simulated demo data, not live-provider, invoice, or human-rating evidence.

## Current planning baseline

The current objective is already implemented as:

$$
J(p) = \frac{\mathbb{E}[C_{\text{total}}(p)]}{P(S_{\text{verified}}=1\mid p)}.
$$

The current feasibility checks enforce:

- worst-case monetary cost;
- worst-case latency;
- maximum attempts;
- optional minimum expected success probability;
- model health and capability compatibility;
- allowed tier/provider and tool/format support;
- context-window fit.

The current implementation does **not** enforce:

$$
P(L_{\text{critical-info}} > \epsilon \mid p,x) \le r_{\max}.
$$

Instead it uses a point estimate `estimated_information_risk` to reduce predicted attempt success and as a late deterministic tie-breaker. The risk values are policy constants or adapter estimates, not calibrated probabilities with uncertainty bounds.

## Missing experiment baseline

No current artifact compares all required restoration policies on the same immutable fixtures:

1. no restoration;
2. full-context retry;
3. selective restoration;
4. direct escalation;
5. selective restoration followed by escalation.

No current artifact reports span extraction precision/recall, critical-span survival, restoration precision, restoration token overhead, selective-restoration latency, or calibration error for information-loss probability.

These missing measurements define the VAEG experimental work. They are not evidence of novelty.

## Baseline limitations and blockers

- The stale routing artifact must be investigated before any learned-policy promotion or VAEG calibration result is accepted.
- The frozen benchmark is small and synthetic. It cannot establish production generalization.
- Mock provider cost, quality, token, latency, and savings metrics are simulated demo data.
- There are no live provider calls, reconciled invoices, independent human ratings, or production-scale distributed tests in this baseline.
- The repository has no commits, so there is no clean tracked reference point. Preservation depends on touching only scoped files and never using destructive Git operations.

## Acceptance rule for later phases

A VAEG experiment may be reported as favorable only if it:

- uses immutable fixture IDs and declared train/validation/holdout splits;
- includes every failed, retried, restored, and escalated attempt in cost, token, and latency totals;
- reports all five restoration policies, including unfavorable cases;
- meets existing success and quality gates;
- reports uncertainty and calibration, not only point estimates;
- labels every mock result simulated demo data;
- excludes VS Code Copilot host-model usage from provider savings;
- leaves the original CORA path available as deterministic fallback.
