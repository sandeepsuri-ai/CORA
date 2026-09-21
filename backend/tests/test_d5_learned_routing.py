from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.schemas import AgentRunRequest


ARMS = [
    {"name": "control", "route_strategy": "large_only", "weight": 1, "control": True},
    {"name": "candidate", "route_strategy": "medium_only", "weight": 1, "control": False},
]


def test_experiment_evidence_promotes_and_rolls_back_policy(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{(tmp_path / 'learned.db').as_posix()}")
    client = TestClient(app)
    store = app.state.store
    experiment = store.create_experiment(
        "demo-tenant", "demo-project", "Policy evidence", ARMS
    )
    for index, (arm, cost, quality) in enumerate(
        [("control", 0.002, 0.95), ("candidate", 0.001, 0.95)]
    ):
        reserved, created = store.reserve_experiment_assignment(
            experiment_id=experiment["id"],
            tenant_id="demo-tenant",
            project_id="demo-project",
            assignment_key_hash=f"hash-{index}",
            arm_name=arm,
            bucket=index,
            hash_algorithm="sha256-v1",
        )
        assert created is True
        store.complete_experiment_assignment(
            reserved["id"],
            "demo-tenant",
            "demo-project",
            f"run-{index}",
            {
                "execution_status": "COMPLETED",
                "status": "COMPLETED",
                "estimated_cost_usd": cost,
                "quality_score": quality,
                "latency_ms": 100,
            },
        )

    proposed = client.post(
        "/api/v1/routing-policies/propose",
        json={
            "experiment_id": experiment["id"],
            "candidate_arm": "candidate",
            "minimum_samples_per_arm": 1,
            "max_quality_regression": 0.01,
            "max_cost_increase_percent": 0,
        },
    )
    assert proposed.status_code == 200
    assert proposed.json()["status"] == "PROPOSED"
    assert proposed.json()["evidence"]["simulated_demo_data"] is True

    policy_id = proposed.json()["id"]
    promoted = client.post(
        f"/api/v1/routing-policies/{policy_id}/promote",
        json={"reason": "experiment guardrails passed"},
    )
    routed = client.post(
        "/api/v1/agent/run", json={"prompt": "Classify learned route"}
    )
    drift = client.post(f"/api/v1/routing-policies/{policy_id}/evaluate-drift")

    assert promoted.status_code == 200
    assert promoted.json()["status"] == "ACTIVE"
    assert routed.json()["attempts"][0]["model_id"] == "mock-medium"
    assert drift.json()["paused"] is False

    rolled_back = client.post(
        f"/api/v1/routing-policies/{policy_id}/rollback",
        json={"reason": "operator rollback"},
    )
    after = client.post(
        "/api/v1/agent/run", json={"prompt": "Classify default route after rollback"}
    )
    assert rolled_back.json()["status"] == "ROLLED_BACK"
    assert client.get("/api/v1/routing-policies/active").json() is None
    assert after.json()["attempts"][0]["model_id"] == "mock-small"


def test_insufficient_evidence_cannot_be_promoted(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{(tmp_path / 'insufficient.db').as_posix()}")
    client = TestClient(app)
    experiment = app.state.store.create_experiment(
        "demo-tenant", "demo-project", "No evidence", ARMS
    )

    response = client.post(
        "/api/v1/routing-policies/propose",
        json={
            "experiment_id": experiment["id"],
            "candidate_arm": "candidate",
            "minimum_samples_per_arm": 1,
        },
    )

    assert response.status_code == 409
    assert response.json()["code"] == "INSUFFICIENT_EXPERIMENT_EVIDENCE"


def test_tampered_policy_evidence_cannot_be_promoted(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{(tmp_path / 'tampered.db').as_posix()}")
    store = app.state.store
    experiment = store.create_experiment("demo-tenant", "demo-project", "Evidence", ARMS)
    proposal = store.create_routing_policy_proposal(
        "demo-tenant",
        "demo-project",
        experiment["id"],
        "medium_only",
        {"quality_regression": 0, "candidate_metrics": {"average_quality_score": 1}},
        0.01,
    )
    with store.engine.begin() as connection:
        connection.execute(
            text("UPDATE learned_routing_policies SET evidence_json = :value WHERE id = :id"),
            {"value": '{"quality_regression":0.5}', "id": proposal["id"]},
        )

    response = TestClient(app).post(
        f"/api/v1/routing-policies/{proposal['id']}/promote",
        json={"reason": "should fail"},
    )

    assert response.status_code == 409


def test_cache_version_changes_when_policy_is_promoted(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{(tmp_path / 'cache-policy.db').as_posix()}")
    store = app.state.store
    engine = app.state.engine
    request = AgentRunRequest(
        prompt="Classify cache policy",
        tenant_id="demo-tenant",
        project_id="demo-project",
    )
    before = engine._cache_behavior_version(request)
    experiment = store.create_experiment("demo-tenant", "demo-project", "Cache", ARMS)
    proposal = store.create_routing_policy_proposal(
        "demo-tenant", "demo-project", experiment["id"], "medium_only",
        {"quality_regression": 0, "candidate_metrics": {"average_quality_score": 1}},
        0.01,
    )
    store.promote_routing_policy(proposal["id"], "demo-tenant", "demo-project")

    assert engine._cache_behavior_version(request) != before
