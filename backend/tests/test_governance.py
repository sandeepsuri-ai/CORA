from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import ProjectPolicyRecord, ProjectQuotaRecord, ProjectRecord, TenantRecord
from app.main import create_app


def setup_project(tmp_path: Path) -> tuple[TestClient, str, str]:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'governance.db').as_posix()}"))
    project = client.post("/api/v1/projects", json={"name": "Production AI"}).json()
    key = client.post(
        f"/api/v1/projects/{project['id']}/api-keys",
        json={"name": "application", "roles": ["user", "admin", "billing_reader"]},
    ).json()
    return client, project["id"], key["secret"]


def auth(secret: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {secret}"}


def test_cors_preflight_allows_authenticated_put(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'cors.db').as_posix()}"))

    response = client.options(
        "/api/v1/projects/demo-project/policy",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type,x-api-key",
        },
    )

    assert response.status_code == 200
    assert "PUT" in response.headers["access-control-allow-methods"]
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "authorization" in allowed_headers
    assert "x-api-key" in allowed_headers


def test_api_key_scopes_run_and_secret_is_not_listed(tmp_path: Path) -> None:
    client, project_id, secret = setup_project(tmp_path)

    response = client.post(
        "/api/v1/agent/run",
        headers=auth(secret),
        json={"prompt": "Classify this support ticket: Reset password key"},
    )
    keys = client.get(f"/api/v1/projects/{project_id}/api-keys", headers=auth(secret)).json()

    assert response.status_code == 200
    assert response.json()["project_id"] == project_id
    assert keys[0]["prefix"] == secret[:12]
    assert "secret" not in keys[0]


def test_quota_blocks_requests_after_limit(tmp_path: Path) -> None:
    client, project_id, secret = setup_project(tmp_path)
    client.put(
        f"/api/v1/projects/{project_id}/quota",
        headers=auth(secret),
        json={"monthly_requests": 1, "monthly_tokens": 100000, "monthly_cost_usd": 100},
    )
    first = client.post(
        "/api/v1/agent/run",
        headers=auth(secret),
        json={"prompt": "Classify this support ticket: First quota request"},
    )
    second = client.post(
        "/api/v1/agent/run",
        headers=auth(secret),
        json={"prompt": "Classify this support ticket: Second quota request"},
    )

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json()["code"] == "QUOTA_EXCEEDED"


def test_revoked_key_is_rejected(tmp_path: Path) -> None:
    client, project_id, secret = setup_project(tmp_path)
    keys = client.get(f"/api/v1/projects/{project_id}/api-keys", headers=auth(secret)).json()

    revoked = client.post(
        f"/api/v1/projects/{project_id}/api-keys/{keys[0]['id']}/revoke",
        headers=auth(secret),
    )
    denied = client.get(f"/api/v1/projects/{project_id}", headers=auth(secret))

    assert revoked.status_code == 200
    assert denied.status_code == 401


def test_evaluate_rejects_an_invalid_api_key(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'evaluate-auth.db').as_posix()}"))

    response = client.post(
        "/api/v1/evaluate",
        headers=auth("invalid-key"),
        json={"task_type": "classification", "candidate": {"label": "ok"}},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_API_KEY"


def test_usage_billing_and_audit_are_project_scoped(tmp_path: Path) -> None:
    client, project_id, secret = setup_project(tmp_path)
    client.post(
        "/v1/chat/completions",
        headers=auth(secret),
        json={"model": "cora-auto", "messages": [{"role": "user", "content": "Classify this support ticket: Meter me"}]},
    )

    billing = client.get(f"/api/v1/billing/export?project_id={project_id}", headers=auth(secret))
    audit = client.get(f"/api/v1/audit-logs?project_id={project_id}", headers=auth(secret))

    assert billing.status_code == 200
    assert billing.json()["requests"] == 1
    assert billing.json()["authoritative_billing"] is False
    assert billing.json()["estimated_savings_usd"] >= 0
    assert any(event["event_type"] == "run.completed" for event in audit.json())


def test_metadata_only_retention_removes_content_from_history(tmp_path: Path) -> None:
    client, _, secret = setup_project(tmp_path)
    client.put("/api/v1/retention", headers=auth(secret), json={"mode": "metadata_only"})
    run = client.post(
        "/api/v1/agent/run",
        headers=auth(secret),
        json={"prompt": "Rewrite contact person@example.com about the incident"},
    ).json()

    stored = client.get(f"/api/v1/runs/{run['run_id']}", headers=auth(secret))

    assert stored.status_code == 200
    assert stored.json()["answer"] is None
    assert all(attempt["answer"] is None for attempt in stored.json()["attempts"])


def test_api_key_cannot_read_another_projects_run(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'isolation.db').as_posix()}"))
    project_a = client.post("/api/v1/projects", json={"name": "Project Alpha"}).json()
    project_b = client.post("/api/v1/projects", json={"name": "Project Beta"}).json()
    key_a = client.post(f"/api/v1/projects/{project_a['id']}/api-keys", json={"name": "Alpha key", "roles": ["user"]}).json()["secret"]
    key_b = client.post(f"/api/v1/projects/{project_b['id']}/api-keys", json={"name": "Beta key", "roles": ["user"]}).json()["secret"]
    run_b = client.post(
        "/api/v1/agent/run",
        headers=auth(key_b),
        json={"prompt": "Classify this support ticket: Beta only"},
    ).json()

    denied = client.get(f"/api/v1/runs/{run_b['run_id']}", headers=auth(key_a))

    assert denied.status_code == 404


def test_admin_cannot_read_or_mutate_another_tenants_controls(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{(tmp_path / 'tenant-controls.db').as_posix()}")
    client = TestClient(app)
    project_a = client.post("/api/v1/projects", json={"name": "Tenant A"}).json()
    key_a = client.post(
        f"/api/v1/projects/{project_a['id']}/api-keys",
        json={"name": "Tenant A admin", "roles": ["admin"]},
    ).json()["secret"]
    with Session(app.state.store.engine) as session:
        session.add(TenantRecord(id="tenant-b", name="Tenant B"))
        session.add(ProjectRecord(id="project-b", tenant_id="tenant-b", name="Tenant B project"))
        session.add(ProjectQuotaRecord(project_id="project-b"))
        session.add(ProjectPolicyRecord(project_id="project-b"))
        session.commit()

    headers = auth(key_a)
    assert client.get("/api/v1/projects/project-b/quota", headers=headers).status_code == 404
    assert client.put(
        "/api/v1/projects/project-b/quota",
        headers=headers,
        json={"monthly_requests": 10, "monthly_tokens": 1000, "monthly_cost_usd": 10},
    ).status_code == 404
    assert client.get("/api/v1/projects/project-b/policy", headers=headers).status_code == 404
    assert client.put(
        "/api/v1/projects/project-b/policy",
        headers=headers,
        json={
            "min_quality": 0.9,
            "max_cost_usd": 1,
            "max_latency_ms": 10000,
            "allowed_tiers": ["large"],
        },
    ).status_code == 404


def test_metadata_only_retention_hides_prompt_preview(tmp_path: Path) -> None:
    client, _, secret = setup_project(tmp_path)
    client.put("/api/v1/retention", headers=auth(secret), json={"mode": "metadata_only"})
    run = client.post(
        "/api/v1/agent/run",
        headers=auth(secret),
        json={"prompt": "Rewrite contact audit-marker@example.invalid"},
    ).json()

    rows = client.get("/api/v1/runs", headers=auth(secret)).json()
    stored = next(row for row in rows if row["run_id"] == run["run_id"])

    assert stored["prompt_preview"] == "[content not retained]"
