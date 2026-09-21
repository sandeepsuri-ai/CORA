# CORA Accessibility Report

Evidence date: 2026-09-19

Target: WCAG 2.2 AA for the redesigned frontend.

## Result

No critical accessibility blocker was found in the automated keyboard, semantic, responsive, reduced-motion, console, or API checks. This is an engineering conformance review, not an external accessibility certification.

## Implemented and verified

| Requirement | Implementation | Evidence |
| --- | --- | --- |
| Landmarks and headings | Header, navigation, main tabpanel, labeled regions, ordered execution stages, semantic headings | Playwright role and heading assertions |
| Skip navigation | Visible-on-focus skip link to main content | Existing application contract retained |
| Desktop keyboard navigation | Arrow Left/Right, Home, and End move and select tabs | `performance-accessibility.spec.ts` |
| Mobile navigation | Modal backdrop, focus trap, Escape close, close after selection, focus restoration | `viewport-polish.spec.ts` mobile test |
| Judge keyboard flow | Five-act tablist plus keyboard proof controls | `judge-final-polish.spec.ts` |
| Dialog semantics | Authentication gate uses dialog role, modal state, label, and autofocus | Source review and existing E2E coverage |
| Form labels | Prompt, context, optimization, quality, budget, latency, format, and output limits remain labeled | Playground tests use accessible labels |
| Progressive disclosure | Native `details` and `summary` expose Advanced settings without custom ARIA | Desktop and mobile Playground checks |
| Status announcements | Dashboard load state, execution progress, ROI output, copy feedback, and Judge progress use text/live state | Source review and Playwright assertions |
| Non-color state | Available, Configured, Healthy, Unavailable, Passed, Failed, Eligible, and Suppressed are written as text | Visual review and role assertions |
| Chart alternatives | Cost-quality frontier and strategy chart retain semantic tables | `main-polish.spec.ts` |
| Reduced motion | Animation duration, iteration, delay, transition duration, and transition delay collapse under preference | Dashboard and Judge reduced-motion tests |
| Touch targets | Mobile menu is 44x44; major actions and drawer destinations are at least 44px high | CSS review and rendered screenshot inspection |
| Responsive reading order | Composer precedes result, claim summary precedes methodology, integration status precedes code | Five-viewport visual matrix |
| Error safety | Cancellation/network copy states cost certainty and whether any response is safe to use | Playground source and failure tests |

## Defect found and fixed

Reduced-motion CSS originally shortened entrance animation duration but retained a 120 ms delay. An immediate screenshot after mobile navigation could capture the Benchmark panel at `opacity: 0`. The reduced-motion rule now removes animation and transition delays as well as shortening duration. The corrected 390x844 Benchmark screenshot was inspected directly.

## Automated evidence

- Focused accessibility, performance, and viewport run: 12 passed, 4 intentional project skips.
- Full frontend run after the reduced-motion correction: 32 passed, 8 intentional project skips, zero failures.
- Focused Playground and mobile matrix after the final contrast correction: 6 passed, 2 intentional project skips, zero console, API, or overflow findings.
- No browser console errors or failed API responses in the healthy viewport matrix.
- No horizontal document overflow at 390x844, 768x1024, 1024x768, 1280x720, or 1440x900.

Intentional project skips prevent desktop-only stateful tests from running redundantly in every viewport; they are not counted as passes.

## Manual visual review

Reviewed Overview, Playground, Benchmark, Integrations, and Judge quality-guard views at representative desktop and mobile sizes. No incoherent overlap, clipped heading, unreadable chart frame, or color-only status was accepted. The mobile Benchmark blank-frame defect was rejected and repaired before approval.

## Remaining accessibility limits

- No external screen-reader audit was performed with NVDA, JAWS, or VoiceOver.
- No automated contrast scanner was available in the repository; token contrast and rendered states were reviewed manually.
- Tooltips retain keyboard focus behavior, but were not tested across multiple screen-reader/browser combinations.
- Native `details` behavior can vary slightly by browser, although the supported Edge path passed.
