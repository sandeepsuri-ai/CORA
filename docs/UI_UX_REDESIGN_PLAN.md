# CORA UI/UX Redesign Plan

Evidence date: 2026-09-19

## Objective

Make CORA understandable within five seconds as the control plane that lowers modeled AI cost while preserving verified quality. The redesign will improve hierarchy, progressive disclosure, responsive navigation, execution storytelling, and evidence comprehension without changing backend contracts, authentication, tenant isolation, benchmark provenance, or stable Judge behavior.

## Non-negotiable product truth

- All default mock cost, token, latency, quality, and savings values remain labeled simulated demo data.
- The eligible 26.78% result is limited to frozen `cora-superset-v1` v1.1.0 after five paid quality-guard fallbacks.
- All attempts, retries, verification, recovery, and fallback costs remain included.
- Unfavorable cases, compression refusals, unavailable integrations, and benchmark limitations remain visible.
- VS Code Copilot host-model usage is excluded from CORA provider economics.
- VAEG remains research-only and absent from the stable product interface.

## Baseline audit

The authoritative baseline was captured with isolated Playwright servers rather than the stale shared `localhost:5173` process.

- Routes: `/` product application and `/demo` deterministic Judge Mode.
- Product views: Overview, Playground, Context, Benchmark, Models, Governance, Trust & plugins, About CORA.
- Judge views: Problem, Decision, Evidence, Trust, Impact.
- Viewports: 1440x900, 1280x720, 1024x768, 768x1024, 390x844.
- Visual artifacts: 65 screenshots in `audit/ui-redesign/screenshots/before/matrix` plus 10 route-level reference captures.
- Browser matrix: 5/5 passed with no page overflow, console errors, or failed API responses.
- Baseline production build: 793,446 aggregate emitted JS/CSS bytes; 1.36 second build in the audit environment.

## UX findings

### Critical hierarchy findings

1. The main navigation is an eight-item horizontal tab rail. It remains technically scrollable on mobile, but hidden destinations and a partially visible label make the information architecture hard to discover.
2. The Playground presents prompt, context, optimization, output, budget, latency, and quality controls before a first-time visitor has run one request.
3. The empty Playground allocates most of the viewport to a passive result panel instead of showing the execution sequence and what will appear after the run.
4. Benchmark evidence is credible but opens with methodology and several competing sections. The primary question, whether CORA reduced cost without violating quality, is not the first visual decision.
5. Evidence labels are accurate but vary in prominence. Simulated provenance must remain visible at page, metric, and result level without relying on tooltips.

### Visual and responsive findings

1. Desktop uses a precise infrastructure aesthetic, but repeated bordered containers and similar visual weights flatten hierarchy.
2. The Overview hero is distinctive, yet the workflow strip repeats its message immediately below the hero.
3. Mobile hero controls and the embedded trace are dense; the tab rail obscures destinations rather than offering a deliberate mobile menu.
4. Mobile Benchmark is readable but slow to scan because long copy, methodology, chart, and evidence controls appear in one continuous column.
5. Typography is credible but several metadata labels and secondary values are smaller than desirable for repeated operational reading.
6. Judge Mode at 1280x720 is presentation-ready. Its quality-guard act is the strongest storytelling surface and should remain stable.

### Accessibility findings

Existing strengths include a skip link, semantic tablists and tabpanels, keyboard tab navigation, live regions, dialog semantics, semantic table alternatives for charts, reduced-motion rules, and tested no-overflow behavior.

Improvements required:

- Replace mobile tab overflow with a keyboard-accessible disclosure/drawer pattern.
- Keep touch targets at least 44x44 CSS pixels.
- Add explicit execution status announcements in Playground.
- Ensure advanced controls have a native disclosure relationship.
- Keep provenance visible as text, not color alone.
- Preserve focus after navigation and restore focus when the mobile menu closes.

## Information architecture

The stable URL surface remains `/` and `/demo`; backend and deep-link contracts do not change. The product view labels will become clearer while preserving testable semantic identities where compatibility requires them.

- Overview: product promise, real control-loop visualization, verified evidence, value and limitations.
- Playground: first-run examples and progressive execution detail.
- Decisions: context optimization and plan reasoning, built from the existing Context view.
- Benchmarks: claim status first, then frontier, decomposition, and workload detail.
- Integrations: implemented interfaces and runtime states, composed from current Governance, Models, and plugin evidence.
- Trust: quality gates, isolation, audit integrity, evidence boundaries, and known limitations.
- Documentation: architecture and existing technical links.
- Judge Demo: unchanged `/demo` route with refined presentation only.

No unfinished research surface will be promoted into this navigation.

## Page inventory

| Surface | Current implementation | Data source | Redesign intent |
| --- | --- | --- | --- |
| App shell | `frontend/src/App.tsx` | health and runtime APIs | Responsive header, desktop nav, mobile menu, persistent provenance |
| Overview | `App.tsx` overview tab | summary, benchmark, superset evidence | Five-second explanation, compact control-loop visual, evidence-first metrics |
| Playground | `App.tsx` playground tab | `/agent/run` | Example-first composer, collapsed advanced controls, progress sequence, result summary |
| Decisions | `App.tsx` context tab plus run plan | `/optimize`, run result | Plain-language candidate/constraint summary with expandable technical evidence |
| Benchmarks | `App.tsx` benchmark tab | benchmark and evidence APIs | Claim gate first, accessible charts/tables, filters and unfavorable cases |
| Integrations | Governance, Models, Diagnostics content | models, plugins, health | Explicit available/configured/enabled/healthy/unavailable/experimental states |
| Trust | Diagnostics and Governance content | audit integrity, policy, evidence | Quality gates, isolation, provenance, limitations, failure semantics |
| Documentation | About and Governance content | static repository-backed copy | Architecture and interface guidance without empty destinations |
| Judge Mode | `frontend/src/JudgeDemo.tsx` | benchmark, evidence, two agent runs | Preserve five acts, selectors, controls, deterministic timing, and bundle isolation |

## Component inventory

### Existing components and patterns

- Application shell and product tablist
- `Metric` evidence tile with keyboard tooltip
- `SectionTitle`
- `FlowStep`
- `ArchitectureNode`
- Playground request composer and result inspector
- Context optimization workbench
- Cost-quality `ScatterChart` with semantic table alternative
- Strategy and workload result tables
- Cost decomposition panel
- Model registry cards
- Governance quota, policy, billing, experiment, and audit panels
- Plugin diagnostics grid
- Auth-required dialog
- Loading skeletons, notices, empty states, and retry actions
- Judge five-act tablist, progress bar, playback controls, trace stages, evidence comparison, quality-guard list

### Components to create or refine

- Responsive `ProductNav` with mobile disclosure and focus restoration
- `EvidenceChip` with standardized Simulated, Replayed, Live, Invoice-reconciled, Measured locally, and Unavailable states
- `ControlLoopVisual` for optimize, route, verify, account, and fallback
- `DisclosurePanel` for advanced Playground and technical evidence
- `ExecutionProgress` with eight understandable stages and an ARIA live status
- `ResultSummary` separating answer, decision, quality, all-attempt cost, and provenance
- `IntegrationState` with non-color state text and icon
- `ClaimGate` that displays eligibility, scope, dataset, policy, and run identity
- `EmptyState`, `ErrorState`, and `RetryState` variants with cost-incurred and response-safety fields

## Visual system changes

- Keep the graphite/navy product identity and cyan intelligence accent.
- Increase contrast between canvas, work surfaces, and evidence callouts without adding glass effects.
- Reduce border frequency and use spacing and background bands for grouping.
- Retain green only for verified outcomes, amber for simulated/pending/escalation, and red for failures or constraint violations.
- Standardize 4, 8, 12, 16, 24, 32, 48, and 64 pixel spacing tokens.
- Use 4-8 pixel radii, restrained elevation, 16/20/24 pixel icon sizes, and 44 pixel minimum interactive targets.
- Keep motion between 100-280 ms and disable nonessential motion under reduced-motion preference.

## Implementation sequence

1. Refine tokens, shell, navigation, focus behavior, and reusable evidence/status primitives.
2. Recompose Overview around the product promise and verified control loop.
3. Simplify Playground defaults, add native advanced disclosure, execution progress, and result hierarchy.
4. Reorder Benchmark around claim eligibility and progressively disclose technical detail.
5. Clarify implemented integration and Trust states without adding unsupported capabilities.
6. Preserve Judge contracts and apply only measured visual/copy refinements.
7. Add or update Playwright coverage for mobile navigation, advanced disclosure, keyboard operation, status announcements, failures, and reduced motion.
8. Run build, Oxlint, full Playwright matrix, artifact consistency checks, and 20 repeated Judge runs.
9. Capture and personally inspect the after-state matrix and publish audit reports.

## File ownership map

Only the lead agent will make edits because the available `Explore` subagent is read-only. This prevents overlapping changes while still using independent read-only audits.

| Workstream | Owner | Files |
| --- | --- | --- |
| UX and information architecture | Lead | `docs/UI_UX_REDESIGN_PLAN.md`, audit reports |
| Design tokens and shell | Lead | `frontend/src/index.css`, `frontend/src/App.css`, `frontend/src/App.tsx` |
| Playground and decisions | Lead | `frontend/src/App.tsx`, `frontend/src/App.css` |
| Judge storytelling | Lead | `frontend/src/JudgeDemo.tsx`, `frontend/src/JudgeDemo.css`, `frontend/src/JudgeDemo.polish.css` |
| Accessibility and QA | Lead | `frontend/e2e/*.spec.ts`, audit reports |
| Independent architecture review | Explore subagent, read-only | Entire frontend; no file ownership or edits |

## Acceptance gates

- Existing API requests and response handling remain compatible.
- Current benchmark artifact values and provenance labels render without hard-coded replacement metrics.
- Main view and Judge view have no horizontal document overflow at all five viewports.
- Playground can be started from an example without opening advanced settings.
- Mobile navigation opens, traps focus, closes with Escape, closes after selection, and restores focus.
- Charts retain semantic table alternatives.
- Keyboard-only Playground and Judge workflows pass.
- Reduced-motion tests pass.
- Browser console and API failure collections remain empty in the healthy path.
- Judge Mode passes at least 20 consecutive repetitions.
- Production build and Oxlint pass; bundle size does not materially regress.
- After-state screenshots demonstrate improved hierarchy and remain evidence-accurate.
