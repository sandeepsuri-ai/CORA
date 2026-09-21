from __future__ import annotations

import json
import os
from typing import Any

import httpx
from mcp.server import MCPServer


API_BASE = os.getenv("CORA_API_URL", "http://127.0.0.1:8000/api/v1")
DASHBOARD_URL = os.getenv("CORA_DASHBOARD_URL", "http://localhost:5173")
mcp = MCPServer(
    "CORA",
    instructions=(
        "Route requests through CORA and report only metrics returned by its API. "
        "All mock-mode cost, token, latency, and quality values are simulated demo data."
    ),
)


def _authentication_headers() -> dict[str, str]:
    api_key = os.getenv("CORA_API_KEY", "").strip()
    bearer_token = os.getenv("CORA_BEARER_TOKEN", "").strip()
    if api_key and bearer_token:
        raise ValueError(
            "Configure only one of CORA_API_KEY or CORA_BEARER_TOKEN for MCP authentication."
        )
    if api_key:
        return {"X-API-Key": api_key}
    if bearer_token:
        return {"Authorization": f"Bearer {bearer_token}"}
    return {}


def _request(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    try:
        headers = _authentication_headers()
    except ValueError as error:
        return {
            "error": "CORA MCP authentication is misconfigured",
            "detail": str(error),
            "retryable": False,
        }
    try:
        response = httpx.request(
            method,
            f"{API_BASE}{path}",
            json=payload,
            headers=headers,
            timeout=20,
        )
        response.raise_for_status()
        result = response.json()
        if isinstance(result, list):
            return {"items": result}
        return result
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        return {
            "error": "CORA API rejected the request",
            "detail": f"HTTP {status}",
            "retryable": status == 429 or status >= 500,
        }
    except httpx.HTTPError as error:
        return {
            "error": "CORA API is unavailable",
            "detail": f"{type(error).__name__} while contacting the configured CORA API",
            "retryable": True,
            "startup_hint": "Start FastAPI on http://127.0.0.1:8000.",
        }


@mcp.tool()
def cora_run(
    prompt: str,
    context: str | None = None,
    optimize_context: bool = False,
    task_type: str = "auto",
    quality_threshold: float = 0.8,
    max_cost_usd: float = 0.05,
    max_latency_ms: int = 10_000,
    expected_answer_json: str | None = None,
) -> dict[str, Any]:
    """Route, generate, verify, and account for an AI request with CORA."""
    expected_answer = None
    if expected_answer_json is not None:
        try:
            expected_answer = json.loads(expected_answer_json)
        except json.JSONDecodeError:
            expected_answer = expected_answer_json
    result = _request(
        "POST",
        "/agent/run",
        {
            "prompt": prompt,
            "context": context,
            "optimize_context": optimize_context,
            "task_type": task_type,
            "expected_answer": expected_answer,
            "constraints": {
                "quality_threshold": quality_threshold,
                "max_cost_usd": max_cost_usd,
                "max_latency_ms": max_latency_ms,
            },
        },
    )
    result["dashboard_url"] = DASHBOARD_URL
    result["host_model_usage_excluded"] = True
    return result


@mcp.tool()
def cora_compress(content: str) -> dict[str, Any]:
    """Optimize JSON, logs, or prose locally and return estimated token reduction."""
    result = _request("POST", "/context/optimize", {"content": content})
    result["metrics_are_estimates"] = True
    return result


@mcp.tool()
def cora_retrieve(compression_id: str) -> dict[str, Any]:
    """Retrieve original content for a non-expired CORA compression ID."""
    return _request("GET", f"/context/retrieve/{compression_id}")


@mcp.tool()
def cora_stats() -> dict[str, Any]:
    """Return local optimization totals; token values are character-based estimates."""
    return _request("GET", "/context/stats")


@mcp.tool()
def cora_optimize_image(content_base64: str, quality: int = 82) -> dict[str, Any]:
    """Recompress a base64 bitmap locally without sending it to a provider."""
    return _request("POST", "/context/optimize-image", {"content_base64": content_base64, "quality": quality})


@mcp.tool()
def cora_memory_put(content: str, agent: str = "mcp", tags: list[str] | None = None) -> dict[str, Any]:
    """Add retention-compliant content to deduplicated shared CORA memory."""
    return _request("POST", "/memory", {"content": content, "agent": agent, "tags": tags or []})


@mcp.tool()
def cora_memory_search(query: str, limit: int = 10) -> dict[str, Any]:
    """Search process-shared CORA memory across agent provenance."""
    return _request("GET", f"/memory/search?query={query}&limit={limit}")


@mcp.tool()
def cora_learn(limit: int = 100) -> dict[str, Any]:
    """Mine persisted failed runs for evidence-counted routing recommendations."""
    return _request("GET", f"/learn?limit={limit}")


@mcp.tool()
def cora_capabilities() -> dict[str, Any]:
    """Return the explicit Headroom category-coverage and maturity manifest."""
    return _request("GET", "/capabilities")


@mcp.tool()
def cora_benchmark() -> dict[str, Any]:
    """Compare large-only, small-only, static, and adaptive CORA routing."""
    result = _request("POST", "/benchmark/run", {})
    result["dashboard_url"] = f"{DASHBOARD_URL}/"
    return result


@mcp.tool()
def cora_simulated_panel() -> dict[str, Any]:
    """Return blinded LLM proxy-panel agreement and simulated reconciliation evidence."""
    result = _request("GET", "/benchmark/simulated-panel")
    result["dashboard_url"] = f"{DASHBOARD_URL}/"
    return result


@mcp.tool()
def cora_dashboard_summary() -> dict[str, Any]:
    """Return aggregate CORA cost, token, quality, and escalation metrics."""
    result = _request("GET", "/dashboard/summary")
    result["dashboard_url"] = DASHBOARD_URL
    return result


@mcp.tool()
def cora_get_run(run_id: str) -> dict[str, Any]:
    """Return a persisted routing trace and verification details by run ID."""
    return _request("GET", f"/runs/{run_id}")


@mcp.tool()
def cora_list_models() -> dict[str, Any]:
    """List configured model tiers, prices, capabilities, and health."""
    return _request("GET", "/models")


if __name__ == "__main__":
    mcp.run()
