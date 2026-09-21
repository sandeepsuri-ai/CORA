# CORA C1-C3 Integration Evidence

**Date:** 2026-09-18  
**Scope:** C1 Python SDK, C2 TypeScript SDK, C3 supported OpenAI/MCP conformance  
**Status:** Verified

## Delivered

- Python sync/async SDK with auth, timeout, cooperative cancellation, typed errors,
  route/run/optimize/restore/verify/history/stats, Chat Completions, and Responses SSE.
- TypeScript Fetch API SDK for Node/browser with the same stable surface,
  `AbortSignal`, timeout coverage through body consumption, and incremental SSE parsing.
- Python wheel packaging with PEP 561 metadata; TypeScript ESM package declarations.
- Uniform FastAPI error envelopes, governed/audited no-generation route preview,
  Chat Completions usage-stream semantics, tool-call context preservation, and
  Responses text/tool output plus typed terminal events.
- MCP 2.2 schemas with bounds and safety annotations, API-key auth, sanitized
  `ToolError` results, canonical run/optimize/route/verify/restore/stats tools, and
  retained compress/retrieve aliases.

## Verification

| Gate | Result |
|---|---|
| Backend collection/execution | 291 collected; 291 passed |
| Backend coverage | 91.44%; 5,853 statements, 501 missed |
| Backend warning | One upstream Starlette/AnyIO deprecation warning |
| Python SDK | 9 passed; compileall clean |
| Python wheel | Built; contains `cora_sdk/__init__.py` and `cora_sdk/py.typed` |
| TypeScript SDK | Build clean; 8 Node tests passed |
| TypeScript production audit | 0 vulnerabilities |
| Frontend | Build/lint clean; production audit 0 vulnerabilities |
| Playwright | 23 passed; 9 intentional project skips |
| Frozen context evidence | Reproducibility check passed |
| Python dependencies | `pip check` passed |
| Compose and whitespace | Configuration and `git diff --check` passed |

All backend provider results remain local mock-mode evidence. Cost, token, latency,
and quality values produced in mock mode are simulated demo data. No live provider
call was made, and VS Code Copilot host-model usage is excluded from CORA claims.

## Independent Audit

The read-only audit found no Critical blocker. Its route-preview audit observation
and missing async stream-cancellation test were fixed. Four reported High issues
were disproved against current code or runtime evidence: TypeScript wildcard
exports include errors/types, MCP retrieval URL-encodes IDs, the built wheel includes
`py.typed`, and `httpx.iter_lines()` passed a CRLF/network-chunk split test.

## Compatibility Boundary

CORA implements and tests the documented Chat Completions and Responses subset;
it does not claim universal parity with every OpenAI field or event variant.
Unsupported fields are ignored under the current Pydantic compatibility policy.
Responses streaming begins after CORA's verified run completes, so provider errors
occur before the SSE response starts; client/network failures during consumption
surface as typed SDK transport errors or premature stream termination.