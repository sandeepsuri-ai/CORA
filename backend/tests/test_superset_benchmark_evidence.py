from __future__ import annotations

import json

import pytest

from scripts.generate_superset_benchmark_evidence import OUTPUT_PATH, build_evidence


def _artifact() -> dict:
    return json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))


def test_checked_in_superset_evidence_is_deterministic() -> None:
    assert _artifact() == build_evidence()


def test_superset_evidence_has_primary_metrics_and_intervals() -> None:
    artifact = _artifact()
    metrics = artifact["metrics"]
    primary = metrics["primary_cost_per_verified_success"]

    assert artifact["evidence_type"] == "simulated_demo"
    assert artifact["metric_provenance"] == "simulated_demo"
    assert artifact["dataset"]["version"] == "1.1.0"
    assert artifact["dataset"]["fixture_count"] == 18
    assert len(artifact["dataset"]["evaluation_fixture_ids_sha256"]) == 64
    assert primary["metric_provenance"] == "simulated_demo"
    assert primary["large_original_ci_usd"]["method"] == (
        "deterministic_fixture_bootstrap"
    )
    assert primary["full_cora_ci_usd"]["metric_provenance"] == "simulated_demo"
    assert metrics["component_costs"]["metric_provenance"] == "simulated_demo"
    assert metrics["token_changes"]["metric_provenance"] == "simulated_demo"
    assert metrics["quality_guard"]["metric_provenance"] == "simulated_demo"
    assert artifact["quality_guard"] == metrics["quality_guard"]
    assert artifact["loss_cases"] == metrics["loss_cases"]


def test_curated_scenarios_use_actual_optimizer_and_provider_tokens() -> None:
    scenarios = _artifact()["curated_scenario_evidence"]

    assert {scenario["scenario_id"] for scenario in scenarios} == {
        "redundant_json",
        "redundant_log",
        "redundant_rag",
        "redundant_conversation",
    }
    assert all(scenario["metric_provenance"] == "simulated_demo" for scenario in scenarios)
    assert all(scenario["optimization_changed"] for scenario in scenarios)
    assert all(scenario["context_token_delta"] < 0 for scenario in scenarios)
    assert all(scenario["provider_input_token_delta"] < 0 for scenario in scenarios)
    assert all(scenario["compression_quality_delta"] >= -0.02 for scenario in scenarios)


def test_quality_guard_makes_contained_savings_claim_eligible() -> None:
    metrics = _artifact()["metrics"]
    gate = metrics["quality_regression_gate"]
    guard = metrics["quality_guard"]

    assert gate["status"] == "passed"
    assert gate["claim_suppressed"] is False
    assert gate["observed_maximum_fixture_quality_regression"] <= (
        gate["maximum_fixture_quality_regression"]
    )
    assert guard["status"] == "passed"
    assert guard["fallback_count"] == 5
    assert guard["fallback_cost_usd"] > 0
    assert guard["fallback_cost_usd"] == pytest.approx(sum(
        item["quality_guard"]["fallback_cost_usd"]
        for item in _artifact()["items"]
        if item["strategy"] == "full_cora"
    ))
    assert guard["refused_optimization_count"] >= 0
    assert metrics["full_cora_vs_large_original_savings"] > 0
    assert metrics["claimable_full_cora_vs_large_original_savings"] == (
        metrics["full_cora_vs_large_original_savings"]
    )