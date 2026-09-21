# CORA Live Recording Shot List

## Recording Setup

1. Confirm `https://coratoken.azurewebsites.net/`, `/app`, and `/demo` are healthy before recording.
2. Use Microsoft Edge at 1920x1080. Capture web content only; exclude browser chrome and the desktop.
3. Use sanitized prompts and a unique ticket/context marker to prevent cache hits.
4. Require real completion states before accepting a take. The hard scene must show more than one attempt.
5. Capture the real VS Code agent definition only after privacy cropping unrelated tabs and identities.

## Final Raw Inventory

| File | Duration | Live content | Acceptance check |
| --- | ---: | --- | --- |
| `01WebsiteOverview.webm` | 14.400 s | Redesigned commercial hero and animated execution path | Website is crisp; policy threshold, verified outcome, and benchmark label visible |
| `02LiveVerifiedRequest.webm` | 24.320 s | Prompt typed in Playground and submitted | Completed result, quality, tokens, latency, cost, baseline comparison |
| `03QualityEscalation.webm` | 30.080 s | Hard request with unique context | Two provider calls; small fails; medium passes; failed-attempt cost retained |
| `04LiveContextOptimization.webm` | 23.680 s | JSON optimization button and returned result | JSON detected; balanced optimizer; information risk; 290→162 tokens; reversible policy |
| `05BenchmarkAndGovernance.webm` | 27.440 s | In-app Benchmark, then live Governance | 26.8%, five fallbacks, artifact v1.1.0, policy and estimated billing posture |
| `06Integrations.webm` | 24.840 s | Integrations and provider registry | OpenAI-compatible API, Python SDK, TypeScript SDK, MCP, healthy model tiers |
| `07VSCodeMCPAgent.webm` | 10.440 s | Real privacy-cropped VS Code agent definition | `name: CORA`, `tools: [cora/*]`, user-invocable, no private tabs or accounts |
| `08ProductClose.webm` | 15.480 s | Redesigned commercial hero and focused live-demo action | Simulation boundary and final call to action remain readable |

All eight source clips are VP8 WebM, 1920x1080, 25 fps, silent, and sanitized. The final master is normalized to 30 fps H.264/AAC MP4.

## Retake Triggers

Discard a take if it contains a cache hit in the escalation scene, a missing result, stale evidence, console error, notification, account identity, email, credential, API token, internal URL, local path, terminal, unrelated VS Code tab, unreadable text, or unsupported claim.
