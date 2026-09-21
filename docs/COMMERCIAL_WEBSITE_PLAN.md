# CORA Commercial Website Plan

**Status:** Approved implementation plan for local validation
**Prepared:** 2026-09-19
**Deployment boundary:** Do not deploy without explicit authorization.

## Objective

Reframe CORA from an internal operations dashboard into a credible B2B product website for AI platform teams with meaningful recurring inference spend. A first-time visitor should understand within five seconds that CORA optimizes the complete LLM execution path and measures cost per verified successful task.

## Positioning

**Category:** Quality-aware inference control plane
**Promise:** Reduce avoidable LLM inference cost without silently compromising response quality.
**Primary metric:** Cost per verified successful task
**Differentiation:** Compressors reduce context. Routers choose models. CORA plans, verifies, and accounts for the complete execution path.

## Evidence Boundary

The only public savings claim approved for this site is:

> 26.78% modeled reduction in cost per verified successful task.

Every occurrence must include this disclosure in the same visible section:

> Modeled result from CORA's frozen simulated benchmark. Actual results depend on workload, models, provider pricing, and quality requirements.

Supporting evidence may state: 0% maximum final quality regression, five paid quality-guard fallbacks, and all candidate, verification, and fallback costs included. These are simulated demo results from `cora-superset-evaluation-v1` version 1.1.0, frozen on 2026-09-18. They are not customer-production evidence, provider-invoice evidence, human-rated evidence, or a savings guarantee.

## Route Plan

| Route or anchor | Purpose | Primary action |
|---|---|---|
| `/` | Commercial homepage and qualification journey | Run the demo |
| `/demo` | Existing interactive five-act proof | Run proof |
| `/app` | Existing operational product console | Try a sample workload |
| `/#product` | Product benefits and differentiation | See how CORA works |
| `/#how-it-works` | Four-stage execution path | Run the demo |
| `/#benchmark` | Frozen benchmark evidence and limitations | Explore the benchmark |
| `/#integrations` | Implemented integration states | Read the documentation |
| `/#trust` | Implemented, pilot, and unverified trust posture | Review trust posture |
| `/#roi` | Local-only transparent ROI estimate | Validate with a pilot |
| `/#pilot` | Design-partner pilot offer and lead form | Request a workload assessment |

The existing Judge Mode at `/demo` remains unchanged. The current dashboard moves from `/` to `/app` without backend contract changes.

## Page Inventory

### Global shell

- Skip link
- Product wordmark and category label
- Desktop anchor navigation
- Accessible mobile navigation
- Persistent `Run the demo` and `Request a pilot` actions
- Footer with product, evidence, trust, and app links

### Home

1. Hero with outcome-led headline, concise product description, two primary actions, one evidence link, and integration trust line.
2. Real execution-path visualization: request, context, candidates, selected plan, verification, and escalation.
3. Problem section explaining complete inference cost.
4. Four-stage how-it-works sequence.
5. Benefit-led product section.
6. Approach comparison table.
7. Frozen benchmark evidence with visible permanent disclosure.
8. Intended-customer and poor-fit qualification.
9. Integrations with explicit availability states.
10. Security and trust status matrix.
11. Local-only ROI calculator.
12. Controlled pilot offer, six-step process, and contact form.
13. Documentation and evidence links.

### Product console

The current dashboard, playground, context optimizer, benchmark, integrations, governance, trust/plugins, and architecture views remain under `/app`.

### Interactive demo

The existing `/demo` proof remains stable. Homepage sample cards deep-link to the demo and product console for routine routing, safe context compression, verified fallback, and optimization refusal.

## Component Inventory

| Component | Responsibility |
|---|---|
| `CommercialHome` | Commercial route orchestration and metadata |
| `MarketingHeader` | Responsive navigation and CTA hierarchy |
| `ExecutionPath` | Product behavior visualization using real CORA stages |
| `BenchmarkEvidence` | Approved metric, full accounting, disclosure, and evidence links |
| `RoiCalculator` | Decimal-safe local estimate with neutral defaults and negative outcomes |
| `PilotForm` | Validated mailto handoff; no public lead-storage claim |
| Existing `App` | Operational dashboard at `/app` |
| Existing `JudgeDemo` | Five-act proof at `/demo` |

## Copy Inventory

| Surface | Approved copy direction |
|---|---|
| Hero headline | Spend less on AI, without guessing about quality. |
| Hero support | CORA optimizes context, selects the lowest-cost capable model, verifies the result, and escalates only when quality requires it. |
| Product category | Quality-aware inference control plane |
| Problem heading | Your AI bill is more than the price of one model call. |
| Benchmark heading | Savings that include the cost of being wrong. |
| Qualification heading | Is CORA right for you? |
| Evidence trust heading | Built to prove savings, not merely claim them. |
| Pilot heading | CORA Optimization Pilot |
| Pilot support | Start in shadow mode. Measure first. Enable optimization only when your quality requirements are satisfied. |
| Primary CTA | Run the demo |
| Commercial CTA | Request a pilot |
| Technical CTA | Read the documentation |
| Evidence CTA | Explore the benchmark |

## ROI Method

Use monthly spend, eligible traffic, optimization rate, verification overhead, escalation rate, and optional platform cost. Compute with integer cents and basis points in the browser only:

- eligible spend = monthly spend x eligible traffic
- gross savings = eligible spend x optimization rate
- verification and fallback cost = eligible spend x (verification overhead + escalation rate)
- net savings = gross savings - verification and fallback cost - platform cost
- annualized estimate = net savings x 12
- break-even platform cost = gross savings - verification and fallback cost

Neutral defaults must not imply the benchmark result: optimization rate defaults to 10%, and all results remain estimates. Zero and negative savings are valid outcomes. Inputs are not transmitted.

## Pilot Journey

1. Visitor qualifies fit.
2. Visitor estimates possible economics locally.
3. Visitor reviews implemented controls and limitations.
4. Visitor requests a workload assessment without submitting prompts or customer data.
5. Form validation creates a prefilled email in the visitor's mail client; the site explicitly states that no form backend stores the submission.
6. Pilot starts in shadow mode, compares representative traffic, measures quality and full-path cost, identifies failure cases, and requires customer approval before optimized execution.

## Visual Direction

Use a graphite and deep-navy foundation with restrained cyan, verified green, and escalation amber. The page should feel like infrastructure rather than a generic AI template: editorial typography, compact evidence labels, unframed full-width sections, one clear data narrative, and no stock imagery, fake dashboards, glassmorphism, or decorative glow.

## Accessibility And Responsive Acceptance

- WCAG 2.2 AA color contrast target.
- Semantic landmarks and ordered heading structure.
- Skip link, visible focus, keyboard-operable mobile menu, and 44px touch targets.
- Labels, descriptions, and errors for all form controls.
- No color-only statuses.
- Reduced-motion mode disables nonessential transitions.
- No horizontal overflow at 1440x900, 1280x720, 1024x768, 768x1024, and 390x844.

## SEO And Privacy

Add canonical URL, Open Graph metadata, social image, product JSON-LD limited to factual product description, `robots.txt`, and `sitemap.xml`. Do not add third-party analytics. Product events may be emitted as local `CustomEvent` values only, with no network transport.

## Validation Gates

1. Oxlint and TypeScript production build.
2. Existing Playwright suite, updated for `/app` route ownership.
3. Commercial tests for CTA navigation, calculator math, form validation, metadata, keyboard navigation, reduced motion, console errors, and broken internal links.
4. Five required viewport screenshots and visual inspection.
5. Frozen benchmark artifact freshness and Judge Mode repeated runs.
6. Affected backend tests only if backend behavior changes; no backend change is planned.
7. Claim scan requiring the full benchmark disclosure wherever 26.78% appears.

## Initial Audit Findings

- The existing root is a dense operational console rather than a commercial buying journey.
- The hero explains mechanics before clearly qualifying the buyer or presenting a pilot path.
- The public navigation exposes internal product surfaces but omits Product, How It Works, Security, Pricing/Pilot, Documentation, and Contact framing.
- The existing ROI calculator omits escalation rate and platform cost, and its formula is not documented for buyers.
- No commercial pilot form or safe temporary contact handoff exists.
- SEO metadata lacks canonical URL, social preview image, structured data, sitemap, and robots configuration.
- The benchmark is technically well disclosed in the dashboard, but the approved commercial qualifier must be repeated with every public occurrence of 26.78%.
- Baseline browser inspection found horizontal overflow at the requested 390px viewport.
- Existing test screenshots and demo-video files are already modified or untracked and must not be reverted.
