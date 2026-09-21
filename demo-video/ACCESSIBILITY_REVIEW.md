# Accessibility Review

## Pre-Assembly Assessment

| Requirement | Package status | Final-cut check |
| --- | --- | --- |
| Meaningful actions described in narration | Pass | Confirm spoken action matches the visible state |
| No information conveyed by color alone | Pass in plan/assets | Verify PASS/FAIL and icons remain visible |
| Strong contrast | Pass in website and caption styling | Check final product frames and captions at 100% |
| Readable text | Pass in asset specification | Minimum 42 px overlays; 32 px disclosures |
| Limited text per frame | Pass | Do not add extra explanatory copy in Clipchamp |
| Sufficient reading time | Pass in 1:55 timeline | Confirm live result holds match storyboard |
| Accurate captions | SRT/VTT prepared | Compare exported captions word-for-word |
| Logical visual order | Pass | Product action precedes result and evidence |
| Reduced-motion sensitivity | Pass in edit plan | No flashing; only cuts and 0.15-0.30 s dissolves |
| Audio clarity | Technical pass | -20.4 LUFS integrated, -5.5 dBTP, no clipping; standard Microsoft synthetic voice |

## Caption Quality Rules

- Two lines maximum and approximately 42 characters per line where practical.
- Sentence case, punctuation, and numbers must match the narration.
- Keep captions on screen long enough to read; do not place captions over key evidence.
- Caption `MCP` as letters, not as a guessed word.
- Caption `26.78 percent` exactly as spoken.
- Do not caption meaningful non-speech audio unless music or sound effects are added; if music is used, add `[soft instrumental music]` only where useful.

## Audio Description Coverage

The narration explicitly states:

- what CORA is and whom it serves;
- that a lower-cost model is selected and verified;
- that context moves from 459 to 288 tokens;
- that the cheaper candidate fails the quality floor;
- that the failed attempt and its cost remain counted;
- that CORA executes a fallback and returns a verified answer;
- that the 26.78% result is modeled from a frozen simulated benchmark.

No essential meaning depends only on cursor movement, animation, chart shape, or color.

## Final Manual Accessibility Pass

1. Watch with audio only and answer the six reviewer questions in `STORYBOARD.md`.
2. Watch muted with captions and confirm the same story remains understandable.
3. Check captions at normal playback speed; fix overlaps and three-line wraps.
4. Check at 1920x1080 and a smaller player window for clipping.
5. Verify text contrast with a WCAG contrast checker where overlays were changed.
6. Ask one independent reviewer, including a keyboard or screen-reader user if available, to report unclear moments.

## Export Review

- Burned captions use a white 42-46 px equivalent face with an opaque black outline and a lower title-safe placement.
- Representative frames from the opening, product trace, fallback, evidence, integrations, and close were visually checked at 1920x1080.
- The SRT and VTT each contain 26 ordered, non-overlapping cues from 0:00 to 1:55, with no more than two lines and an exact transcript match.
- An independent reviewer understood the core product, audience, workflow, evidence boundary, and value from reduced contact sheets. Final approval still requires one human full-resolution playback because contact-sheet review cannot judge caption timing reliably.

**Approval:** Conditional on one human full-resolution playback. Confirm audio and platform-generated captions again after Innovation Studio processing.