from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from typing import Any, cast
from urllib.parse import quote

import httpx

from ._transport import aiter_sse, async_request_json, build_headers, iter_sse, raise_for_response, request_json
from .types import (
    AgentRunRequest,
    AgentRunResponse,
    ChatCompletionRequest,
    ContextOptimizeRequest,
    ContextOptimizeResponse,
    ContextRestoreResponse,
    EvaluateRequest,
    JsonObject,
)


class CoraClient:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        *,
        api_key: str | None = None,
        bearer_token: str | None = None,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers=build_headers(api_key, bearer_token),
            timeout=timeout,
            transport=transport,
        )

    def __enter__(self) -> CoraClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def health(self) -> JsonObject:
        return cast(JsonObject, request_json(self._client, "GET", "/api/v1/health"))

    def models(self) -> list[JsonObject]:
        return cast(list[JsonObject], request_json(self._client, "GET", "/api/v1/models"))

    def capabilities(self) -> JsonObject:
        return cast(JsonObject, request_json(self._client, "GET", "/api/v1/capabilities"))

    def run(self, payload: AgentRunRequest) -> AgentRunResponse:
        return cast(AgentRunResponse, request_json(self._client, "POST", "/api/v1/agent/run", json=payload))

    def route(self, payload: AgentRunRequest) -> JsonObject:
        return cast(JsonObject, request_json(self._client, "POST", "/api/v1/route", json=payload))

    def optimize_context(self, payload: ContextOptimizeRequest) -> ContextOptimizeResponse:
        return cast(ContextOptimizeResponse, request_json(self._client, "POST", "/api/v1/context/optimize", json=payload))

    def retrieve_context(self, compression_id: str) -> JsonObject:
        encoded = quote(compression_id, safe="")
        return cast(JsonObject, request_json(self._client, "GET", f"/api/v1/context/retrieve/{encoded}"))

    def restore_context(self, reference_ids: list[str]) -> ContextRestoreResponse:
        return cast(ContextRestoreResponse, request_json(self._client, "POST", "/api/v1/context/restore", json={"reference_ids": reference_ids}))

    def verify(self, payload: EvaluateRequest) -> JsonObject:
        return cast(JsonObject, request_json(self._client, "POST", "/api/v1/evaluate", json=payload))

    def runs(self, *, limit: int = 50, task_type: str | None = None, status: str | None = None) -> list[JsonObject]:
        params = {key: value for key, value in {"limit": limit, "task_type": task_type, "status": status}.items() if value is not None}
        return cast(list[JsonObject], request_json(self._client, "GET", "/api/v1/runs", params=params))

    def get_run(self, run_id: str) -> JsonObject:
        return cast(JsonObject, request_json(self._client, "GET", f"/api/v1/runs/{quote(run_id, safe='')}"))

    def stats(self) -> JsonObject:
        return cast(JsonObject, request_json(self._client, "GET", "/api/v1/context/stats"))

    def chat_completions(self, payload: ChatCompletionRequest) -> JsonObject:
        request = dict(payload)
        request["stream"] = False
        return cast(JsonObject, request_json(self._client, "POST", "/v1/chat/completions", json=request))

    def stream_chat_completions(self, payload: ChatCompletionRequest) -> Iterator[JsonObject]:
        request = dict(payload)
        request["stream"] = True
        try:
            with self._client.stream("POST", "/v1/chat/completions", json=request) as response:
                raise_for_response(response)
                yield from iter_sse(response.iter_lines())
        except httpx.TimeoutException as error:
            from .errors import CoraTimeoutError

            raise CoraTimeoutError("CORA API stream timed out.") from error
        except httpx.RequestError as error:
            from .errors import CoraConnectionError

            raise CoraConnectionError("CORA API stream failed.") from error

    def create_response(self, payload: JsonObject) -> JsonObject:
        return cast(JsonObject, request_json(self._client, "POST", "/v1/responses", json=payload))

    def stream_response(self, payload: JsonObject) -> Iterator[JsonObject]:
        request = {**payload, "stream": True}
        try:
            with self._client.stream("POST", "/v1/responses", json=request) as response:
                raise_for_response(response)
                yield from iter_sse(response.iter_lines())
        except httpx.TimeoutException as error:
            from .errors import CoraTimeoutError

            raise CoraTimeoutError("CORA API stream timed out.") from error
        except httpx.RequestError as error:
            from .errors import CoraConnectionError

            raise CoraConnectionError("CORA API stream failed.") from error


class AsyncCoraClient:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        *,
        api_key: str | None = None,
        bearer_token: str | None = None,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers=build_headers(api_key, bearer_token),
            timeout=timeout,
            transport=transport,
        )

    async def __aenter__(self) -> AsyncCoraClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def close(self) -> None:
        await self._client.aclose()

    async def health(self) -> JsonObject:
        return cast(JsonObject, await async_request_json(self._client, "GET", "/api/v1/health"))

    async def models(self) -> list[JsonObject]:
        return cast(list[JsonObject], await async_request_json(self._client, "GET", "/api/v1/models"))

    async def capabilities(self) -> JsonObject:
        return cast(JsonObject, await async_request_json(self._client, "GET", "/api/v1/capabilities"))

    async def run(self, payload: AgentRunRequest) -> AgentRunResponse:
        return cast(AgentRunResponse, await async_request_json(self._client, "POST", "/api/v1/agent/run", json=payload))

    async def route(self, payload: AgentRunRequest) -> JsonObject:
        return cast(JsonObject, await async_request_json(self._client, "POST", "/api/v1/route", json=payload))

    async def optimize_context(self, payload: ContextOptimizeRequest) -> ContextOptimizeResponse:
        return cast(ContextOptimizeResponse, await async_request_json(self._client, "POST", "/api/v1/context/optimize", json=payload))

    async def retrieve_context(self, compression_id: str) -> JsonObject:
        encoded = quote(compression_id, safe="")
        return cast(JsonObject, await async_request_json(self._client, "GET", f"/api/v1/context/retrieve/{encoded}"))

    async def restore_context(self, reference_ids: list[str]) -> ContextRestoreResponse:
        return cast(ContextRestoreResponse, await async_request_json(self._client, "POST", "/api/v1/context/restore", json={"reference_ids": reference_ids}))

    async def verify(self, payload: EvaluateRequest) -> JsonObject:
        return cast(JsonObject, await async_request_json(self._client, "POST", "/api/v1/evaluate", json=payload))

    async def runs(self, *, limit: int = 50, task_type: str | None = None, status: str | None = None) -> list[JsonObject]:
        params = {key: value for key, value in {"limit": limit, "task_type": task_type, "status": status}.items() if value is not None}
        return cast(list[JsonObject], await async_request_json(self._client, "GET", "/api/v1/runs", params=params))

    async def get_run(self, run_id: str) -> JsonObject:
        return cast(JsonObject, await async_request_json(self._client, "GET", f"/api/v1/runs/{quote(run_id, safe='')}"))

    async def stats(self) -> JsonObject:
        return cast(JsonObject, await async_request_json(self._client, "GET", "/api/v1/context/stats"))

    async def chat_completions(self, payload: ChatCompletionRequest) -> JsonObject:
        request = dict(payload)
        request["stream"] = False
        return cast(JsonObject, await async_request_json(self._client, "POST", "/v1/chat/completions", json=request))

    async def stream_chat_completions(self, payload: ChatCompletionRequest) -> AsyncIterator[JsonObject]:
        request = dict(payload)
        request["stream"] = True
        try:
            async with self._client.stream("POST", "/v1/chat/completions", json=request) as response:
                raise_for_response(response)
                async for event in aiter_sse(response.aiter_lines()):
                    yield event
        except httpx.TimeoutException as error:
            from .errors import CoraTimeoutError

            raise CoraTimeoutError("CORA API stream timed out.") from error
        except httpx.RequestError as error:
            from .errors import CoraConnectionError

            raise CoraConnectionError("CORA API stream failed.") from error

    async def create_response(self, payload: JsonObject) -> JsonObject:
        return cast(JsonObject, await async_request_json(self._client, "POST", "/v1/responses", json=payload))

    async def stream_response(self, payload: JsonObject) -> AsyncIterator[JsonObject]:
        request = {**payload, "stream": True}
        try:
            async with self._client.stream("POST", "/v1/responses", json=request) as response:
                raise_for_response(response)
                async for event in aiter_sse(response.aiter_lines()):
                    yield event
        except httpx.TimeoutException as error:
            from .errors import CoraTimeoutError

            raise CoraTimeoutError("CORA API stream timed out.") from error
        except httpx.RequestError as error:
            from .errors import CoraConnectionError

            raise CoraConnectionError("CORA API stream failed.") from error