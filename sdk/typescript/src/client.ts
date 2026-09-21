import {
  AuthenticationError,
  AuthorizationError,
  ConflictError,
  CoraAbortError,
  CoraApiError,
  CoraConnectionError,
  CoraTimeoutError,
  NotFoundError,
  RateLimitError,
  ValidationError,
} from './errors.js'
import { parseSseStream } from './streaming.js'
import type {
  AgentRunRequest,
  AgentRunResponse,
  ChatCompletionRequest,
  ContextOptimizeRequest,
  ContextOptimizeResponse,
  ContextRestoreResponse,
  EvaluateRequest,
  JsonObject,
  RequestOptions,
} from './types.js'

export interface CoraClientOptions {
  baseUrl?: string
  apiKey?: string
  bearerToken?: string
  timeoutMs?: number
  fetch?: typeof fetch
}

export class CoraClient {
  readonly baseUrl: string
  private readonly headers: Record<string, string>
  private readonly timeoutMs: number
  private readonly fetcher: typeof fetch

  constructor(options: CoraClientOptions = {}) {
    if (options.apiKey && options.bearerToken) {
      throw new TypeError('Configure either apiKey or bearerToken, not both.')
    }
    this.baseUrl = (options.baseUrl ?? 'http://localhost:8000').replace(/\/+$/, '')
    this.timeoutMs = options.timeoutMs ?? 30_000
    this.fetcher = options.fetch ?? globalThis.fetch
    if (!this.fetcher) throw new TypeError('A Fetch API implementation is required.')
    this.headers = { Accept: 'application/json', 'Content-Type': 'application/json' }
    if (options.apiKey) this.headers['X-API-Key'] = options.apiKey
    if (options.bearerToken) this.headers.Authorization = `Bearer ${options.bearerToken}`
  }

  health(options?: RequestOptions): Promise<JsonObject> {
    return this.request('/api/v1/health', {}, options)
  }

  models(options?: RequestOptions): Promise<JsonObject[]> {
    return this.request('/api/v1/models', {}, options)
  }

  capabilities(options?: RequestOptions): Promise<JsonObject> {
    return this.request('/api/v1/capabilities', {}, options)
  }

  run(payload: AgentRunRequest, options?: RequestOptions): Promise<AgentRunResponse> {
    return this.request('/api/v1/agent/run', { method: 'POST', body: JSON.stringify(payload) }, options)
  }

  route(payload: AgentRunRequest, options?: RequestOptions): Promise<JsonObject> {
    return this.request('/api/v1/route', { method: 'POST', body: JSON.stringify(payload) }, options)
  }

  optimizeContext(payload: ContextOptimizeRequest, options?: RequestOptions): Promise<ContextOptimizeResponse> {
    return this.request('/api/v1/context/optimize', { method: 'POST', body: JSON.stringify(payload) }, options)
  }

  retrieveContext(compressionId: string, options?: RequestOptions): Promise<JsonObject> {
    return this.request(`/api/v1/context/retrieve/${encodeURIComponent(compressionId)}`, {}, options)
  }

  restoreContext(referenceIds: string[], options?: RequestOptions): Promise<ContextRestoreResponse> {
    return this.request(
      '/api/v1/context/restore',
      { method: 'POST', body: JSON.stringify({ reference_ids: referenceIds }) },
      options,
    )
  }

  verify(payload: EvaluateRequest, options?: RequestOptions): Promise<JsonObject> {
    return this.request('/api/v1/evaluate', { method: 'POST', body: JSON.stringify(payload) }, options)
  }

  runs(
    filters: { limit?: number; taskType?: string; status?: string } = {},
    options?: RequestOptions,
  ): Promise<JsonObject[]> {
    const query = new URLSearchParams()
    if (filters.limit !== undefined) query.set('limit', String(filters.limit))
    if (filters.taskType !== undefined) query.set('task_type', filters.taskType)
    if (filters.status !== undefined) query.set('status', filters.status)
    const suffix = query.size ? `?${query}` : ''
    return this.request(`/api/v1/runs${suffix}`, {}, options)
  }

  getRun(runId: string, options?: RequestOptions): Promise<JsonObject> {
    return this.request(`/api/v1/runs/${encodeURIComponent(runId)}`, {}, options)
  }

  stats(options?: RequestOptions): Promise<JsonObject> {
    return this.request('/api/v1/context/stats', {}, options)
  }

  chatCompletions(payload: ChatCompletionRequest, options?: RequestOptions): Promise<JsonObject> {
    return this.request(
      '/v1/chat/completions',
      { method: 'POST', body: JSON.stringify({ ...payload, stream: false }) },
      options,
    )
  }

  async *streamChatCompletions(
    payload: ChatCompletionRequest,
    options?: RequestOptions,
  ): AsyncGenerator<JsonObject> {
    const request = this.prepareRequest(options)
    try {
      const response = await this.fetcher(`${this.baseUrl}/v1/chat/completions`, {
        method: 'POST',
        body: JSON.stringify({ ...payload, stream: true }),
        headers: this.headers,
        signal: request.signal,
      })
      await raiseForResponse(response)
      if (!response.body) throw new CoraConnectionError('CORA API returned an empty stream.')
      yield* parseSseStream(response.body)
    } catch (error) {
      this.raiseTransportError(error, request, options)
    } finally {
      request.cleanup()
    }
  }

  createResponse(payload: JsonObject, options?: RequestOptions): Promise<JsonObject> {
    return this.request('/v1/responses', { method: 'POST', body: JSON.stringify(payload) }, options)
  }

  async *streamResponse(payload: JsonObject, options?: RequestOptions): AsyncGenerator<JsonObject> {
    const request = this.prepareRequest(options)
    try {
      const response = await this.fetcher(`${this.baseUrl}/v1/responses`, {
        method: 'POST',
        body: JSON.stringify({ ...payload, stream: true }),
        headers: this.headers,
        signal: request.signal,
      })
      await raiseForResponse(response)
      if (!response.body) throw new CoraConnectionError('CORA API returned an empty stream.')
      yield* parseSseStream(response.body)
    } catch (error) {
      this.raiseTransportError(error, request, options)
    } finally {
      request.cleanup()
    }
  }

  private async request<T>(path: string, init: RequestInit, options?: RequestOptions): Promise<T> {
    const request = this.prepareRequest(options)
    try {
      const response = await this.fetcher(`${this.baseUrl}${path}`, {
        ...init,
        headers: { ...this.headers, ...init.headers },
        signal: request.signal,
      })
      await raiseForResponse(response)
      return (await response.json()) as T
    } catch (error) {
      this.raiseTransportError(error, request, options)
    } finally {
      request.cleanup()
    }
  }

  private prepareRequest(options?: RequestOptions): PreparedRequest {
    const controller = new AbortController()
    const timeoutMs = options?.timeoutMs ?? this.timeoutMs
    const timeout = setTimeout(() => controller.abort('timeout'), timeoutMs)
    const onAbort = () => controller.abort(options?.signal?.reason)
    options?.signal?.addEventListener('abort', onAbort, { once: true })
    return {
      signal: controller.signal,
      timeoutMs,
      cleanup: () => {
        clearTimeout(timeout)
        options?.signal?.removeEventListener('abort', onAbort)
      },
    }
  }

  private raiseTransportError(
    error: unknown,
    request: PreparedRequest,
    options?: RequestOptions,
  ): never {
    if (error instanceof CoraApiError || error instanceof CoraConnectionError) throw error
    if (request.signal.aborted) {
      if (options?.signal?.aborted) throw new CoraAbortError('CORA API request was aborted.')
      throw new CoraTimeoutError(`CORA API request timed out after ${request.timeoutMs} ms.`)
    }
    throw new CoraConnectionError(
      error instanceof Error ? `CORA API request failed: ${error.message}` : 'CORA API request failed.',
    )
  }
}

interface PreparedRequest {
  signal: AbortSignal
  timeoutMs: number
  cleanup: () => void
}

async function raiseForResponse(response: Response): Promise<void> {
  if (response.ok) return
  let payload: JsonObject = {}
  try {
    const parsed = (await response.json()) as unknown
    if (typeof parsed === 'object' && parsed !== null && !Array.isArray(parsed)) payload = parsed as JsonObject
  } catch {
    // Fall back to status metadata without exposing response bodies.
  }
  const detail = payload.detail
  const message = typeof payload.message === 'string'
    ? payload.message
    : typeof detail === 'string'
      ? detail
      : `CORA API request failed with HTTP ${response.status}.`
  const code = typeof payload.code === 'string' ? payload.code : `HTTP_${response.status}`
  const retryable = typeof payload.retryable === 'boolean'
    ? payload.retryable
    : response.status === 429 || response.status >= 500
  const ErrorType = ({
    401: AuthenticationError,
    403: AuthorizationError,
    404: NotFoundError,
    409: ConflictError,
    422: ValidationError,
    429: RateLimitError,
  } as Record<number, typeof CoraApiError>)[response.status] ?? CoraApiError
  throw new ErrorType(message, response.status, code, retryable, payload.details ?? detail)
}