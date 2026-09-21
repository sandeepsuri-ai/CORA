# CORA UI/UX Findings

Evidence date: 2026-09-19

## Research frame

The audit treated CORA as an evidence-backed AI infrastructure product for first-time visitors, developers, AI engineers, business stakeholders, startup buyers, and hackathon judges. Review included source architecture, product and evidence documentation, every available product view, all five Judge acts, keyboard behavior, console/API state, and screenshots at 1440x900, 1280x720, 1024x768, 768x1024, and 390x844.

## Baseline strengths

- The central promise, "Lower AI cost. Preserve verified quality.", was already present.
- Simulated metrics were labeled and the frozen evidence artifact was visible.
- Judge Mode had a stable five-act structure, deterministic controls, and strong quality-guard storytelling.
- Semantic tablists, skip navigation, focus indicators, live regions, reduced-motion rules, and chart table alternatives existed.
- The five-viewport baseline had no horizontal document overflow, console errors, or failed API responses.
- Benchmark loss cases, fallback costs, compression refusals, and production limitations were not hidden.

## Problems found

### Navigation and information architecture

- Eight horizontal destinations formed a clipped mobile rail. Destinations beyond the viewport were technically scrollable but not discoverable.
- Product concepts were divided by implementation history rather than visitor intent: Models, Governance, Context, Trust, and About overlapped in meaning.
- The stable `/demo` route was clear, but the main application did not distinguish public understanding from operator detail strongly enough.

### Landing page

- The hero was visually credible but repeated its four-part workflow in a second strip immediately below.
- The supporting sentence emphasized routing mechanics instead of the complete optimize-route-verify-escalate loop.
- The visualization was a compact trace, but its fallback and verified-response outcome were not explicit.
- Four actions competed without a clear primary and secondary journey.

### Playground

- Cost, latency, output, optimization, format, and quality controls appeared before a first-time visitor ran a request.
- The empty state consumed most of the right pane without previewing the execution sequence.
- The result view exposed valuable evidence but lacked a concise, persistent progress model during execution.
- Cancellation and network-failure copy did not explicitly state cost certainty or response safety.

### Benchmark

- Methodology preceded the decision a visitor came to evaluate.
- Frontier, paired arms, model landscape, proxy panel, credibility metrics, cost decomposition, loss cases, and fixture filters competed at similar visual weight.
- A claim could be read separately from the artifact identity and fallback count.
- The initial responsive screenshot workflow retained scroll depth between pages, producing a misleading blank Benchmark capture.

### Integrations and trust

- Implemented interfaces were scattered between Governance, Models, Diagnostics, and About.
- Models had a dedicated destination, but SDK, OpenAI-compatible, and MCP entry points had no equivalent status overview.
- Integration states such as implemented, configured, healthy, disabled, unavailable, and experimental needed clearer visual separation.

### Visual system

- The graphite/navy direction, cyan intelligence accent, and semantic green/amber/red system were appropriate.
- Repeated borders and similarly weighted panels flattened hierarchy on long pages.
- Several metadata labels were small for repeated reading.
- Motion was restrained, but reduced-motion CSS shortened duration without removing entrance delay; a page could briefly remain at `opacity: 0` after navigation.

## Changes made

- Replaced mobile tab overflow with a modal navigation drawer that traps focus, closes with Escape, closes after selection, and restores focus.
- Rewrote the hero supporting copy around context optimization, lowest-cost capable execution, verification, and quality-driven escalation.
- Added direct proof and playground actions plus secondary benchmark and architecture actions.
- Expanded the hero trace to request, protection/optimization, plan comparison, execution, verification/escalation, and verified response.
- Moved Playground expert controls into a native Advanced settings disclosure.
- Added eight execution stages, reset, cancellation, and explicit safety/cost language for interrupted and failed requests.
- Added an artifact-derived Benchmark claim gate before methodology and charts.
- Bound claim status, modeled reduction, cost per verified success, five fallback count, evidence type, and dataset identity to one superset response.
- Replaced the Models destination label with Integrations and added only repository-shipped OpenAI-compatible, Python, TypeScript, and MCP surfaces.
- Added accessible copy feedback and environment-variable examples without embedded credentials.
- Kept the API-backed model registry and displayed returned health rather than assuming every model is healthy.
- Lazy-loaded Recharts behind local Suspense boundaries while keeping semantic table alternatives in the initial application chunk.
- Removed animation and transition delays under reduced-motion preference.

## Residual UX limits

- The application still uses two URL routes and tab-based product views; it is not a multi-route documentation site.
- Governance and Trust remain separate because both contain working, non-empty operational surfaces.
- Long technical evidence remains intentionally available below the summarized Benchmark view.
- Tooltips were keyboard tested through existing contracts but not independently audited with multiple screen readers.
- The design uses installed Windows typefaces rather than downloading web fonts, avoiding font-network and privacy costs but creating platform variation.
- Live-provider, invoice, customer, and human-rating states cannot be demonstrated because the repository has no such evidence.
