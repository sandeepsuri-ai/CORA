import assert from 'node:assert/strict'
import test from 'node:test'

import { CoraAbortError, CoraClient, RateLimitError } from '../src/index.js'

test('sends API-key auth and preserves unknown response fields', async () => {
  const client = new CoraClient({
    apiKey: 'secret',
    fetch: async (input, init) => {
      assert.equal(input, 'http://localhost:8000/api/v1/agent/run')
      assert.equal(new Headers(init?.headers).get('X-API-Key'), 'secret')
      assert.equal(JSON.parse(String(init?.body)).prompt, 'Classify this')
      return Response.json({ run_id: 'run-1', status: 'COMPLETED', future_field: { v: 2 } })
    },
  })

  const result = await client.run({ prompt: 'Classify this' })
  assert.deepEqual(result.future_field, { v: 2 })
})

test('maps structured retryable errors', async () => {
  const client = new CoraClient({
    fetch: async () => Response.json(
      { code: 'QUOTA_EXCEEDED', message: 'Budget exhausted', retryable: true },
      { status: 429 },
    ),
  })

  await assert.rejects(client.health(), (error: unknown) => {
    assert.ok(error instanceof RateLimitError)
    assert.equal(error.code, 'QUOTA_EXCEEDED')
    assert.equal(error.retryable, true)
    return true
  })
})

test('parses split SSE chunks until DONE', async () => {
  const encoder = new TextEncoder()
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(encoder.encode('data: {"choices":[{"delta":{"content":"hel'))
      controller.enqueue(encoder.encode('lo"}}]}\n\ndata: [DONE]\n\n'))
      controller.close()
    },
  })
  const client = new CoraClient({ fetch: async () => new Response(stream) })

  const events = []
  for await (const event of client.streamChatCompletions({ messages: [{ role: 'user', content: 'Hi' }] })) {
    events.push(event)
  }

  assert.equal(events.length, 1)
  assert.equal(((events[0]?.choices as Array<{ delta: { content: string } }>)[0]?.delta.content), 'hello')
})

test('propagates caller cancellation as a typed error', async () => {
  const controller = new AbortController()
  const client = new CoraClient({
    fetch: (_input, init) => new Promise((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))
    }),
  })
  const pending = client.health({ signal: controller.signal })
  controller.abort()

  await assert.rejects(pending, CoraAbortError)
})

test('keeps cancellation active while consuming a stream', async () => {
  const caller = new AbortController()
  let streamController: ReadableStreamDefaultController<Uint8Array>
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      streamController = controller
    },
  })
  const client = new CoraClient({
    fetch: async (_input, init) => {
      init?.signal?.addEventListener('abort', () => streamController.error(new DOMException('Aborted', 'AbortError')))
      return new Response(stream)
    },
  })

  const consume = async () => {
    for await (const _event of client.streamChatCompletions(
      { messages: [{ role: 'user', content: 'Hi' }] },
      { signal: caller.signal },
    )) {
      // No event is expected before cancellation.
    }
  }
  const pending = consume()
  caller.abort()

  await assert.rejects(pending, CoraAbortError)
})

test('rejects ambiguous authentication', () => {
  assert.throws(
    () => new CoraClient({ apiKey: 'key', bearerToken: 'token' }),
    /either apiKey or bearerToken/,
  )
})

test('verify, runs, and stats use stable endpoints', async () => {
  const seen: string[] = []
  const client = new CoraClient({
    fetch: async (input) => {
      const url = new URL(String(input))
      seen.push(url.pathname)
      return Response.json(url.pathname === '/api/v1/runs' ? [] : { ok: true })
    },
  })

  await client.verify({ task_type: 'classification', candidate: { label: 'ok' } })
  await client.route({ prompt: 'Classify this' })
  await client.runs({ limit: 5, status: 'COMPLETED' })
  await client.getRun('run/unsafe')
  await client.stats()

  assert.deepEqual(seen, [
    '/api/v1/evaluate',
    '/api/v1/route',
    '/api/v1/runs',
    '/api/v1/runs/run%2Funsafe',
    '/api/v1/context/stats',
  ])
})

test('parses Responses API event streams', async () => {
  const encoder = new TextEncoder()
  const body = [
    'event: response.created\ndata: {"type":"response.created"}\n\n',
    'event: response.completed\ndata: {"type":"response.completed"}\n\n',
  ]
  const client = new CoraClient({
    fetch: async () => new Response(new ReadableStream<Uint8Array>({
      start(controller) {
        for (const chunk of body) controller.enqueue(encoder.encode(chunk))
        controller.close()
      },
    })),
  })

  const events = []
  for await (const event of client.streamResponse({ model: 'cora-auto', input: 'Hi' })) {
    events.push(event.type)
  }

  assert.deepEqual(events, ['response.created', 'response.completed'])
})