from __future__ import annotations

from typing import Any


class CoraError(Exception):
    """Base class for SDK failures."""


class CoraAPIError(CoraError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        code: str = "HTTP_ERROR",
        retryable: bool = False,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.retryable = retryable
        self.details = details


class AuthenticationError(CoraAPIError):
    pass


class AuthorizationError(CoraAPIError):
    pass


class ValidationError(CoraAPIError):
    pass


class NotFoundError(CoraAPIError):
    pass


class ConflictError(CoraAPIError):
    pass


class RateLimitError(CoraAPIError):
    pass


class CoraConnectionError(CoraError):
    pass


class CoraTimeoutError(CoraConnectionError):
    pass