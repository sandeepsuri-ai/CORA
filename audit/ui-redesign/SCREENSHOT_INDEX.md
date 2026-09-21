# CORA UI Redesign Screenshot Index

Evidence date: 2026-09-19

## Counts

- Baseline authoritative matrix: 65 PNG files.
- Final authoritative matrix: 65 PNG files.
- Additional final experiment screenshot: 1 PNG file.
- Required viewports: 5/5.
- Product views per viewport: 8.
- Judge acts per viewport: 5.

## Locations

- Baseline matrix: `audit/ui-redesign/screenshots/before/matrix/`
- Baseline route references: `audit/ui-redesign/screenshots/before/`
- Final matrix: `audit/ui-redesign/screenshots/after/`

## Viewport mapping

| Project suffix | Viewport |
| --- | --- |
| `desktop-wide` | 1440x900 |
| `desktop-edge` | 1280x720 |
| `tablet-landscape` | 1024x768 |
| `tablet-portrait` | 768x1024 |
| `mobile-edge` | 390x844 |

## Product view filenames

Each viewport contains:

- `overview.png`
- `playground.png`
- `context.png`
- `benchmark.png`
- Before: `models.png`; after: `integrations.png`
- `governance.png`
- `trust-and-plugins.png`
- `about-cora.png`

## Judge filenames

Each viewport contains:

- `judge-act-1.png` - Problem
- `judge-act-2.png` - Decision
- `judge-act-3.png` - Evidence
- `judge-act-4.png` - Trust and quality guard
- `judge-act-5.png` - Impact

## Naming convention

Final matrix files use:

`viewport-polish-...-{project}__{view}.png`

The long test prefix preserves direct traceability to the Playwright project and test that produced the image.

## Review notes

- The final 390x844 Benchmark image was regenerated after fixing reduced-motion entrance delay.
- The final 390x844 Playground image was regenerated after correcting example-button and context-toggle contrast.
- The after directory includes one extra desktop experiment screenshot from the full E2E suite; it is not counted in the 65-image viewport matrix.
