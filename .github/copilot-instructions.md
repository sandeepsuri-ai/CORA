# CORA repository instructions

- Keep FastAPI and MCP transports thin; routing behavior belongs in `backend/app/engine.py`.
- Every cost in mock mode is an estimate and every mock metric must be labeled simulated demo data.
- Include all failed and escalated attempts in token, cost, and latency totals.
- Do not include VS Code Copilot host-model usage in CORA provider savings claims.
- Preserve provider-neutral contracts so Azure adapters can replace mock providers.
- Validate backend changes with Pytest and frontend changes with the TypeScript build and Oxlint.

MCP implementation follows the official Python SDK documentation:

- https://py.sdk.modelcontextprotocol.io/
- https://py.sdk.modelcontextprotocol.io/run/
- https://code.visualstudio.com/docs/copilot/customization/mcp-servers
