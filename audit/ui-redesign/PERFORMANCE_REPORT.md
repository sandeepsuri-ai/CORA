# CORA UI Redesign Performance Report

Evidence date: 2026-09-19

## Summary

The redesign added mobile navigation, execution-progress UI, integration examples, claim-gate UI, and associated styles while keeping aggregate emitted assets within a small 2.6% increase. Recharts was moved out of the initial app route into an on-demand chunk, materially reducing initial route transfer and preserving the chart-free Judge bundle.

## Before and after

| Measure | Before | After | Change |
| --- | ---: | ---: | ---: |
| Aggregate emitted JS + CSS | 793,446 bytes | 814,431 bytes | +20,985 bytes / +2.6% |
| Initial app route, pre-split redesign checkpoint | 679.71 kB raw / 195.65 kB gzip | 295.89 kB raw / 87.05 kB gzip | -56.5% raw / -55.5% gzip |
| Judge route | Within 235/75 kB budget | 225.41 kB raw / 70.92 kB gzip | Pass |
| Chart bundle | Eager on app route | 384.25 kB raw / 110.21 kB gzip, deferred | Improved loading boundary |
| Production build duration | 1.36 s baseline audit | 1.24 s final confirmation | Environment-local only |

The pre-split route value is a redesign checkpoint captured immediately before chart extraction, not a pristine historical baseline. The aggregate before value is the authoritative baseline build captured before frontend edits.

## Usable-state timing

Final Playwright release run at 1280x720:

- `/`: 752 ms to asserted usable tabpanel state.
- `/demo`: 584 ms to asserted usable proof action.
- Budget: 5,000 ms.

No matching usable-state timing was captured from the pre-edit source, so no unsupported before/after latency delta is claimed.

## Loading strategy

- `App` and `JudgeDemo` remain route-level lazy modules.
- `BenchmarkCharts` is now a separate dynamic chunk.
- Local Suspense boundaries keep headings, claim status, methodology, and semantic tables available while chart code loads.
- `/demo` does not load Recharts or D3 modules.
- Loading skeletons and status text remain non-blocking and reduced-motion compatible.

## Runtime observations

- No browser console errors in the full five-viewport matrix.
- No failed API responses in the healthy matrix.
- No horizontal document overflow at the five required viewports.
- No long animation or scroll hijacking was introduced.
- Reduced-motion navigation no longer retains delayed opacity-zero frames.

## Final assets

- JavaScript: 707,755 bytes.
- CSS: 106,676 bytes.
- Total JS + CSS: 814,431 bytes.
- Initial app route: 295.89 kB raw / 87.05 kB gzip.
- Judge route: 225.41 kB raw / 70.92 kB gzip.
- Deferred chart chunk: 384.25 kB raw / 110.21 kB gzip.

## Limits

- These are local build and Playwright measurements, not production RUM or Lighthouse field data.
- Aggregate emitted bytes increased because the redesign added working UI and tests; the initial route improved by deferring charts.
- The application still fetches dashboard datasets together on startup; endpoint-level progressive data loading is a future optimization.
- No network-throttled mobile trace or Core Web Vitals field measurement was available.
