from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_evidence_and_trust_endpoints_are_scoped_and_honest(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'evidence-api.db').as_posix()}"))

    superset = client.get("/api/v1/evidence/superset")
    routing = client.get("/api/v1/evidence/routing")
    audit = client.get("/api/v1/trust/audit-integrity")

    assert superset.status_code == 200
    assert superset.json()["evidence_type"] == "simulated_demo"
    metrics = superset.json()["metrics"]
    assert metrics["quality_regression_gate"]["claim_suppressed"] is False
    assert metrics["quality_regression_gate"]["status"] == "passed"
    assert metrics["quality_guard"]["fallback_count"] == 5
    assert metrics["claimable_full_cora_vs_large_original_savings"] is not None
    assert len(superset.json()["curated_scenario_evidence"]) == 4
    assert routing.status_code == 200
    assert routing.json()["deployment"]["experimental"] is True
    assert routing.json()["evidence_type"] == "simulated_demo"
    assert audit.status_code == 200
    assert audit.json()["valid"] is True
    assert audit.json()["scope_key"]


def test_evidence_endpoints_require_auth_when_enabled(tmp_path: Path, monkeypatch) -> None:
    test_api_key = "evidence-" + "test-key-at-least-24-chars"
    monkeypatch.setenv("CORA_REQUIRE_API_KEY", "true")
    monkeypatch.setenv("CORA_BOOTSTRAP_API_KEY", test_api_key)
    from app.settings import get_settings

    get_settings.cache_clear()
    try:
        client = TestClient(create_app(f"sqlite:///{(tmp_path / 'auth-evidence.db').as_posix()}"))
        assert client.get("/api/v1/evidence/superset").status_code == 401
        allowed = client.get(
            "/api/v1/evidence/superset",
            headers={"Authorization": f"Bearer {test_api_key}"},
        )
        assert allowed.status_code == 200
    finally:
        get_settings.cache_clear()