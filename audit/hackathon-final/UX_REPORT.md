# CORA Hackathon UX Report

## Verdict

**PASS for hackathon presentation.**

## Implemented Experience

- First viewport states CORA and “Reduce AI cost without sacrificing verified quality.”
- Three-step Optimize / Route / Verify explanation.
- Direct Judge Mode action.
- Evidence-backed benchmark highlight with visible claim-suppressed status.
- Live playground with quality/cost/latency controls, plan, verification, attempts, recovery, provenance, and all-attempt cost.
- Benchmark methodology, model landscape, loss cases, proxy panel, and per-fixture results.
- Runtime plugin/provider diagnostics with mocked/builtin/adapter, installed, enabled, health, version, capabilities, egress, and fallback states.
- Trust panel with audit-chain state, deterministic gates, privacy/retention, policy version, limitations, and scope digest.
- Unknown-route fallback, loading/error/retry states, keyboard tabs, ARIA tab/tabpanel semantics, focus states, and reduced motion.
- Updated title/metadata/favicon assets.

## Browser Evidence

- Final Playwright: **44 passed, 56 intentional project skips, 0 failed, 0 retries**.
- Exact projects: 1440x900, 1280x720, 1024x768, 768x1024, 390x844.
- Dedicated visual contract checks overview and Judge Mode on every project for console errors, API 5xx responses, and overflow.
- Manual browser capture found no failed API responses or console errors.
- Measured text-line right edges at mobile remained within the layout viewport.
- All eight primary tabs have desktop artifacts; overview and Judge Mode have five-size artifacts under `audit/hackathon-final/artifacts/screenshots`.

## Visual Review

The interface is coherent and technically credible: restrained dark green, white, coral, amber, and teal; compact operational typography; clear status colors; real data density; no decorative cards nested inside cards. Benchmark and diagnostics remain readable at desktop. Mobile converts comparisons and KPI grids to single-column flows with clear hierarchy.

The settled UI uses a short entrance animation and honors reduced-motion preference. Screenshot attempts captured mid-animation once, producing a dim artifact; settled geometry and E2E were unaffected.

## Performance

- Warm local navigation/usable state: 1.64-1.79 s across four measured viewports.
- First cold 1440x900 navigation: 4.51 s, above the suggested 2.5 s target.
- Production bundle built in 1.21 s to isolated output. Largest chunk: charts, 381.53 kB raw / 110.03 kB gzip.

## Remaining UX Risks

- Cold startup can exceed 2.5 s when backend evidence endpoints and browser cache are cold.
- Benchmark pages are intentionally long and dense; mobile requires substantial scrolling.
- No automated axe/Lighthouse audit was available.
- “Simulated demo data” is prominent, but judges must still be told that no live model was called.

## Judge Mode Reliability

Three consecutive live demonstrations completed in 940 ms, 839 ms, and 854 ms. Each produced fresh run IDs, a small-model pass, and a quality-protected escalation with two failed attempts and one successful attempt. Compression and refusal evidence stayed stable.