# CORA Python SDK

Typed sync and async clients for CORA's stable inference, routing, context,
verification, run-history, and OpenAI-compatible surfaces.

```python
from cora_sdk import CoraClient

with CoraClient("http://localhost:8000", api_key="...") as cora:
    route = cora.route({"prompt": "Classify this support ticket"})
    result = cora.run({"prompt": "Classify this support ticket"})
```

Use `AsyncCoraClient` for cooperative cancellation. Chat Completions and Responses
streams are iterators of decoded SSE payloads. Unknown response fields remain in
the returned dictionaries for forward compatibility. SDK clients do not retry
automatically; use the typed error's `retryable` flag with an application-specific
idempotency policy.