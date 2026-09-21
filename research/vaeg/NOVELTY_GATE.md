# VAEG Novelty Gate

**Decision date:** 2026-09-19  
**Status:** Research gate passed only for narrowed experimental work; no invention or patentability claim authorized

## Interpretation

Scores range from 0 to 5. For **prior-art overlap** and **patent-risk uncertainty**, higher is worse. For all other criteria, higher is better. These are engineering-research judgments based on [PRIOR_ART_MATRIX.md](PRIOR_ART_MATRIX.md), not legal opinions.

| Candidate | Prior-art overlap | Technical distinctiveness | Measurable technical effect | Implementation feasibility | Experimental testability | Product value | Potential research contribution | Patent-risk uncertainty | Decision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| N1 Joint execution-path planning | 5 | 1 | 4 | 5 | 5 | 5 | 1 | 5 | retain as product feature only |
| N2 Critical-information risk constraint | 3 | 4 | 5 | 4 | 4 | 5 | 4 | 4 | pursue with narrowed scope |
| N3 Selective restoration as a planned action | 3 | 4 | 5 | 4 | 5 | 5 | 4 | 5 | pursue with narrowed scope |
| N4 Cost per verified successful task | 5 | 1 | 5 | 5 | 5 | 5 | 1 | 5 | retain as product feature only |
| N5 Evidence-governed optimization | 4 | 2 | 4 | 5 | 5 | 5 | 2 | 4 | retain as product feature only |
| N6 Outcome-adaptive planning | 5 | 2 | 5 | 3 | 4 | 5 | 2 | 5 | pursue with narrowed scope |

## Candidate findings

### N1: Joint execution-path planning

**Decision: retain as product feature only.**

CORA already implements this at bounded scale. FrugalGPT, AutoMix, language-model cascade work, routing systems, workflow patents, and QOMPLX's graph-based model management create substantial overlap. Renaming the existing planner VAEG does not create a research contribution.

Retain and improve the planner as the host for N2/N3 experiments. Do not describe graph enumeration, model routing, verification, or escalation alone as novel.

### N2: Critical-information risk constraint

**Decision: pursue with narrowed scope.**

The defensible hypothesis is not "preserve important tokens." LLMLingua-2, LongLLMLingua, Selective Context, RECOMP, and the Microsoft prompt-management applications already target salient or faithful context.

Test this narrower mechanism:

- deterministic extraction of typed, task-critical spans;
- integrity-bound span identities scoped by tenant/project/run;
- a calibrated upper confidence bound for the probability that a transformation loses task-critical information;
- hard rejection when that bound exceeds a request policy;
- deterministic fallback when evidence confidence is insufficient.

The technical effect must be measured as critical-span survival and verified-task outcomes, not merely token reduction.

### N3: Selective restoration as a planned action

**Decision: pursue with narrowed scope.**

Retrieving original content, reactivating pruned tokens, and restoring abbreviations all have prior art. The narrower testable contribution is to make **which protected original spans to restore** an explicit, pre-priced graph action selected from verifier evidence, with stable integrity references and measured marginal success benefit.

The comparison must include no restoration, full-context retry, selective restoration, direct escalation, and selective restoration followed by escalation.

### N4: Cost per verified successful task

**Decision: retain as product feature only.**

CORA already implements the ratio objective. Cost-aware cascades and routers are well established, including models that account for escalation decisions. Complete accounting for failed attempts, verification, and recovery is strong product engineering and experimental hygiene, but the broad objective is not treated as a new research contribution.

### N5: Evidence-governed optimization

**Decision: retain as product feature only.**

CORA already suppresses an aggregate savings claim when the per-fixture quality gate fails. Similar governance, validation, and deployment gating patterns are established. This remains mandatory product behavior and should govern VAEG promotion, but it is not advanced as a standalone novelty claim.

### N6: Outcome-adaptive planning

**Decision: pursue with narrowed scope.**

Learned routing, self-verification, POMDP policies, calibrated deferral, contextual routing, feedback loops, and drift-aware model management have extensive prior art. The research question is narrower: can workload-conditioned estimates improve the N2/N3 planner while remaining subordinate to deterministic feasibility and uncertainty gates?

Implementation is permitted only in shadow mode until:

- data versions and feature schemas are fixed;
- train/validation/holdout boundaries are enforced;
- benchmark fixture IDs cannot enter training;
- calibration and uncertainty metrics meet preregistered gates;
- drift detection, canary rollback, and a kill switch are tested;
- missing or low-confidence estimates fall back deterministically.

## Approved research contribution

The only approved VAEG research hypothesis is the integrated, narrowed combination:

> For context-transforming LLM workloads, a deterministic constrained planner that models typed protected spans and verifier-directed selective restoration as explicit priced actions, and rejects paths using an uncertainty-aware critical-information-loss bound, can lower complete cost per verified successful task relative to full-context retry and direct escalation while preserving existing quality, safety, privacy, tenancy, latency, and budget gates.

This is a hypothesis to test, not a novelty claim.

## Required falsification criteria

Reject or narrow the hypothesis if any preregistered holdout result shows:

- lower verified success than the strongest baseline beyond the allowed quality margin;
- a critical-span loss or integrity failure above policy;
- cross-tenant reference access or trace disclosure;
- cost improvement caused by omitting failed/restored/escalated attempts;
- selective restoration using as many or more tokens than full retry without compensating verified benefit;
- calibration error or lower confidence bounds that fail the declared gate;
- material planner latency beyond the declared overhead budget;
- gains that disappear outside fixtures used to design extraction rules.

## Product, research, and legal separation

- **Product differentiation:** auditable provider-neutral planning, complete accounting, deterministic policy enforcement, span-safe recovery, and evidence-governed rollout.
- **Research contribution:** only the measured behavior of the narrowed N2+N3 mechanism relative to strong baselines, with N6 advisory calibration if data supports it.
- **Legal patent novelty:** unresolved. No patentability, validity, infringement, or freedom-to-operate conclusion is made. Before drafting or filing claims, qualified counsel should chart at least US20240394477A1, US20240394479A1, US20240296315A1, US20250069595A1/US12525230B2, and US20250259075A1 and their families/prosecution histories.

## Gate result

Research and bounded implementation may proceed behind a disabled-by-default feature flag. Public invention language, patentability language, and production savings claims remain prohibited. Learned planning remains experimental; deterministic fallback remains authoritative.
