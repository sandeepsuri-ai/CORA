from pathlib import Path

import pytest

from app.benchmark_metrics import wilson_interval
from app.database import RunStore
from app.engine import CoraEngine, MODELS, MockProvider


def benchmark(tmp_path: Path) -> dict:
    return CoraEngine(RunStore(f"sqlite:///{(tmp_path / 'credibility.db').as_posix()}")).benchmark(
        ["large_only", "small_only", "static", "cora"]
    )


def test_benchmark_is_frozen_and_covers_difficulty(tmp_path: Path) -> None:
    result = benchmark(tmp_path)

    assert result["dataset_version"] == "1.0.0"
    assert result["dataset_frozen_at"] == "2026-09-17T00:00:00Z"
    assert result["fixture_count"] == 24
    assert set(result["metrics"]["difficulty_distribution"]) == {"easy", "medium", "hard"}


def test_every_total_includes_verification_cost(tmp_path: Path) -> None:
    result = benchmark(tmp_path)

    for row in result["results"]:
        assert row["total_estimated_cost_usd"] == pytest.approx(
            row["inference_estimated_cost_usd"] + row["verification_estimated_cost_usd"]
        )
    assert result["metrics"]["cost_breakdown"]["verification_estimated_cost_usd"] > 0


def test_benchmark_discloses_loss_and_direct_large_cases(tmp_path: Path) -> None:
    metrics = benchmark(tmp_path)["metrics"]

    assert metrics["loss_cases"]
    assert all(case["cost_delta_usd"] > 0 for case in metrics["loss_cases"])
    assert {"pol-eval-1", "pol-eval-2"}.issubset(metrics["direct_large_cases"])


def test_verified_savings_combines_cost_and_quality(tmp_path: Path) -> None:
    result = benchmark(tmp_path)
    metric = result["metrics"]["primary_metric"]

    assert metric["name"] == "quality_adjusted_savings"
    assert metric["value"] == pytest.approx(
        metric["raw_cost_savings"] * min(metric["quality_retention"], 1), abs=0.0001
    )
    interval = result["metrics"]["success_rate_ci"]
    assert 0 <= interval["lower"] <= interval["upper"] <= 1


def test_wilson_interval_is_wide_for_small_samples() -> None:
    interval = wilson_interval(24, 24)

    assert interval["lower"] < 0.9
    assert interval["upper"] == 1.0


def test_mock_outcome_does_not_consume_expected_route(tmp_path: Path) -> None:
    from app.configuration import load_benchmark_dataset

    fixture = load_benchmark_dataset().fixtures[0]
    changed_route = fixture.model_copy(update={"expected_route": ["large"]})

    assert MockProvider._fixture_passes(
        fixture.id, fixture.quality_threshold, MODELS[0]
    ) == MockProvider._fixture_passes(
        changed_route.id, changed_route.quality_threshold, MODELS[0]
    )


def test_optimization_benchmark_has_four_paired_arms(tmp_path: Path) -> None:
    result = benchmark(tmp_path)
    rows = {row["strategy"]: row for row in result["optimization_results"]}

    assert set(rows) == {
        "large_original", "large_compressed", "cora_original", "full_cora"
    }
    assert all(row["requests"] == result["fixture_count"] for row in rows.values())
    assert all(row["metric_source"] == "simulated_demo" for row in rows.values())
    assert all(
        row["cost_per_verified_success_usd"] is None
        or row["cost_per_verified_success_usd"] >= 0
        for row in rows.values()
    )
    assert len(result["optimization_items"]) == result["fixture_count"] * 4
    assert result["optimization_metrics"]["metric_source"] == "simulated_demo"


def test_context_dataset_covers_positive_negative_and_risk_workloads() -> None:
    from app.configuration import load_benchmark_dataset

    dataset = load_benchmark_dataset("cora-context-v1")
    workloads = {fixture.workload for fixture in dataset.fixtures}
    expectations = {fixture.compression_expectation for fixture in dataset.fixtures}

    assert workloads >= {
        "repetitive_json", "application_logs", "code_search_output",
        "rag_documents", "conversation_history", "short_dense_prose",
        "numerical_records", "ad_quality_classification", "policy_sensitive_review",
    }
    assert expectations == {"beneficial", "neutral", "bypass", "risk"}
    assert {fixture.split for fixture in dataset.fixtures} == {"development", "evaluation"}
