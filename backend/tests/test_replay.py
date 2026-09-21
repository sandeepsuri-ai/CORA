from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def client_for(tmp_path: Path) -> TestClient:
    return TestClient(create_app(f"sqlite:///{(tmp_path / 'replay.db').as_posix()}"))


def test_trace_only_replay_has_zero_provider_cost(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    original = client.post(
        "/api/v1/agent/run",
        json={"prompt": "Classify this support ticket: Replay trace"},
    ).json()

    replay = client.post(
        "/api/v1/replay",
        json={"original_run_id": original["run_id"], "mode": "trace-only"},
    )

    assert replay.status_code == 200
    assert replay.json()["provider_calls"] == 0
    assert replay.json()["cost_delta_usd"] == 0
    assert replay.json()["trace"] == original["trace"]


def test_shadow_replay_reroutes_without_replacing_original(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    original = client.post(
        "/api/v1/agent/run",
        json={"prompt": "Classify this support ticket: Replay shadow"},
    ).json()

    replay = client.post(
        "/v1/batch/offline-replay",
        json={"original_run_id": original["run_id"], "mode": "shadow"},
    )

    assert replay.status_code == 200
    assert replay.json()["replay_run_id"] != original["run_id"]
    assert replay.json()["provider_calls"] >= 1
    assert replay.json()["selected_models"] == ["mock-small"]


def test_metadata_only_run_cannot_be_replayed(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.put("/api/v1/retention", json={"mode": "metadata_only"})
    original = client.post(
        "/api/v1/agent/run",
        json={"prompt": "Classify this support ticket: No replay"},
    ).json()

    replay = client.post(
        "/api/v1/replay",
        json={"original_run_id": original["run_id"], "mode": "trace-only"},
    )

    assert replay.status_code == 409
    assert replay.json()["code"] == "CONTENT_NOT_RETAINED"
