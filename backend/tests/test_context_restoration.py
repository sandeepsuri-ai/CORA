from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.reference_store import LocalReferenceStore


def test_reference_store_enforces_tenant_and_project_scope() -> None:
    store = LocalReferenceStore()
    entry = store.put(
        "original", tenant_id="tenant-a", project_id="project-a", retention_mode="full"
    )

    assert entry is not None
    assert store.get(entry.reference_id, tenant_id="tenant-a", project_id="project-a") is not None
    assert store.get(entry.reference_id, tenant_id="tenant-b", project_id="project-a") is None
    assert store.get(entry.reference_id, tenant_id="tenant-a", project_id="project-b") is None


def test_metadata_only_does_not_store_content() -> None:
    store = LocalReferenceStore()

    assert store.put(
        "secret", tenant_id="tenant-a", project_id="project-a", retention_mode="metadata_only"
    ) is None


def test_context_api_still_restores_redacted_content(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'restore.db').as_posix()}"))
    optimized = client.post(
        "/api/v1/context/optimize",
        json={"content": "INFO owner ada@example.com\nINFO ready\nINFO ready"},
    ).json()

    restored = client.get(f"/api/v1/context/retrieve/{optimized['compression_id']}")

    assert restored.status_code == 200
    assert "ada@example.com" not in restored.json()["content"]
    assert "[redacted-email]" in restored.json()["content"]

    audit = client.get("/api/v1/audit-logs?project_id=demo-project&limit=10").json()
    restoration = next(event for event in audit if event["event_type"] == "context.restore")
    assert restoration["status"] == "success"
    assert optimized["compression_id"] not in str(restoration)


def test_missing_reference_is_denied_without_identifier_in_audit(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'missing.db').as_posix()}"))
    missing_id = "00000000-0000-0000-0000-000000000000"

    response = client.get(f"/api/v1/context/retrieve/{missing_id}")

    assert response.status_code == 404
    audit = client.get("/api/v1/audit-logs?project_id=demo-project&limit=10").json()
    restoration = next(event for event in audit if event["event_type"] == "context.restore")
    assert restoration["status"] == "denied"
    assert missing_id not in str(restoration)
