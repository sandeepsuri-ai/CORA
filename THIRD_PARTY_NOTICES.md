# Third-Party Integration Notices

CORA does not copy or bundle the projects below in its core distribution. Phase B
provides disabled-by-default interoperability boundaries. Installing or distributing
an optional dependency requires retaining its upstream license and notices and
reviewing the selected release's transitive dependencies.

| Integration | Upstream | License boundary used by CORA |
|---|---|---|
| LLMLingua | Microsoft/LLMLingua | MIT; optional runtime import |
| LiteLLM | BerriAI/litellm | MIT OSS surface only; `enterprise/` excluded |
| TruLens | truera/trulens | MIT; optional runtime import |
| Semantic Router | aurelio-labs/semantic-router | MIT; optional runtime import |
| OpenTelemetry | open-telemetry | Apache-2.0; protocol-compatible HTTP/JSON export |
| Headroom | Otherbranch/Headroom | Apache-2.0; external benchmark process only |

Headroom is not linked, vendored, or registered as a CORA production plugin. Its
worker manifest requires preserving upstream LICENSE/NOTICE and applicable
modification notices when the upstream package is distributed.