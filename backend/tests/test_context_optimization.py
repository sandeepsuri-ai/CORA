import ast
import base64
import io
import json
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.context_optimization import ContextOptimizer, optimize_image
from app.main import create_app


def test_json_optimization_is_lossless_and_reversible() -> None:
    optimizer = ContextOptimizer()
    original = json.dumps(
        [{"id": index, "status": "ok", "message": "repeated value"} for index in range(20)],
        indent=2,
    )

    result = optimizer.optimize(original)

    assert result.content_type == "json"
    assert json.loads(result.optimized_content) == json.loads(original)
    assert result.estimated_tokens_saved > 0
    assert optimizer.retrieve(result.compression_id) == original


def test_log_optimization_preserves_distinct_and_fatal_lines() -> None:
    optimizer = ContextOptimizer()
    original = "\n".join(
        [
            "INFO worker ready",
            "INFO worker ready",
            "INFO worker ready",
            "FATAL database unavailable",
        ]
    )

    result = optimizer.optimize(original)

    assert result.content_type == "log"
    assert "FATAL database unavailable" in result.optimized_content
    assert "previous line repeated 2 more times" in result.optimized_content
    assert optimizer.retrieve(result.compression_id) == original


def test_code_is_not_rewritten() -> None:
    optimizer = ContextOptimizer()
    source = "def example():\n    return 'keep spacing'\n"

    result = optimizer.optimize(source)

    assert result.content_type == "code"
    assert result.method == "python_ast_compaction"
    assert ast.dump(ast.parse(result.optimized_content)) == ast.dump(ast.parse(source))


def test_repeated_json_array_uses_reversible_table_encoding() -> None:
    optimizer = ContextOptimizer()
    records = [{"id": index, "status": "healthy", "region": "centralindia"} for index in range(100)]

    result = optimizer.optimize(json.dumps(records, indent=2))

    assert result.method == "reversible_json_table"
    assert optimizer.unpack_json_table(result.optimized_content) == records
    assert result.estimated_reduction_percent > 50


def test_image_optimization_returns_valid_bitmap() -> None:
    original = io.BytesIO()
    Image.new("RGB", (128, 128), "red").save(original, format="PNG")

    result = optimize_image(base64.b64encode(original.getvalue()).decode("ascii"))

    assert result.optimized_bytes <= result.original_bytes
    with Image.open(io.BytesIO(base64.b64decode(result.optimized_base64))) as optimized:
        assert optimized.size == (128, 128)


def test_agent_run_uses_optimized_context_and_reports_metrics(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'test.db').as_posix()}"))
    context = json.dumps(
        [{"customer": "Ada", "issue": "Reset password", "status": "open"} for _ in range(40)],
        indent=2,
    )

    response = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Summarize this context in under 20 words",
            "context": context,
            "task_type": "summarization",
            "optimize_context": True,
        },
    )

    assert response.status_code == 200
    body = response.json()
    metrics = body["context_optimization"]
    assert metrics["content_type"] == "json"
    assert metrics["estimated_tokens_saved"] > 0
    assert body["attempts"][0]["input_tokens"] < metrics["original_estimated_tokens"] + 50
    assert metrics["reversible"] is True
    assert metrics["retrieval_policy"] == "pii_redacted"


def test_api_retrieval_applies_tenant_pii_policy(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'test.db').as_posix()}"))

    optimized = client.post(
        "/api/v1/context/optimize",
        json={"content": "INFO owner ada@example.com\nINFO service healthy\nINFO service healthy"},
    ).json()
    retrieved = client.get(
        f"/api/v1/context/retrieve/{optimized['compression_id']}"
    ).json()

    assert optimized["retrieval_policy"] == "pii_redacted"
    assert "ada@example.com" not in retrieved["content"]
    assert "[redacted-email]" in retrieved["content"]