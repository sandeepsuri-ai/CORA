from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from cora_sdk import AsyncCoraClient, CoraClient, RateLimitError


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def json_response(payload: object, status_code: int = 200) -> httpx.Response:
    return httpx.Response(status_code, json=payload)


def test_sync_client_sends_auth_and_preserves_unknown_fields() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-API-Key"] == "secret"
        assert request.url.path == "/api/v1/agent/run"
        assert json.loads(request.content)["prompt"] == "Classify this"
        return json_response({"run_id": "run-1", "status": "COMPLETED", "future_field": {"v": 2}})

    with CoraClient(api_key="secret", transport=httpx.MockTransport(handler)) as client:
        result = client.run({"prompt": "Classify this"})

    assert result["run_id"] == "run-1"
    assert result["future_field"] == {"v": 2}  # type: ignore[typeddict-unknown-key]


def test_sync_client_maps_structured_errors() -> None:
    transport = httpx.MockTransport(
        lambda request: json_response(
            {"code": "QUOTA_EXCEEDED", "message": "Budget exhausted", "retryable": True},
            429,
        )
    )

    with CoraClient(transport=transport) as client, pytest.raises(RateLimitError) as caught:
        client.health()

    assert caught.value.code == "QUOTA_EXCEEDED"
    assert caught.value.retryable is True
    assert caught.value.status_code == 429


def test_sync_stream_parses_chunks_and_done() -> None:
    body = (
        'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"hello"}}]}\n\n'
        "data: [DONE]\n\n"
    )
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))

    with CoraClient(transport=transport) as client:
        events = list(client.stream_chat_completions({"messages": [{"role": "user", "content": "Hi"}]}))

    assert len(events) == 2
    assert events[1]["choices"][0]["delta"]["content"] == "hello"


def test_sync_stream_handles_crlf_split_across_network_chunks() -> None:
    class ChunkedStream(httpx.SyncByteStream):
        def __iter__(self):
            yield b'data: {"type":"response.'
            yield b'created"}\r'
            yield b'\n\r\ndata: {"type":"response.completed"}\r\n\r\n'

    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, stream=ChunkedStream())
    )

    with CoraClient(transport=transport) as client:
        events = list(client.stream_response({"input": "Hi"}))

    assert [event["type"] for event in events] == ["response.created", "response.completed"]


@pytest.mark.anyio
async def test_async_client_supports_bearer_auth_and_cancellation() -> None:
    started = asyncio.Event()

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer token"
        started.set()
        await asyncio.sleep(30)
        return json_response({"status": "ok"})

    async with AsyncCoraClient(
        bearer_token="token",
        transport=httpx.MockTransport(handler),
    ) as client:
        task = asyncio.create_task(client.health())
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


@pytest.mark.anyio
async def test_async_stream_cancellation_closes_consumption() -> None:
    started = asyncio.Event()

    class BlockingStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            started.set()
            await asyncio.sleep(30)
            yield b'data: {"type":"response.completed"}\n\n'

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, stream=BlockingStream())

    async with AsyncCoraClient(transport=httpx.MockTransport(handler)) as client:
        async def consume() -> None:
            async for _event in client.stream_response({"input": "Hi"}):
                pass

        task = asyncio.create_task(consume())
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


def test_authentication_modes_are_mutually_exclusive() -> None:
    with pytest.raises(ValueError, match="either api_key or bearer_token"):
        CoraClient(api_key="key", bearer_token="token")


def test_verify_runs_and_stats_use_stable_endpoints() -> None:
    seen: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        return json_response([] if request.url.path == "/api/v1/runs" else {"ok": True})

    with CoraClient(transport=httpx.MockTransport(handler)) as client:
        client.verify({"task_type": "classification", "candidate": {"label": "ok"}})
        client.route({"prompt": "Classify this"})
        client.runs(limit=5, status="COMPLETED")
        client.get_run("run-1")
        client.stats()

    assert seen == [
        ("POST", "/api/v1/evaluate"),
        ("POST", "/api/v1/route"),
        ("GET", "/api/v1/runs"),
        ("GET", "/api/v1/runs/run-1"),
        ("GET", "/api/v1/context/stats"),
    ]


def test_responses_stream_uses_shared_sse_parser() -> None:
    body = (
        'event: response.created\ndata: {"type":"response.created"}\n\n'
        'event: response.completed\ndata: {"type":"response.completed"}\n\n'
    )
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))

    with CoraClient(transport=transport) as client:
        events = list(client.stream_response({"model": "cora-auto", "input": "Hi"}))

    assert [event["type"] for event in events] == ["response.created", "response.completed"]