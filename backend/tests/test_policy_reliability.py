from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.reliability import CircuitBreaker


def test_project_policy_restricts_model_tier(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'policy.db').as_posix()}"))
    updated = client.put(
        "/api/v1/projects/demo-project/policy",
        json={
            "min_quality": 0.8,
            "max_cost_usd": 1,
            "max_latency_ms": 10000,
            "allowed_tiers": ["medium"],
            "allowed_providers": ["mock"],
        },
    )
    run = client.post(
        "/api/v1/agent/run",
        json={"prompt": "Classify this support ticket: Policy route"},
    )

    assert updated.status_code == 200
    assert updated.json()["version"] == 2
    assert run.status_code == 200
    assert [attempt["model_id"] for attempt in run.json()["attempts"]] == ["mock-medium"]


def test_policy_uses_stricter_quality_and_cost_constraints(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'strict.db').as_posix()}"))
    client.put(
        "/api/v1/projects/demo-project/policy",
        json={"min_quality": 0.95, "max_cost_usd": 0.000001, "max_latency_ms": 10000, "allowed_tiers": ["small", "medium", "large"]},
    )
    run = client.post(
        "/api/v1/agent/run",
        json={"prompt": "Rewrite this update", "constraints": {"quality_threshold": 0.5, "max_cost_usd": 1}},
    )

    assert run.status_code == 200
    assert run.json()["profile"]["quality_threshold"] == 0.95
    assert run.json()["status"] == "FAILED"


def test_circuit_breaker_opens_and_recovers(monkeypatch) -> None:
    now = {"value": 100.0}
    monkeypatch.setattr("app.reliability.time.monotonic", lambda: now["value"])
    breaker = CircuitBreaker(failure_threshold=2, cooldown_seconds=10)

    breaker.record_failure("provider/model")
    assert breaker.allow("provider/model") is True
    breaker.record_failure("provider/model")
    assert breaker.allow("provider/model") is False
    assert breaker.snapshot()["provider/model"]["state"] == "open"
    now["value"] = 111
    assert breaker.allow("provider/model") is True
    breaker.record_success("provider/model")
    assert breaker.snapshot()["provider/model"]["state"] == "closed"
