import hashlib
import json
from pathlib import Path

import pytest

from app.configuration import REPOSITORY_ROOT, load_benchmark_dataset
from app.database import RunStore
from app.engine import CoraEngine, MockProvider, PASS_MODEL
from app.optimization_benchmark import (
    METRIC_PROVENANCE_VALUES,
    benchmark_arm_manifest,
    run_optimization_benchmark,
    run_superset_benchmark,
    summarize_outcomes,
)
from app.schemas import BenchmarkFixture


DATASET_PATH = REPOSITORY_ROOT / "data" / "benchmarks" / "cora-superset-v1.json"
UNFAVORABLE_TAGS = {
    "no_benefit",
    "quality_degradation",
    "cache_rejection",
    "failed_routing",
    "negative_savings",
    "exact_quote",
    "record_complete_numerical",
    "rare_error_log",
    "contradictory_rag",
    "citation_rag",
}
QUALITY_GUARD_FIXTURE_IDS = {
    "sup-eval-positive-compression",
    "sup-eval-redundant-json",
    "sup-eval-redundant-log",
    "sup-eval-redundant-tool",
    "sup-eval-redundant-conversation",
}


def test_pure_summary_uses_eligible_denominators() -> None:
    outcomes = [
        {
            "verified_success": True,
            "estimated_cost_usd": 3.0,
            "retry_count": 1,
            "escalated": True,
            "compression_applied": True,
            "information_loss_failure": True,
        },
        {
            "verified_success": True,
            "estimated_cost_usd": 4.0,
            "cache_hit": True,
            "compression_applied": True,
        },
        {
            "verified_success": False,
            "estimated_cost_usd": 5.0,
            "review_required": True,
        },
    ]

    summary = summarize_outcomes(outcomes)

    assert summary["cost_per_verified_success_usd"] == pytest.approx(6.0)
    assert summary["retry_rate"] == pytest.approx(0.5)
    assert summary["escalation_rate"] == pytest.approx(0.5)
    assert summary["review_rate"] == pytest.approx(1 / 3, abs=0.0001)
    assert summary["information_loss_failure_rate"] == pytest.approx(0.5)
    assert summary["denominators"] == {
        "requests": 3,
        "verified_successes": 2,
        "routed_requests": 2,
        "compressed_requests": 2,
    }


def test_pure_summary_does_not_claim_rates_without_eligible_cases() -> None:
    summary = summarize_outcomes([
        {"verified_success": True, "cache_hit": True, "estimated_cost_usd": 0.0}
    ])

    assert summary["retry_rate"] is None
    assert summary["escalation_rate"] is None
    assert summary["information_loss_failure_rate"] is None


def test_compressed_arm_measures_canonical_optimizer_output(tmp_path: Path) -> None:
    context = json.dumps([
        {"service": "checkout", "region": "east", "status": "healthy"}
        for _ in range(25)
    ], indent=2)
    fixture = BenchmarkFixture(
        id="benchmark-repeated-json",
        split="evaluation",
        prompt="Summarize the repeated service records.",
        context=context,
        task_type="summarization",
        quality_threshold=0.75,
        risk_level="low",
        eligible_tiers=["small", "medium", "large"],
        verification_methods=["non_empty"],
        expected_route=["small"],
        workload="positive_compression_json",
        compression_expectation="beneficial",
    )
    store = RunStore(f"sqlite:///{(tmp_path / 'optimizer.db').as_posix()}")
    engine = CoraEngine(store, provider=MockProvider(), pass_model=PASS_MODEL)

    try:
        result = run_optimization_benchmark(engine, [fixture])
    finally:
        store.engine.dispose()

    items = {item["strategy"]: item for item in result["items"]}
    original = items["large_original"]
    compressed = items["large_compressed"]
    assert compressed["optimization"]["changed"] is True
    assert compressed["optimization"]["optimized_context_tokens"] < (
        compressed["optimization"]["original_context_tokens"]
    )
    assert compressed["input_tokens"] < original["input_tokens"]
    assert compressed["optimization"]["metric_source"] != "fixture_discount"


def test_frozen_dataset_has_stable_split_seed_and_provenance() -> None:
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    dataset = load_benchmark_dataset("cora-superset-v1")

    assert dataset.version == "1.1.0"
    assert dataset.frozen_at == "2026-09-18T00:00:00Z"
    assert raw["dataset_seed"] == 20260918
    assert raw["split_seed"] == 6106
    assert raw["split_assignment"] == "fixed_by_fixture_id"
    assert raw["provenance"] == {
        "fixture_source": "synthetic_authored",
        "expected_answer_source": "deterministic_fixture",
        "host_model_usage_included": False,
    }
    assert set(raw["metric_provenance"]) == METRIC_PROVENANCE_VALUES
    assert len(dataset.fixtures) == 22
    assert sum(fixture.split == "development" for fixture in dataset.fixtures) == 4
    assert sum(fixture.split == "evaluation" for fixture in dataset.fixtures) == 18
    assert len({fixture["fixture_seed"] for fixture in raw["fixtures"]}) == 22


def test_frozen_dataset_checksum_is_stable() -> None:
    canonical_bytes = DATASET_PATH.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(canonical_bytes).hexdigest() == (
        "0b27e9fb280d659979498bbde9834f80a272925a8a1a45871e389a1de946d406"
    )


def test_comparable_arm_manifest_is_complete_and_does_not_invent_results() -> None:
    manifest = {arm["arm_id"]: arm for arm in benchmark_arm_manifest()}

    assert set(manifest) == {
        "unoptimized_large",
        "compression_only",
        "routing_only",
        "cache_only",
        "full_builtin",
        "adapter",
    }
    assert all(
        arm["comparison_protocol"] == "same_frozen_fixture_ids_and_verifiers"
        for arm in manifest.values()
    )
    assert manifest["cache_only"]["availability"] == "builtin"
    assert manifest["cache_only"]["execution_status"] == "not_run"
    assert manifest["cache_only"]["metric_provenance"] is None
    assert manifest["adapter"]["availability"] == "adapter_not_configured"
    assert manifest["adapter"]["execution_status"] == "not_run"
    assert manifest["adapter"]["metric_provenance"] is None
    assert manifest["adapter"]["result_strategy"] is None


def test_unfavorable_and_required_workloads_are_first_class_cases() -> None:
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    tags = {tag for fixture in raw["fixtures"] for tag in fixture["case_tags"]}

    assert tags >= UNFAVORABLE_TAGS
    assert tags >= {"positive_compression", "tool_call", "ad_quality", "policy_sensitive"}
    evaluation_tags = {
        tag
        for fixture in raw["fixtures"]
        if fixture["split"] == "evaluation"
        for tag in fixture["case_tags"]
    }
    assert evaluation_tags >= UNFAVORABLE_TAGS


def test_redundant_workloads_cover_wave_two_context_shapes() -> None:
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    workloads = {
        fixture["workload"]
        for fixture in raw["fixtures"]
        if fixture["split"] == "evaluation"
    }

    assert workloads >= {
        "redundant_json",
        "redundant_log",
        "redundant_tool_output",
        "redundant_rag",
        "redundant_conversation",
    }


def _run_frozen_evaluation(database_path: Path) -> dict:
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    fixtures = [
        fixture
        for fixture in load_benchmark_dataset("cora-superset-v1").fixtures
        if fixture.split == "evaluation"
    ]
    evaluation_fixture_ids = {fixture.id for fixture in fixtures}
    case_tags_by_fixture = {
        fixture["id"]: set(fixture["case_tags"])
        for fixture in raw["fixtures"]
        if fixture["id"] in evaluation_fixture_ids
    }
    store = RunStore(f"sqlite:///{database_path.as_posix()}")

    def engine_factory() -> CoraEngine:
        return CoraEngine(store, provider=MockProvider(), pass_model=PASS_MODEL)

    try:
        return run_superset_benchmark(
            engine_factory(),
            fixtures,
            case_tags_by_fixture=case_tags_by_fixture,
            engine_factory=engine_factory,
        )
    finally:
        store.engine.dispose()


@pytest.fixture(scope="module")
def frozen_evaluation_result(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return _run_frozen_evaluation(
        tmp_path_factory.mktemp("quality-guard") / "evaluation.db"
    )


def test_quality_guard_contains_all_five_prior_six_percent_regressions(
    frozen_evaluation_result: dict,
) -> None:
    items = {
        (item["strategy"], item["fixture_id"]): item
        for item in frozen_evaluation_result["items"]
    }

    for fixture_id in QUALITY_GUARD_FIXTURE_IDS:
        original = items[("large_original", fixture_id)]
        compressed = items[("large_compressed", fixture_id)]
        full = items[("full_cora", fixture_id)]
        guard = full["quality_guard"]
        attempts = full["attempt_evidence"]

        assert compressed["quality_score"] - original["quality_score"] == pytest.approx(0)
        assert full["quality_score"] - original["quality_score"] >= -0.02
        assert guard["status"] == "fallback_passed"
        assert guard["candidate_quality"] == pytest.approx(0.9267)
        assert guard["required_floor"] == pytest.approx(
            original["quality_score"] - 0.02
        )
        assert guard["fallback_used"] is True
        assert guard["candidate_model_path"] == ["mock-small"]
        assert guard["fallback_model_path"] == ["mock-large"]
        assert [attempt["phase"] for attempt in attempts] == [
            "candidate",
            "fallback",
        ]
        assert [attempt["disposition"] for attempt in attempts] == [
            "claim_quality_rejected",
            "accepted",
        ]
        assert full["attempts"] == ["mock-small", "mock-large"]
        assert full["estimated_cost_usd"] == pytest.approx(
            guard["candidate_cost_usd"]
            + guard["fallback_cost_usd"]
            + guard["guard_overhead_cost_usd"]
        )
        assert full["estimated_cost_usd"] == pytest.approx(sum(
            attempt["estimated_cost_usd"] for attempt in attempts
        ))
        assert full["tokens"] == sum(
            attempt["input_tokens"] + attempt["output_tokens"]
            for attempt in attempts
        ) + guard["guard_overhead_tokens"]
        assert all(attempt["verifications"] for attempt in attempts)
        assert any(
            action["action"] == "claim_quality_rejection"
            and action["attribution"] == "quality_guard"
            for action in full["recovery_actions"]
        )
        assert not any(
            action.get("attribution") == "compression_loss"
            for action in full["recovery_actions"]
        )

    full_items = [
        item for item in frozen_evaluation_result["items"]
        if item["strategy"] == "full_cora"
    ]
    full_row = next(
        row for row in frozen_evaluation_result["results"]
        if row["strategy"] == "full_cora"
    )
    aggregate_guard = frozen_evaluation_result["metrics"]["quality_guard"]
    assert aggregate_guard["fallback_count"] == 5
    assert aggregate_guard["fallback_cost_usd"] == pytest.approx(sum(
        item["quality_guard"]["fallback_cost_usd"] for item in full_items
    ))
    assert full_row["estimated_cost_usd"] == pytest.approx(sum(
        item["estimated_cost_usd"] for item in full_items
    ))
    assert full_row["total_tokens"] == sum(item["tokens"] for item in full_items)


def test_quality_guard_does_not_fallback_for_already_safe_fixtures(
    frozen_evaluation_result: dict,
) -> None:
    unaffected = [
        item for item in frozen_evaluation_result["items"]
        if item["strategy"] == "full_cora"
        and item["fixture_id"] not in QUALITY_GUARD_FIXTURE_IDS
    ]

    assert unaffected
    assert all(not item["quality_guard"]["fallback_used"] for item in unaffected)
    assert all(not item["quality_guard"]["fallback_model_path"] for item in unaffected)
    assert all(
        {attempt["phase"] for attempt in item["attempt_evidence"]} == {"candidate"}
        for item in unaffected
    )


def test_frozen_evaluation_output_is_deterministic(tmp_path: Path) -> None:
    first = _run_frozen_evaluation(tmp_path / "first.db")
    second = _run_frozen_evaluation(tmp_path / "second.db")

    assert first == second
    assert len(first["items"]) == 18 * 5
    assert len(first["metrics"]["paired_deltas"]) == 18
    assert first["metrics"]["loss_cases"]
    cache_row = next(
        row for row in first["results"] if row["strategy"] == "cache_only"
    )
    cache_manifest = next(
        arm for arm in first["arm_manifest"] if arm["arm_id"] == "cache_only"
    )
    assert cache_manifest["execution_status"] == "completed"
    assert cache_manifest["metric_provenance"] == "simulated_demo"
    assert cache_row["setup_cost_included"] is True
    assert 0 < cache_row["cache_hit_rate"] < 1
    assert 0 < cache_row["cache_rejection_rate"] < 1
    assert cache_row["denominators"]["routed_requests"] == sum(
        item["cache_rejected"]
        for item in first["items"]
        if item["strategy"] == "cache_only"
    )
    assert {arm["arm_id"] for arm in first["arm_manifest"]} == {
        "unoptimized_large",
        "compression_only",
        "routing_only",
        "cache_only",
        "full_builtin",
        "adapter",
    }
    assert {
        case["fixture_id"] for case in first["unfavorable_cases"]
    } == {
        fixture["id"]
        for fixture in json.loads(DATASET_PATH.read_text(encoding="utf-8"))["fixtures"]
        if fixture["split"] == "evaluation"
        and set(fixture["case_tags"]) & UNFAVORABLE_TAGS
    }
    assert all(
        case["metric_provenance"] == "simulated_demo"
        for case in first["unfavorable_cases"]
    )