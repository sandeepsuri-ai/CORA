from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import get_settings
from app.database import RunStore
def test_execution_governance_matches_scoped_policy_and_quota(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'governance-snapshot.db').as_posix()}")

    snapshot = store.execution_governance("demo-tenant", "demo-project")

    assert snapshot["compliance"] == store.get_compliance(
        "demo-project", "demo-tenant"
    )
    assert snapshot["quota"] == store.quota_status("demo-project", "demo-tenant")
    assert snapshot["policy"] == store.get_policy("demo-project", "demo-tenant")




def test_oidc_jwt_authenticates_scoped_request(tmp_path: Path, monkeypatch) -> None:
    key = "oidc-test-signing-key-that-is-long-enough"
    monkeypatch.setenv("CORA_REQUIRE_API_KEY", "true")
    monkeypatch.setenv("CORA_BOOTSTRAP_API_KEY", "bootstrap-key-at-least-24-chars")
    monkeypatch.setenv("CORA_OIDC_ENABLED", "true")
    monkeypatch.setenv("CORA_OIDC_ISSUER", "https://issuer.example")
    monkeypatch.setenv("CORA_OIDC_AUDIENCE", "cora-api")
    monkeypatch.setenv("CORA_OIDC_VERIFICATION_KEY", key)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app(f"sqlite:///{(tmp_path / 'oidc.db').as_posix()}"))
        token = jwt.encode(
            {
                "iss": "https://issuer.example",
                "aud": "cora-api",
                "sub": "user-1",
                "tenant_id": "demo-tenant",
                "project_id": "demo-project",
                "roles": ["user"],
                "exp": int(time.time()) + 300,
            },
            key,
            algorithm="HS256",
        )

        response = client.post(
            "/api/v1/agent/run",
            headers={"Authorization": f"Bearer {token}"},
            json={"prompt": "Classify OIDC request"},
        )
        invalid = client.get(
            "/api/v1/projects/demo-project",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )

        assert response.status_code == 200
        assert response.json()["project_id"] == "demo-project"
        assert invalid.status_code == 401
        assert invalid.json()["code"] == "INVALID_TOKEN"
    finally:
        get_settings.cache_clear()


def test_atomic_rate_limit_blocks_second_inference(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CORA_RATE_LIMIT_REQUESTS", "1")
    monkeypatch.setenv("CORA_RATE_LIMIT_WINDOW_SECONDS", "60")
    get_settings.cache_clear()
    try:
        client = TestClient(create_app(f"sqlite:///{(tmp_path / 'rate.db').as_posix()}"))
        first = client.post("/api/v1/agent/run", json={"prompt": "Classify first"})
        second = client.post("/api/v1/agent/run", json={"prompt": "Classify second"})

        assert first.status_code == 200
        assert second.status_code == 429
        assert second.json()["code"] == "RATE_LIMIT_EXCEEDED"
    finally:
        get_settings.cache_clear()


def test_concurrent_rate_limit_never_exceeds_capacity(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'rate-concurrent.db').as_posix()}")

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(
            lambda _: store.reserve_rate_limit("demo-project", 100.0, 60, 5),
            range(12),
        ))

    assert sum(result["allowed"] for result in results) == 5


def test_residency_and_legal_hold_fail_closed(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CORA_DEPLOYMENT_REGION", "centralus")
    get_settings.cache_clear()
    try:
        client = TestClient(create_app(f"sqlite:///{(tmp_path / 'compliance.db').as_posix()}"))
        updated = client.put(
            "/api/v1/projects/demo-project/compliance",
            json={
                "residency_region": "westeurope",
                "auto_delete_days": 30,
                "legal_hold": True,
                "data_classification": "restricted",
            },
        )
        denied = client.post("/api/v1/agent/run", json={"prompt": "Classify residency"})
        retention = client.put("/api/v1/retention", json={"mode": "full"})

        assert updated.status_code == 200
        assert denied.status_code == 409
        assert denied.json()["code"] == "RESIDENCY_MISMATCH"
        assert retention.status_code == 409
        assert retention.json()["code"] == "LEGAL_HOLD_ACTIVE"
    finally:
        get_settings.cache_clear()
