from app.experiments import assign_experiment_arm
from app.database import RunStore

from concurrent.futures import ThreadPoolExecutor


ARMS = [
    {"name": "control", "route_strategy": "large_only", "weight": 1, "control": True},
    {"name": "cora", "route_strategy": "cora", "weight": 3, "control": False},
]


def test_assignment_is_deterministic_and_does_not_retain_raw_key() -> None:
    first = assign_experiment_arm("experiment-1", "private-salt", "customer@example.com", ARMS)
    second = assign_experiment_arm("experiment-1", "private-salt", "customer@example.com", ARMS)

    assert first == second
    assert first.assignment_key_hash != "customer@example.com"
    assert first.assignment_key_hash != __import__("hashlib").sha256(
        b"customer@example.com"
    ).hexdigest()
    assert len(first.assignment_key_hash) == 64
    assert 0 <= first.bucket < 10_000


def test_weighted_assignment_uses_all_arms_deterministically() -> None:
    assignments = [
        assign_experiment_arm("experiment-1", "private-salt", f"subject-{index}", ARMS)
        for index in range(200)
    ]
    counts = {
        name: sum(assignment.arm_name == name for assignment in assignments)
        for name in {"control", "cora"}
    }

    assert counts["control"] > 0
    assert counts["cora"] > counts["control"]


def test_concurrent_reservation_is_idempotent(tmp_path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'assignment-race.db').as_posix()}")
    experiment = store.create_experiment("tenant", "project", "Race test", ARMS)
    assignment = assign_experiment_arm(
        experiment["id"], "test-salt", "stable-subject", ARMS
    )

    def reserve():
        return store.reserve_experiment_assignment(
            experiment_id=experiment["id"],
            tenant_id="tenant",
            project_id="project",
            assignment_key_hash=assignment.assignment_key_hash,
            arm_name=assignment.arm_name,
            bucket=assignment.bucket,
            hash_algorithm=assignment.hash_algorithm,
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: reserve(), range(8)))

    assert len({result[0]["id"] for result in results}) == 1
    assert sum(result[1] for result in results) == 1