# Judge Demo Script

Target: 2 minutes 45 seconds. Hard stop: 3 minutes.

Scheduled end: 2:45, which is <= 3:00.

Prepare `http://localhost:5173/demo` with the clean mock stack healthy. Do not use dashboard history or live-provider claims. Reset the proof before presenting.

Evidence note: every mock metric is simulated demo data. VS Code Copilot host-model usage is outside CORA provider telemetry and excluded from savings calculations.

## Exact Opening - 0:00 to 0:12

> Most AI applications choose one premium model for every request. CORA treats model capability as a budget: use the least expensive feasible model, verify the result, and spend more only when evidence requires it.

## What Judge Observes

Judge observes: the CORA title, "Lower AI cost. Preserve verified quality.", and the persistent "Simulated demo data" badge.

## Problem - 0:12 to 0:28

> The waste is not only long prompts. It is using the same expensive model for routine and difficult work, retrying without complete accounting, and calling an answer successful before checking it.

Judge observes: optimize, route, and verify as one control loop.

## Why Alternatives Insufficient - 0:28 to 0:43

> Static gateways abstract providers, native routers optimize inside one provider, and manual rules assign models. None of those alone gives us a provider-neutral loop that verifies each answer, escalates on evidence, and counts every failed attempt.

Judge observes: the comparison row for static gateways, native routing, manual assignment, and CORA.

## Timed live sequence - 0:43 to 1:40

At 0:43, click **Run proof**.

> This executes two frozen routes. Routine classification should use the small mock tier and pass deterministic verification. The difficult case should show a failed lower-tier attempt, escalation, and a verified answer from the next capable tier. Every displayed mock cost, token, latency, and quality value is simulated demo data.

Judge observes: run IDs, `COMPLETED`, model names, pass/fail marks, all-attempt cost, tokens, latency, and verifier evidence.

While the proof completes, point to scenario 03:

> The optimizer evidence is actual local execution. In this curated JSON case, context moves from 459 to 288 tokens through reversible table encoding. The downstream cost and quality values remain simulated demo data.

Then point to scenario 04:

> CORA also refuses to manufacture success. This policy-review fixture has no verified answer, preserves all-attempt simulated demo cost, and shows its recovery path.

Judge observes: compression method, original/optimized token counts, refusal, recovery, and evidence identity.

## Benchmark - 1:40 to 2:05

> On the frozen version 1.1.0 evaluation with 18 fixtures, compression-only reduced simulated cost per verified success from $0.00112862 to $0.00078785 with unchanged average quality. Five cheaper full-system candidates missed the separate 2 percent relative-quality floor. CORA counted those attempts, paid for safe large-tier fallbacks, restored final regression to zero, and still modeled a 26.78 percent reduction in cost per verified success.

Judge observes: five quality-guard fallbacks, candidate and fallback costs, an eligible 26.78% simulated claim, the 2% gate, and evidence provenance.

## Responsible AI - 2:05 to 2:20

> Cost never overrides a hard quality or policy constraint. Verification uses original evidence, high-risk failures become review-required or return no answer, and every mock metric is labeled simulated demo data. There were no live calls, invoices, or human ratings.

Judge observes: failure semantics and no savings presentation for unverified work.

## Startup - 2:20 to 2:34

> The first pilot is a permissioned shadow deployment for an AI platform team with repetitive mixed-difficulty traffic. We measure cost per verified success against their current route before serving any CORA decision. Pricing is only a hypothesis until that pilot proves value.

Judge observes: no unsupported market or ROI number.

## Exact Closing - 2:34 to 2:45

> CORA turns model choice from an application decision into a measurable governance policy: optimize, route, verify, and only claim savings when the evidence passes.

## Recovery lines

If execution is unavailable:

> The live route is unavailable, so I will not fabricate it. The page still exposes the frozen artifact identity, optimizer evidence, quality-guard decisions, and complete simulated costs.

If time is short, skip the alternatives grid and startup sentence; keep the benchmark gate and exact closing.