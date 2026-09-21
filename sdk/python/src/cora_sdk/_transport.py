from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator, Mapping
from typing import Any

import httpx

from .errors import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    CoraAPIError,
    CoraConnectionError,
    CoraTimeoutError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)


def build_headers(api_key: str | None, bearer_token: str | None) -> dict[str, str]:
    if api_key and bearer_token:
        raise ValueError("Configure either api_key or bearer_token, not both.")
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
    return headers


def raise_for_response(response: httpx.Response) -> None:
    if response.is_success:
        return
    try:
        payload = response.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        payload = {}
    if not isinstance(payload, Mapping):
        payload = {}
    detail = payload.get("detail")
    message = payload.get("message") or (detail if isinstance(detail, str) else None)
    message = message or f"CORA API request failed with HTTP {response.status_code}."
    code = str(payload.get("code") or f"HTTP_{response.status_code}")
    retryable = bool(payload.get("retryable", response.status_code == 429 or response.status_code >= 500))
    error_type = {
        401: AuthenticationError,
        403: AuthorizationError,
        404: NotFoundError,
        409: ConflictError,
        422: ValidationError,
        429: RateLimitError,
    }.get(response.status_code, CoraAPIError)
    raise error_type(
        str(message),
        status_code=response.status_code,
        code=code,
        retryable=retryable,
        details=payload.get("details", detail if not isinstance(detail, str) else None),
    )


def request_json(client: httpx.Client, method: str, path: str, **kwargs: Any) -> dict[str, Any] | list[Any]:
    try:
        response = client.request(method, path, **kwargs)
    except httpx.TimeoutException as error:
        raise CoraTimeoutError("CORA API request timed out.") from error
    except httpx.RequestError as error:
        raise CoraConnectionError("CORA API request failed.") from error
    raise_for_response(response)
    return response.json()


async def async_request_json(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    **kwargs: Any,
) -> dict[str, Any] | list[Any]:
    try:
        response = await client.request(method, path, **kwargs)
    except httpx.TimeoutException as error:
        raise CoraTimeoutError("CORA API request timed out.") from error
    except httpx.RequestError as error:
        raise CoraConnectionError("CORA API request failed.") from error
    raise_for_response(response)
    return response.json()


def iter_sse(lines: Iterator[str]) -> Iterator[dict[str, Any]]:
    for line in lines:
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data or data == "[DONE]":
            if data == "[DONE]":
                return
            continue
        yield json.loads(data)


async def aiter_sse(lines: AsyncIterator[str]) -> AsyncIterator[dict[str, Any]]:
    async for line in lines:
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data or data == "[DONE]":
            if data == "[DONE]":
                return
            continue
        yield json.loads(data)