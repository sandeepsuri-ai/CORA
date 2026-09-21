# CORA UI Design System

## Product Direction

CORA uses one dark infrastructure theme. The visual hierarchy favors evidence, operational state, and comparison over decoration. Product claims must remain coupled to their source and eligibility gate.

## Tokens

| Role | Token | Value |
| --- | --- | --- |
| Canvas | `--canvas` | `#050a12` |
| Surface | `--paper` | `#0b1628` |
| Raised surface | `--panel-raised` | `#12233b` |
| Primary text | `--text` | `#edf5ff` |
| Secondary text | `--muted` | `#94a8c2` |
| Border | `--line` | `#1f3552` |
| Intelligence | `--blue`, `--cyan` | `#38bdf8`, `#67e8f9` |
| Verified | `--green` | `#39d39f` |
| Uncertain | `--amber` | `#f5bd4f` |
| Failed | `--coral` | `#fb7185` |

Typography uses Bahnschrift for display, Aptos/Trebuchet for interface copy, and Cascadia Code for evidence identifiers and numeric provenance. Letter spacing remains zero except short uppercase metadata labels.

Spacing follows a 4 px base rhythm. Common gaps are 8, 12, 16, 24, 32, and 48 px. Cards use 4-8 px radii; data tables and workflow bands avoid decorative nesting. Shadows are limited to `--shadow-sm` for surfaces and `--shadow-md` for primary overlays.

## Status Semantics

Color never carries status alone. Every state includes text such as `PASS`, `FAIL`, `Unavailable`, `Quality gate passed`, or `Quality claim suppressed`.

- Green: verified, eligible, healthy.
- Cyan/blue: intelligence, routing, neutral measured data.
- Amber: simulated estimates, uncertainty, unavailable evidence, added overhead.
- Red: failures, rejected cases, negative deltas.

Positive savings appear only when verified requests exist, CORA cost is below baseline, and the artifact quality gate allows the claim. Cost-increasing components always render as positive costs.

## Evidence Components

Executive metrics include a definition, evidence source, and time context. Tooltip triggers are keyboard-focusable buttons. Loading states use non-text skeletons with live-region status; absent evidence renders `Unavailable` with an explanation.

Charts require a semantic table alternative. Filters expose only fields present in the API contract; unsupported per-fixture compression decisions are visibly disabled and explained. Mock-mode cost, quality, token, and latency values are labeled simulated demo data.

## Interaction And Motion

Primary commands use cyan fill; secondary commands use bordered navy surfaces; navigation-style text actions are underlined. Motion is limited to short entrance, hover, and loading transitions. `prefers-reduced-motion` reduces animations and transitions to near-zero duration.

## Responsive Rules

The supported validation viewports are 390×844, 768×1024, 1024×768, 1280×720, and 1440×900. Layouts collapse from four columns to two and then one. Wide semantic tables scroll inside their own labeled container; the document itself must not scroll horizontally. Fixed-format controls use stable grid tracks and `min-width: 0` to prevent content-driven expansion.