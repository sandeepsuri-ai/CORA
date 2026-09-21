# CORA TypeScript SDK

Typed, dependency-free Fetch API client for Node and browsers.

```typescript
import { CoraClient } from '@cora-ai/sdk'

const cora = new CoraClient({ baseUrl: 'http://localhost:8000', apiKey: '...' })
const route = await cora.route({ prompt: 'Classify this support ticket' })
const result = await cora.run({ prompt: 'Classify this support ticket' })
```

Every method accepts an `AbortSignal` and optional timeout. Chat Completions and
Responses streams are async iterables of decoded SSE payloads. Response interfaces
allow unknown fields for forward compatibility. The SDK does not retry implicitly;
applications can use `CoraApiError.retryable` with operation-specific idempotency.