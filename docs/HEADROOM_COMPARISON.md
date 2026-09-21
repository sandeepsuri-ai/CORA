# CORA and Headroom

Assessment date: 2026-09-17  
Headroom source: <https://github.com/headroomlabs-ai/headroom>

## Summary

Headroom and CORA both reduce the cost of sending work to language models, but they
act at different layers. Headroom primarily reduces context volume. CORA primarily
chooses a model path, verifies each result, escalates when necessary, and enforces
governance constraints.

CORA now covers every compared Headroom feature category and adds model routing,
verification escalation, and governance. This is **100% category overlap**, not a
claim of identical implementation depth, integration breadth, or benchmark parity.

The combined CORA path is:

```text
request -> context optimization -> CORA profile/filter/route -> provider
        -> verification -> bounded escalation -> governed telemetry
```

## Capability comparison

| Capability | Headroom | CORA after this change |
|---|---|---|
| Content routing | JSON, code, prose, images, live zones | JSON tables, logs, prose, AST-equivalent Python, images, message history |
| Reversible compression | Local CCR retrieval with TTL | Process-local retrieval with one-hour TTL |
| Privacy | Local-first compression | Local optimization plus tenant retention and PII redaction |
| MCP | Compress, retrieve, stats | Compression, retrieval, stats, image, memory, learning, routing, benchmark |
| Proxy | Transparent support for multiple provider APIs and agents | OpenAI-compatible automatic history optimization |
| Agent wrappers | Broad CLI/editor support | Generic `cora wrap` plus VS Code MCP agent |
| Code compression | AST-aware, multiple languages | AST-equivalent Python; conservative bypass for unsupported languages |
| Cross-agent memory | Shared memory and deduplication | Project-scoped process-shared memory, dedup, provenance, search |
| Failure learning | Writes learned instruction corrections | Evidence-counted preview and opt-in CLI export |
| Output shaping | Verbosity and reasoning-effort controls | Provider verbosity steering and resume-after-tool effort routing |
| Model routing | Not its central product contract | Expected-path-cost selection across registered tiers |
| Quality control | Compression evaluation | Task verifiers drive escalation or human review |
| Governance | Team deployment controls described | Project policy, quotas, retention, audit, and roles |

## Implemented in CORA

- `optimize_context` is opt-in on `AgentRunRequest`.
- Optimization happens before profiling, filtering, cost prediction, and generation.
- Verification still uses the original request evidence.
- JSON is minified losslessly.
- Consecutive duplicate log lines are summarized while every distinct line remains.
- Prose whitespace is normalized.
- Unsupported source languages are deliberately not rewritten.
- Python source is compacted only when its parsed AST remains equivalent; unsupported
  code is not rewritten.
- Bitmap input can be locally recompressed to WebP when that reduces bytes.
- OpenAI-compatible history and tool output optimization is on by default.
- Shared memory deduplicates content across agent provenance under project scope.
- Failure learning analyzes only persisted CORA telemetry and reports evidence counts.
- The capability manifest reports 100% category coverage and explicitly rejects depth
  and benchmark parity claims.
- Every result reports character-based estimated token reduction and its source.
- Retrieval is disabled for `metadata_only`, redacted for `pii_redacted`, and exact
  for `full` retention.

## Metrics boundary

Headroom's README reports workload-dependent compression and benchmark results.
Those values were not reproduced by this repository and must not be presented as
CORA results. CORA reports only the before/after estimate produced for the submitted
payload. In mock mode, all CORA token, cost, latency, and quality values remain
simulated demo data.

## Production-depth backlog

1. Replace character estimates with provider tokenizers while preserving provenance.
2. Expand AST-backed code transforms beyond Python.
3. Persist reversible content and memory in an encrypted, tenant-scoped TTL store.
4. Add dedicated wrappers for each agent and framework instead of only a generic wrapper.
5. Add a frozen context-compression benchmark with answer-equivalence evaluation.

The current implementation intentionally favors explainability and privacy over an
aggressive reduction ratio.