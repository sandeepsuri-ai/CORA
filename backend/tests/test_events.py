from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_webhook_subscription_and_run_event_queue(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'events.db').as_posix()}"))
    webhook = client.post(
        "/api/v1/projects/demo-project/webhooks",
        json={"url": "https://events.example.test/cora", "event_types": ["run.completed"]},
    )
    run = client.post(
        "/api/v1/agent/run",
        json={"prompt": "Classify this support ticket: Queue event"},
    )
    events = client.get("/api/v1/events")

    assert webhook.status_code == 200
    assert run.status_code == 200
    assert events.status_code == 200
    assert events.json()[0]["event_type"] == "run.completed"
    assert events.json()[0]["payload"]["run_id"] == run.json()["run_id"]


def test_remote_webhook_requires_https(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'unsafe.db').as_posix()}"))

    response = client.post(
        "/api/v1/projects/demo-project/webhooks",
        json={"url": "http://private.example.test/hook", "event_types": ["run.completed"]},
    )

    assert response.status_code == 422


def test_webhook_rejects_private_and_credentialed_targets(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'webhook-security.db').as_posix()}"))

    for url in (
        "https://169.254.169.254/latest",
        "https://127.0.0.2/hook",
        "https://user:secret@hooks.example/events",
        "https://hooks.example/events?token=secret",
    ):
        response = client.post(
            "/api/v1/projects/demo-project/webhooks",
            json={"url": url, "event_types": ["run.completed"]},
        )
        assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
