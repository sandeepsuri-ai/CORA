import asyncio
import json

import pytest

from app.content_inspection import decide_compression, inspect_content
from app.engine import MODELS, PASS_MODEL, profile_request
from app.execution_planning import BudgetLedger, build_execution_plans
from app.optimization_models import CompressionLevel, CompressionResult, ContentBundle
from app.optimizers.json_optimizer import JsonOptimizer
from app.schemas import AgentRunRequest


def test_planner_considers_optimized_and_original_context() -> None:
    context = json.dumps([{"status": "healthy", "region": "centralindia"} for _ in range(100)], indent=2)
    request = AgentRunRequest(prompt="Summarize this context", context=context)
    profile = profile_request(request)
    content = ContentBundle.from_text(context)
    decision = decide_compression(inspect_content(content, profile))
    optimizer = JsonOptimizer()
    compression_plan = asyncio.run(optimizer.analyze(content, profile))
    compression_plan = compression_plan.model_copy(update={"level": decision.selected_level})
    compression = asyncio.run(optimizer.compress(content, compression_plan))

    plans = build_execution_plans(profile, MODELS, PASS_MODEL, compression=compression)

    assert {plan.context_variant for plan in plans} == {"original", "optimized"}
    assert plans[0].model_id == "mock-small"
    assert all(plan.expected_cost_per_verified_success_usd > 0 for plan in plans)
    assert any("restore_original_context" in plan.fallback_sequence for plan in plans)
    assert all("retry_strict_format" in plan.fallback_sequence for plan in plans)


def test_output_cap_is_part_of_every_plan() -> None:
    request = AgentRunRequest(
        prompt="Classify this ticket",
        constraints={"max_output_tokens": 37},
    )
    plans = build_execution_plans(profile_request(request), MODELS, PASS_MODEL, caller_output_cap=37)

    assert plans
    assert all(plan.max_output_tokens == 37 for plan in plans)


def test_budget_ledger_counts_all_components_and_attempts() -> None:
    ledger = BudgetLedger(max_cost_usd=0.01, max_latency_ms=1000, max_attempts=2)

    ledger.commit(0.002, 100, attempts=1)
    ledger.commit(0.003, 200, attempts=1)

    assert ledger.cost_usd == pytest.approx(0.005)
    assert ledger.latency_ms == 300
    assert ledger.attempts == 2
    assert ledger.can_reserve(0.001, 1, attempts=1) is False
    with pytest.raises(ValueError):
        ledger.commit(0.001, 1, attempts=1)


def test_high_information_risk_reduces_success_probability() -> None:
    request = AgentRunRequest(prompt="Summarize this", context="evidence " * 100)
    profile = profile_request(request)
    content = ContentBundle.from_text(request.context or "")
    tokens = profile.estimated_input_tokens
    compression = CompressionResult(
        optimizer_id="test", optimizer_version="1", strategy="test", level=CompressionLevel.AGGRESSIVE,
        optimized=ContentBundle.from_text("evidence " * 10), original_tokens=tokens,
        optimized_tokens=max(1, tokens // 10), tokens_saved=tokens - max(1, tokens // 10),
        compression_ratio=0.9, estimated_information_risk=0.5, reversible=True,
        references_preserved=True, duration_ms=1, token_metric_source="estimated", changed=True,
    )

    plans = build_execution_plans(profile, MODELS, PASS_MODEL, compression=compression)
    small = [plan for plan in plans if plan.model_id == "mock-small"]
    original = next(plan for plan in small if plan.context_variant == "original")
    optimized = next(plan for plan in small if plan.context_variant == "optimized")

    assert optimized.expected_success_probability < original.expected_success_probability


def test_plan_uses_versioned_verifiers_and_original_grounding() -> None:
    request = AgentRunRequest(
        prompt="Summarize this evidence",
        context="evidence " * 100,
        optimization_mode="balanced",
    )
    profile = profile_request(request)
    content = ContentBundle.from_text(request.context or "")
    optimizer = JsonOptimizer()
    compression = CompressionResult(
        optimizer_id="test", optimizer_version="1", strategy="test",
        level=CompressionLevel.BALANCED,
        optimized=ContentBundle.from_text("evidence " * 20),
        original_tokens=100, optimized_tokens=20, tokens_saved=80,
        compression_ratio=0.8, estimated_information_risk=0.08,
        reversible=True, references_preserved=True, duration_ms=1,
        token_metric_source="estimated", changed=True,
    )

    plans = build_execution_plans(profile, MODELS, PASS_MODEL, compression=compression)
    optimized = next(plan for plan in plans if plan.context_variant == "optimized")

    assert "grounding_original" in optimized.verification_strategy
    assert "rubric" in optimized.verification_strategy
    assert "grounding" not in optimized.verification_strategy