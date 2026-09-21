from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app


ARMS = [
    {"name": "control", "route_strategy": "large_only", "weight": 1, "control": True},
    {"name": "cora", "route_strategy": "cora", "weight": 1, "control": False},
]


def create_running_experiment(client: TestClient) -> dict:
    created = client.post(
        "/api/v1/experiments", json={"name": "Routing A/B", "arms": ARMS}
    )
    assert created.status_code == 200
    started = client.post(
        f"/api/v1/experiments/{created.json()['id']}/start",
        json={"reason": "approved test"},
    )
    assert started.status_code == 200
    return started.json()


def test_assignment_is_persisted_before_execution_and_idempotent(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'experiments.db').as_posix()}"))
    experiment = create_running_experiment(client)
    engine = client.app.state.engine
    original_generate = engine.provider.generate
    observed_reservations: list[int] = []

    def generate(model, request, profile):
        with client.app.state.store.engine.connect() as connection:
            observed_reservations.append(
                connection.execute(text("SELECT COUNT(*) FROM experiment_assignments")).scalar_one()
            )
        return original_generate(model, request, profile)

    engine.provider.generate = generate
    payload = {
        "assignment_key": "stable-subject",
        "request": {"prompt": "Classify this experiment ticket", "retention_mode": "full"},
    }
    first = client.post(f"/api/v1/experiments/{experiment['id']}/run", json=payload)
    second = client.post(f"/api/v1/experiments/{experiment['id']}/run", json=payload)

    assert first.status_code == 200
    assert observed_reservations and observed_reservations[0] == 1
    assert first.json()["reused_assignment"] is False
    assert first.json()["outcome"]["all_attempts_included"] is True
    assert sum(first.json()["outcome"]["attempt_costs_usd"]) == first.json()["outcome"]["estimated_cost_usd"]
    assert first.json()["outcome"]["cost_breakdown"]["total_usd"] == first.json()["outcome"]["estimated_cost_usd"]
    assert second.status_code == 200
    assert second.json()["reused_assignment"] is True
    assert second.json()["outcome"] == first.json()["outcome"]
    assert len(observed_reservations) == first.json()["outcome"]["attempt_count"]

    summary = client.get(f"/api/v1/experiments/{experiment['id']}").json()
    assert summary["assignment_count"] == 1
    assert summary["statistical_significance"] is None
    assert summary["winner_arm"] is None


def test_rollback_assigns_future_keys_to_control_and_stop_blocks_runs(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'rollback.db').as_posix()}"))
    experiment = create_running_experiment(client)
    before_rollback = client.post(
        f"/api/v1/experiments/{experiment['id']}/run",
        json={
            "assignment_key": "existing-subject",
            "request": {"prompt": "Classify pre-rollback ticket", "retention_mode": "full"},
        },
    )
    assert before_rollback.status_code == 200
    rolled_back = client.post(
        f"/api/v1/experiments/{experiment['id']}/rollback",
        json={"reason": "cost threshold"},
    )
    run = client.post(
        f"/api/v1/experiments/{experiment['id']}/run",
        json={
            "assignment_key": "future-subject",
            "request": {"prompt": "Classify rollback ticket", "retention_mode": "full"},
        },
    )

    assert rolled_back.status_code == 200
    assert rolled_back.json()["status"] == "ROLLED_BACK"
    assert run.status_code == 200
    assert run.json()["assignment"]["arm_name"] == "control"

    existing_after_rollback = client.post(
        f"/api/v1/experiments/{experiment['id']}/run",
        json={
            "assignment_key": "existing-subject",
            "request": {"prompt": "Classify post-rollback ticket", "retention_mode": "full"},
        },
    )
    assert existing_after_rollback.status_code == 200
    assert existing_after_rollback.json()["reused_assignment"] is False
    assert existing_after_rollback.json()["assignment"]["arm_name"] == "control"

    repeated_after_rollback = client.post(
        f"/api/v1/experiments/{experiment['id']}/run",
        json={
            "assignment_key": "future-subject",
            "request": {"prompt": "Classify rollback ticket again", "retention_mode": "full"},
        },
    )
    assert repeated_after_rollback.json()["reused_assignment"] is True
    assert repeated_after_rollback.json()["assignment"]["arm_name"] == "control"

    other = create_running_experiment(client)
    stopped = client.post(
        f"/api/v1/experiments/{other['id']}/stop", json={"reason": "manual stop"}
    )
    blocked = client.post(
        f"/api/v1/experiments/{other['id']}/run",
        json={"assignment_key": "blocked", "request": {"prompt": "Classify blocked"}},
    )
    assert stopped.status_code == 200
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "EXPERIMENT_NOT_RUNNING"


def test_experiments_and_shadow_replays_are_project_isolated(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'experiment-isolation.db').as_posix()}"))
    project_a = client.post("/api/v1/projects", json={"name": "Project Alpha"}).json()
    project_b = client.post("/api/v1/projects", json={"name": "Project Beta"}).json()
    key_a = client.post(
        f"/api/v1/projects/{project_a['id']}/api-keys",
        json={"name": "Alpha admin", "roles": ["admin", "user"]},
    ).json()["secret"]
    key_b = client.post(
        f"/api/v1/projects/{project_b['id']}/api-keys",
        json={"name": "Beta admin", "roles": ["admin", "user"]},
    ).json()["secret"]
    headers_a = {"Authorization": f"Bearer {key_a}"}
    headers_b = {"Authorization": f"Bearer {key_b}"}
    experiment = client.post(
        "/api/v1/experiments",
        headers=headers_a,
        json={"name": "Private Alpha test", "arms": ARMS},
    ).json()

    hidden = client.get(
        f"/api/v1/experiments/{experiment['id']}", headers=headers_b
    )
    shadow = client.post(
        "/v1/chat/completions",
        headers=headers_b,
        json={
            "model": "large",
            "cora_shadow_mode": True,
            "messages": [{"role": "user", "content": "Classify Beta shadow"}],
        },
    )

    assert hidden.status_code == 404
    assert shadow.status_code == 200
    assert client.get("/api/v1/replays", headers=headers_a).json() == []
    assert len(client.get("/api/v1/replays", headers=headers_b).json()) == 1