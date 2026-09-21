from app.routing_model import (
    EVIDENCE_TYPE,
    HardConstraints,
    RoutingFeatures,
    RoutingSuggestion,
    allocate_canary,
    assign_fixture_splits,
    build_model,
    evaluate,
    kill_switch_decision,
    suggest,
)
from scripts.generate_routing_policy_evidence import build_evidence


def observations() -> list[dict[str, object]]:
    rows = []
    for index in range(10):
        for strategy in ("cora", "large_only"):
            rows.append(
                {
                    "fixture_id": f"fixture-{index}",
                    "task_type": "classification" if index % 2 else "summarization",
                    "risk_level": "low" if index < 7 else "high",
                    "strategy": strategy,
                    "passed": strategy == "large_only" or index != 8,
                    "estimated_cost_usd": 0.001 if strategy == "cora" else 0.002,
                }
            )
    return rows


def test_fixed_splits_are_deterministic_and_disjoint() -> None:
    first = assign_fixture_splits((f"fixture-{index}" for index in range(10)), "seed")
    second = assign_fixture_splits(reversed([f"fixture-{index}" for index in range(10)]), "seed")

    assert first == second
    assert {name: len(ids) for name, ids in first.items()} == {
        "train": 6,
        "validation": 2,
        "holdout": 2,
    }
    assert not (set(first["train"]) & set(first["validation"]))
    assert not (set(first["train"]) & set(first["holdout"]))
    assert not (set(first["validation"]) & set(first["holdout"]))


def test_suggest_is_guarded_and_uses_deterministic_fallback() -> None:
    model = build_model(observations(), "seed")
    constraints = HardConstraints(
        allowed_strategies=frozenset({"cora", "large_only"}),
        fallback_strategy="cora",
    )

    decision = suggest(
        model,
        RoutingFeatures(task_type="classification", risk_level="low"),
        ["large_only", "cora"],
        constraints,
    )
    fallback = suggest(
        model,
        RoutingFeatures(task_type="unknown", risk_level="unknown"),
        ["unsupported"],
        constraints,
    )

    assert decision.accepted is True
    assert decision.strategy in constraints.allowed_strategies
    assert fallback.strategy == "cora"
    assert fallback.success_probability == 0.0


def test_unsafe_suggestion_is_rejected_by_hard_constraint_guard() -> None:
    unsafe = RoutingSuggestion(
        strategy="small_only",
        success_probability=0.999,
        model_version="unsafe-test",
        evidence_type=EVIDENCE_TYPE,
        lookup_key="injected",
    )
    constraints = HardConstraints(
        allowed_strategies=frozenset({"cora", "large_only"}),
        fallback_strategy="cora",
    )

    decision = evaluate(unsafe, constraints)

    assert decision.accepted is False
    assert decision.reason == "strategy_not_allowed"
    assert decision.strategy == "cora"
    assert decision.fallback_used is True


def test_kill_switch_overrides_suggestion_and_canary() -> None:
    suggestion = RoutingSuggestion(
        strategy="large_only",
        success_probability=0.99,
        model_version="test",
        evidence_type=EVIDENCE_TYPE,
        lookup_key="test",
    )
    constraints = HardConstraints(
        allowed_strategies=frozenset({"cora", "large_only"}),
        fallback_strategy="cora",
        kill_switch_active=True,
    )

    guarded = evaluate(suggestion, constraints)
    first = allocate_canary(
        "request-17", "large_only", allocation_percent=5, kill_switch_active=True
    )
    second = allocate_canary(
        "request-17", "large_only", allocation_percent=5, kill_switch_active=True
    )
    killed = kill_switch_decision("large_only", active=True)

    assert guarded.reason == "kill_switch_active"
    assert guarded.strategy == "cora"
    assert first == second
    assert first.canary is False
    assert first.strategy == "cora"
    assert killed.strategy == "cora"


def test_generated_evidence_is_hashed_calibrated_and_honest() -> None:
    artifact = build_evidence()

    assert artifact["status"] == "experimental"
    assert artifact["production_router"] is False
    assert artifact["evidence_type"] == "simulated_demo"
    assert artifact["dataset"]["observation_count"] == 32
    assert artifact["dataset"]["unique_fixture_count"] == 16
    assert len(artifact["dataset"]["source_sha256"]["benchmark"]) == 64
    assert len(artifact["dataset"]["source_sha256"]["outcomes"]) == 64
    assert len(artifact["dataset"]["observations_sha256"]) == 64
    assert artifact["splits"]["train"]["fixture_count"] == 10
    assert artifact["splits"]["validation"]["fixture_count"] == 3
    assert artifact["splits"]["holdout"]["fixture_count"] == 3
    assert artifact["split_protocol"] == {
        "seed": "cora-wave2-routing-20260918",
        "assignment": "sha256_seeded_fixture_rank",
        "target_proportions": {"train": 0.6, "validation": 0.2, "holdout": 0.2},
    }
    assert "ece" in artifact["metrics"]["validation"]["candidate_calibration"]
    assert "ece" in artifact["metrics"]["holdout"]["candidate_calibration"]
    assert (
        artifact["metrics"]["holdout"]["baseline_comparison"]["baseline_strategy"]
        == "large_only"
    )
    assert artifact["deployment"]["default_canary_allocation_percent"] == 0
    assert artifact["deployment"]["kill_switch"]["overrides_suggestions"] is True
    assert any("not a trained production router" in item for item in artifact["limitations"])