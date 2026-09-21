# CORA UI Redesign Before and After

Evidence date: 2026-09-19

## Visual objective

Clarify CORA as the verified inference control plane that optimizes context, selects the lowest-cost capable plan, verifies results, escalates when needed, and accounts for every attempt. Preserve the evidence-first infrastructure identity while reducing first-run complexity.

## Overview

Before:

- Credible hero, but supporting copy centered on routing rather than the complete control loop.
- Four actions competed and the workflow strip repeated the hero.
- Mobile navigation was a clipped horizontal tab rail.

After:

- Requested product promise and plain-language explanation are in the first viewport.
- Proof and Playground are explicit primary journeys; Benchmark and Architecture are secondary.
- Hero evidence shows request, protection/optimization, plan comparison, execution, verification/escalation, and verified response.
- Mobile uses a keyboard-accessible navigation drawer.

Representative files:

- Before desktop: `screenshots/before/matrix/viewport-polish-all-produc-408cc-fit-the-configured-viewport-desktop-wide__overview.png`
- After desktop: `screenshots/after/viewport-polish-all-produc-408cc-fit-the-configured-viewport-desktop-wide__overview.png`
- Before mobile: `screenshots/before/matrix/viewport-polish-all-produc-408cc-fit-the-configured-viewport-mobile-edge__overview.png`
- After mobile: `screenshots/after/viewport-polish-all-produc-408cc-fit-the-configured-viewport-mobile-edge__overview.png`

## Playground

Before:

- Expert controls were expanded before a visitor ran anything.
- The empty result pane did not explain execution progress.
- Cancellation and uncertainty semantics were not explicit.

After:

- Examples, prompt, context, and optional optimization remain immediate.
- Advanced quality, cost, latency, format, and output controls are collapsed natively.
- Eight execution stages explain the control loop without requiring routing knowledge.
- Reset and cancellation are explicit; interruption copy states cost certainty and response safety.

Representative files:

- Before: `screenshots/before/matrix/viewport-polish-all-produc-408cc-fit-the-configured-viewport-desktop-wide__playground.png`
- After: `screenshots/after/viewport-polish-all-produc-408cc-fit-the-configured-viewport-desktop-wide__playground.png`
- After mobile: `screenshots/after/viewport-polish-all-produc-408cc-fit-the-configured-viewport-mobile-edge__playground.png`

## Benchmark

Before:

- Methodology led the page.
- The visitor had to synthesize eligibility, cost, quality, fallback, and provenance across multiple sections.

After:

- An evidence-first claim gate leads with eligibility, modeled cost-per-success reduction, premium baseline, full CORA cost, five paid fallbacks, and dataset identity.
- All values derive from the same superset evidence API response.
- Methodology, frontier, table alternative, cost decomposition, loss cases, and filters remain below.

Representative files:

- Before mobile: `screenshots/before/matrix/viewport-polish-all-produc-408cc-fit-the-configured-viewport-mobile-edge__benchmark.png`
- After mobile: `screenshots/after/viewport-polish-all-produc-408cc-fit-the-configured-viewport-mobile-edge__benchmark.png`

## Integrations

Before:

- A Models view showed only logical tiers.
- Implemented OpenAI-compatible, Python, TypeScript, and MCP surfaces were scattered elsewhere.

After:

- Integrations displays only repository-shipped interfaces.
- Available and configured states are text-labeled and visually distinct.
- Python and TypeScript examples are secret-free, copyable, and provide status feedback.
- API-backed provider, tier, health, context, pricing, and latency remain in the registry below.

Representative files:

- Before model registry: `screenshots/before/matrix/viewport-polish-all-produc-408cc-fit-the-configured-viewport-desktop-wide__models.png`
- After integrations: `screenshots/after/viewport-polish-all-produc-408cc-fit-the-configured-viewport-desktop-wide__integrations.png`

## Judge Mode

Judge Mode was already the strongest, most stable surface. Its five acts, selectors, evidence source, controls, and visual identity were preserved. The quality-guard act remains the memorable proof that CORA knows when not to optimize.

- Before: `screenshots/before/matrix/viewport-polish-all-produc-408cc-fit-the-configured-viewport-desktop-edge__judge-act-4.png`
- After: `screenshots/after/viewport-polish-all-produc-408cc-fit-the-configured-viewport-desktop-edge__judge-act-4.png`

## Approval boundary

Rendered screenshots were inspected directly. A blank mobile Benchmark capture was rejected even though DOM and overflow tests passed; its root cause was a reduced-motion animation delay, which was removed before the final matrix was accepted.
