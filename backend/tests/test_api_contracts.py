from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def client_for(tmp_path: Path) -> TestClient:
    return TestClient(create_app(f"sqlite:///{(tmp_path / 'api.db').as_posix()}"))


def test_health_reports_configuration_readiness(tmp_path: Path) -> None:
    response = client_for(tmp_path).get("/api/v1/health")

    assert response.status_code == 200
    expected = {
        "status": "ok",
        "mode": "mock",
        "provider_healthy": True,
        "database_healthy": True,
        "configured_models": 3,
        "benchmark_fixtures": 24,
    }
    assert expected.items() <= response.json().items()


def test_validation_errors_use_safe_envelope(tmp_path: Path) -> None:
    response = client_for(tmp_path).post("/api/v1/agent/run", json={"prompt": ""})

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["retryable"] is False
    assert "input" not in str(response.json()["details"])


def test_mode_mismatch_is_rejected_without_provider_call(tmp_path: Path) -> None:
    response = client_for(tmp_path).post(
        "/api/v1/agent/run",
        json={"prompt": "Classify this", "mode": "azure"},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "MODE_MISMATCH"


def test_run_history_filters_and_exposes_preview(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.post("/api/v1/agent/run", json={"prompt": "Classify this ticket"})
    client.post("/api/v1/agent/run", json={"prompt": "Rewrite this note"})

    response = client.get("/api/v1/runs?task_type=classification&status=COMPLETED")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["prompt_preview"] == "Classify this ticket"
    assert "created_at" in response.json()[0]


def test_benchmark_api_defaults_to_locked_evaluation_split(tmp_path: Path) -> None:
    response = client_for(tmp_path).post("/api/v1/benchmark/run", json={})

    assert response.status_code == 200
    assert response.json()["dataset_split"] == "evaluation"
    assert response.json()["fixture_count"] == 16
    assert response.json()["total_fixture_count"] == 24


def test_canonical_optimize_is_task_aware_and_restorable(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    context = "\n".join(["INFO owner ada@example.com"] * 100 + ["FATAL unavailable"])

    optimized = client.post("/api/v1/optimize", json={
        "content": context,
        "prompt": "Summarize this incident evidence",
        "task_type": "summarization",
        "optimization_mode": "balanced",
    })

    assert optimized.status_code == 200
    body = optimized.json()
    assert body["plan"]["selected_level"] == "balanced"
    assert body["inspection"]["content_types"] == ["log", "text"]
    assert body["result"]["estimated_tokens_saved"] > 0
    assert body["result"]["reversible"] is True
    restored = client.post("/api/v1/context/restore", json={
        "reference_ids": [body["result"]["compression_id"]],
    })
    assert restored.status_code == 200
    assert "ada@example.com" not in restored.json()["restored"][0]["content"]
    assert "[redacted-email]" in restored.json()["restored"][0]["content"]


def test_health_reports_optimizer_and_local_store_posture(tmp_path: Path) -> None:
    health = client_for(tmp_path).get("/api/v1/health").json()

    assert any(item["optimizer_id"] == "builtin-json" for item in health["optimizer_providers"])
    assert health["reference_store"] == {
        "mode": "process_local",
        "encrypted_at_rest": False,
        "default_ttl_seconds": 3600,
    }
