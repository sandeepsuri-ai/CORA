from collections.abc import Generator
import inspect
import json

import httpx
import pytest
from mcp import Client

from app import mcp_server


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def clear_mcp_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORA_API_KEY", raising=False)
    monkeypatch.delenv("CORA_BEARER_TOKEN", raising=False)


@pytest.fixture
def summary_response(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    monkeypatch.setattr(
        mcp_server,
        "_request",
        lambda method, path, payload=None: {
            "total_requests": 3,
            "estimated_cost_savings_percent": 72.5,
        },
    )
    yield


@pytest.mark.anyio
async def test_dashboard_summary_tool_returns_backend_metrics(summary_response: None) -> None:
    async with Client(mcp_server.mcp, raise_exceptions=True) as client:
        result = await client.call_tool("cora_dashboard_summary", {})

    assert result.structured_content == {
        "total_requests": 3,
        "estimated_cost_savings_percent": 72.5,
        "dashboard_url": "http://localhost:5173",
    }


@pytest.mark.anyio
async def test_simulated_panel_tool_preserves_evidence_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        mcp_server,
        "_request",
        lambda method, path, payload=None: {
            "evidence_type": "simulated_llm_proxy_panel",
            "human_annotators": 0,
            "live_provider_calls": 0,
            "invoice_reconciliation": {"authoritative_invoice": False},
        },
    )

    async with Client(mcp_server.mcp, raise_exceptions=True) as client:
        result = await client.call_tool("cora_simulated_panel", {})

    assert result.structured_content["human_annotators"] == 0
    assert result.structured_content["live_provider_calls"] == 0
    assert result.structured_content["invoice_reconciliation"]["authoritative_invoice"] is False


@pytest.mark.anyio
async def test_compress_tool_labels_metrics_as_estimates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        mcp_server,
        "_request",
        lambda method, path, payload=None: {
            "compression_id": "compression-1",
            "estimated_tokens_saved": 24,
            "metric_source": "character_estimate",
        },
    )

    async with Client(mcp_server.mcp, raise_exceptions=True) as client:
        result = await client.call_tool("cora_compress", {"content": "repeated content"})

    assert result.structured_content["estimated_tokens_saved"] == 24
    assert result.structured_content["metrics_are_estimates"] is True


@pytest.mark.anyio
async def test_retrieve_tool_uses_compression_id(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str]] = []

    def fake_request(method: str, path: str, payload=None) -> dict[str, str]:
        calls.append((method, path))
        return {"compression_id": "compression-1", "content": "original"}

    monkeypatch.setattr(mcp_server, "_request", fake_request)

    async with Client(mcp_server.mcp, raise_exceptions=True) as client:
        result = await client.call_tool(
            "cora_retrieve", {"compression_id": "compression-1"}
        )

    assert calls == [("GET", "/context/retrieve/compression-1")]
    assert result.structured_content["content"] == "original"


@pytest.mark.anyio
async def test_parity_tools_delegate_to_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str]] = []

    def fake_request(method: str, path: str, payload=None) -> dict[str, object]:
        calls.append((method, path))
        return {"ok": True}

    monkeypatch.setattr(mcp_server, "_request", fake_request)
    async with Client(mcp_server.mcp, raise_exceptions=True) as client:
        await client.call_tool("cora_stats", {})
        await client.call_tool("cora_memory_put", {"content": "shared", "agent": "copilot"})
        await client.call_tool("cora_memory_search", {"query": "shared"})
        await client.call_tool("cora_learn", {})
        await client.call_tool("cora_capabilities", {})

    assert calls == [
        ("GET", "/context/stats"),
        ("POST", "/memory"),
        ("GET", "/memory/search?query=shared&limit=10"),
        ("GET", "/learn?limit=100"),
        ("GET", "/capabilities"),
    ]


@pytest.mark.parametrize(
    ("variable", "secret", "expected_headers"),
    [
        ("CORA_API_KEY", "api-secret", {"X-API-Key": "api-secret"}),
        (
            "CORA_BEARER_TOKEN",
            "bearer-secret",
            {"Authorization": "Bearer bearer-secret"},
        ),
    ],
)
def test_request_uses_environment_auth_header(
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    secret: str,
    expected_headers: dict[str, str],
) -> None:
    captured_headers: dict[str, str] = {}

    def capture_request(*args: object, **kwargs: object) -> httpx.Response:
        captured_headers.update(kwargs["headers"])
        request = httpx.Request(str(args[0]), str(args[1]), headers=kwargs["headers"])
        return httpx.Response(200, json={"ok": True}, request=request)

    monkeypatch.setenv(variable, secret)
    monkeypatch.setattr(mcp_server.httpx, "request", capture_request)

    assert mcp_server._request("GET", "/health") == {"ok": True}
    assert captured_headers == expected_headers


def test_request_fails_closed_when_auth_variables_conflict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CORA_API_KEY", "api-secret")
    monkeypatch.setenv("CORA_BEARER_TOKEN", "bearer-secret")
    monkeypatch.setattr(
        mcp_server.httpx,
        "request",
        lambda *args, **kwargs: pytest.fail("HTTP request must not be attempted"),
    )

    result = mcp_server._request("GET", "/health")

    assert result["error"] == "CORA MCP authentication is misconfigured"
    assert result["retryable"] is False
    assert "api-secret" not in json.dumps(result)
    assert "bearer-secret" not in json.dumps(result)


def test_request_does_not_expose_secret_in_transport_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "transport-secret"
    monkeypatch.setenv("CORA_API_KEY", secret)
    monkeypatch.setattr(
        mcp_server.httpx,
        "request",
        lambda *args, **kwargs: (_ for _ in ()).throw(httpx.ConnectError(secret)),
    )

    result = mcp_server._request("GET", "/health")

    assert result["error"] == "CORA API is unavailable"
    assert secret not in json.dumps(result)


def test_model_facing_tools_expose_no_auth_secret_parameters() -> None:
    tools = [
        value
        for name, value in vars(mcp_server).items()
        if name.startswith("cora_") and callable(value)
    ]

    for tool in tools:
        parameter_names = {name.lower() for name in inspect.signature(tool).parameters}
        assert not parameter_names.intersection({"api_key", "auth", "secret", "token"})