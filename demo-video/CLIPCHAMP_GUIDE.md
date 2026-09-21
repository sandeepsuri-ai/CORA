# Microsoft Clipchamp Assembly Guide

## Project Setup

1. Open Microsoft Clipchamp with the authorized Microsoft work account.
2. Create a 16:9 project named `CORAHackathonDemo2026`.
3. Import the eight numbered WebM clips, `CORANarrationDraft.wav` or the approved natural-voice replacement, and `captions/CORADemo.srt`.
4. Keep the project at 1920x1080 and 30 fps.

## Timeline

| Timeline | Source | Edit |
| --- | --- | --- |
| 0:00-0:10 | `01WebsiteOverview.webm` | Start at 4.4 s; use 10 s of the redesigned hero and execution path. |
| 0:10-0:30 | `02LiveVerifiedRequest.webm` | Start at 12 s; use the routing state and completed result, then hold the result to 0:30. |
| 0:30-0:48 | `03QualityEscalation.webm` | Start at 11 s; retain the two-call summary and failed/passed attempt receipt. |
| 0:48-1:03 | `04LiveContextOptimization.webm` | Start at 14 s and hold the returned optimizer metrics. |
| 1:03-1:20 | `05BenchmarkAndGovernance.webm` | Start at 16 s; clean cut from redesigned in-app Benchmark evidence to Governance, then hold Governance. |
| 1:20-1:32 | `06Integrations.webm` | Start at 8 s with all four interfaces and SDK examples visible. |
| 1:32-1:43 | `07VSCodeMCPAgent.webm` | Use the privacy-cropped proof with a subtle horizontal pan; hold `tools: [cora/*]`. |
| 1:43-1:55 | `08ProductClose.webm` | Start at 3.48 s; keep the focused `Run the live demo` action and redesigned commercial value proposition. |

Use clean cuts. Avoid flashy transitions, decorative cards, and stock footage.

## Narration and Captions

1. Prefer the user's natural voice. The current timing draft uses standard Microsoft Zira Desktop and is documented in `NARRATION_DRAFT.md`.
2. Keep narration dominant; music is optional and should be omitted unless it improves clarity.
3. Import `CORADemo.srt`; compare every cue with `TRANSCRIPT.txt`.
4. Keep captions at a compact broadcast size, two lines maximum, with strong outline and lower title-safe placement.
5. Verify pronunciation of CORA, MCP, inference, escalation, simulated, and verified.

## Export and Validation

1. Export 1080p MP4 using H.264 video and AAC audio.
2. Target approximately 4 Mbps video and 192 kbps audio while remaining below 100 MB.
3. Rename exactly to `CORAHackathonDemo2026.mp4`.
4. Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\demo-video\validate-video.ps1 -Path .\demo-video\exports\CORAHackathonDemo2026.mp4
```

5. Reject any export above 120.000 seconds. Target exactly 115 seconds.
6. Review once with audio, once muted with captions, and once at full resolution for privacy and evidence accuracy.
