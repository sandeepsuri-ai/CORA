import base64
import io
import json
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app


def client_for(tmp_path: Path) -> TestClient:
    return TestClient(create_app(f"sqlite:///{(tmp_path / 'parity.db').as_posix()}"))


def test_capability_manifest_covers_every_declared_category(tmp_path: Path) -> None:
    manifest = client_for(tmp_path).get("/api/v1/capabilities").json()

    assert manifest["category_overlap_percent"] == 100
    assert all(item["covered"] for item in manifest["categories"])
    assert manifest["implementation_depth_parity_claimed"] is False
    assert manifest["benchmark_parity_claimed"] is False


def test_memory_deduplicates_across_agents_and_redacts_pii(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    payload = {"content": "Owner ada@example.com resolved timeout", "agent": "copilot", "tags": ["incident"]}
    first = client.post("/api/v1/memory", json=payload).json()
    second = client.post("/api/v1/memory", json=payload | {"agent": "codex"}).json()
    results = client.get("/api/v1/memory/search?query=timeout").json()

    assert first["id"] == second["id"]
    assert second["deduplicated"] is True
    assert second["agents"] == ["codex", "copilot"]
    assert "ada@example.com" not in results["items"][0]["content"]
    assert results["stats"]["scope"] == "process_local"


def test_learning_uses_failed_run_evidence(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.post("/api/v1/agent/run", json={
        "prompt": "Review this ad policy claim: guaranteed results",
        "task_type": "policy_ad_review",
        "constraints": {"max_attempts": 1, "prohibited_terms": ["review_required"]},
    })

    learned = client.get("/api/v1/learn").json()

    assert learned["failed_or_review_runs"] == 1
    assert learned["evidence_source"] == "local_cora_telemetry"
    assert learned["recommendations"]


def test_openai_proxy_automatically_optimizes_history_and_routes_effort(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    history = json.dumps([{"id": index, "status": "healthy"} for index in range(50)], indent=2)
    response = client.post("/v1/chat/completions", json={
        "model": "cora-auto",
        "messages": [
            {"role": "user", "content": "Inspect these records"},
            {"role": "assistant", "content": "Ready"},
            {"role": "tool", "content": history},
            {"role": "user", "content": "Summarize the tool result"},
        ],
        "cora_verbosity": "terse",
    })

    assert response.status_code == 200
    cora = response.json()["cora"]
    assert cora["context_optimization"]["estimated_tokens_saved"] > 0
    assert cora["context_optimization"]["optimizer_id"] == "builtin-tool-output"
    assert cora["output_shaping"]["verbosity"] == "terse"
    assert cora["output_shaping"]["reasoning_effort"] == "low"


def test_image_endpoint_returns_decodable_bitmap(tmp_path: Path) -> None:
    source = io.BytesIO()
    Image.new("RGB", (64, 64), "blue").save(source, format="PNG")
    response = client_for(tmp_path).post("/api/v1/context/optimize-image", json={
        "content_base64": base64.b64encode(source.getvalue()).decode("ascii"),
    })

    assert response.status_code == 200
    with Image.open(io.BytesIO(base64.b64decode(response.json()["optimized_base64"]))) as image:
        assert image.size == (64, 64)