export class CoraError extends Error {
  constructor(message: string) {
    super(message)
    this.name = new.target.name
  }
}

export class CoraApiError extends CoraError {
  constructor(
    message: string,
    readonly statusCode: number,
    readonly code = 'HTTP_ERROR',
    readonly retryable = false,
    readonly details?: unknown,
  ) {
    super(message)
  }
}

export class AuthenticationError extends CoraApiError {}
export class AuthorizationError extends CoraApiError {}
export class ValidationError extends CoraApiError {}
export class NotFoundError extends CoraApiError {}
export class ConflictError extends CoraApiError {}
export class RateLimitError extends CoraApiError {}
export class CoraConnectionError extends CoraError {}
export class CoraTimeoutError extends CoraConnectionError {}
export class CoraAbortError extends CoraConnectionError {}