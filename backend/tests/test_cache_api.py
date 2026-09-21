from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_cache_stats_and_invalidation_are_project_scoped(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'cache-api.db').as_posix()}"))
    run = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Classify this cache API ticket",
            "retention_mode": "full",
        },
    )
    assert run.status_code == 200

    stats = client.get("/api/v1/cache/stats")
    invalidated = client.post(
        "/api/v1/cache/invalidate", json={"reason": "policy-change"}
    )

    assert stats.status_code == 200
    assert stats.json()["active_entries"] == 1
    assert stats.json()["scope"] == "tenant_project"
    assert invalidated.status_code == 200
    assert invalidated.json() == {
        "cache_type": "semantic",
        "invalidated": 1,
        "reason": "policy-change",
    }
    assert client.get("/api/v1/cache/stats").json()["active_entries"] == 0


def test_policy_update_invalidates_project_semantic_cache(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'cache-policy.db').as_posix()}"))
    client.post(
        "/api/v1/agent/run",
        json={"prompt": "Classify policy invalidation", "retention_mode": "full"},
    )
    assert client.get("/api/v1/cache/stats").json()["active_entries"] == 1

    updated = client.put(
        "/api/v1/projects/demo-project/policy",
        json={
            "min_quality": 0.85,
            "max_cost_usd": 1,
            "max_latency_ms": 30_000,
            "allowed_tiers": ["small", "medium", "large"],
            "allowed_providers": [],
        },
    )

    assert updated.status_code == 200
    assert client.get("/api/v1/cache/stats").json()["active_entries"] == 0