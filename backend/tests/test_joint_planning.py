from dataclasses import replace

import pytest

from app.benchmark_metrics import summarize_benchmark
from app.execution_planning import (
    AttemptCandidate,
    ContextCandidate,
    PathCosts,
    PlanningConstraints,
    VerificationCandidate,
    build_candidate_graph,
    evaluate_candidate_path,
    model_attempt_candidates,
    select_candidate_plan,
)
from app.optimization_models import CompressionLevel
from app.schemas import ModelSpec, TaskProfile


class FixedPassModel:
    version = "test"

    def predict(
        self,
        complexity: str,
        tier: str,
        task_type: str,
        risk_level: str,
        quality_threshold: float = 0.8,
        historical_success_rate: float = 0.8,
    ) -> float:
        return historical_success_rate


def model(
    model_id: str,
    *,
    price: float,
    success: float,
    latency_ms: int = 10,
    provider: str = "test-provider",
) -> ModelSpec:
    return ModelSpec(
        model_id=model_id,
        provider=provider,
        tier="small",
        supported_task_types={"summarization"},
        context_window=10_000,
        structured_output=True,
        tool_use=True,
        input_price_per_million=price,
        output_price_per_million=price,
        historical_success_rate=success,
        average_latency_ms=latency_ms,
        max_output_tokens=1_000,
        supports_reasoning_effort=True,
    )


def profile() -> TaskProfile:
    return TaskProfile(
        task_type="summarization",
        complexity="low",
        risk_level="low",
        reasoning_requirement="standard",
        tool_requirement=False,
        grounding_requirement=True,
        expected_output_format="text",
        context_length=100,
        estimated_input_tokens=100,
        estimated_output_tokens=50,
        quality_threshold=0.8,
        max_cost_usd=1.0,
        max_latency_ms=10_000,
        reasons=[],
    )


def attempt(
    model_id: str,
    *,
    price: float,
    success: float,
    verifier_cost: float = 0.0,
    latency_ms: int = 10,
    provider: str = "test-provider",
) -> AttemptCandidate:
    return AttemptCandidate(
        context=ContextCandidate(
            variant="original",
            compression_strategy="none",
            compression_level=CompressionLevel.NONE,
            input_tokens=100,
        ),
        model=model(
            model_id,
            price=price,
            success=success,
            latency_ms=latency_ms,
            provider=provider,
        ),
        max_output_tokens=100,
        reasoning_effort="medium",
        verification=VerificationCandidate(("grounding",), cost_usd=verifier_cost),
        success_probability=success,
    )


def test_cheapest_initial_call_is_not_always_selected() -> None:
    cheap_unreliable = attempt("cheap", price=0.5, success=0.1)
    reliable = attempt("reliable", price=1.0, success=0.9)

    selection = select_candidate_plan(build_candidate_graph(
        (cheap_unreliable, reliable),
        PlanningConstraints(max_cost_usd=1.0, max_latency_ms=1_000, max_attempts=1),
    ))

    assert cheap_unreliable.generation_cost_usd < reliable.generation_cost_usd
    assert selection.selected is not None
    assert selection.selected.primary.model.model_id == "reliable"
    assert "versus" in selection.explanation


def test_failed_attempt_verifier_escalation_review_and_failure_costs_are_included() -> None:
    first = attempt("first", price=1.0, success=0.25, verifier_cost=0.00003)
    fallback = attempt("fallback", price=2.0, success=0.8, verifier_cost=0.00003)
    context = ContextCandidate(
        variant="optimized",
        compression_strategy="json",
        compression_level=CompressionLevel.BALANCED,
        input_tokens=100,
        analysis_cost_usd=0.00001,
        compression_cost_usd=0.00002,
        cache_cost_usd=0.00003,
    )
    first = replace(first, context=context)
    fallback = replace(fallback, context=context)
    costs = PathCosts(
        escalation_cost_usd=0.00004,
        review_probability=0.5,
        review_success_probability=0.6,
        review_cost_usd=0.01,
        failure_cost_usd=0.02,
    )

    plan = evaluate_candidate_path((first, fallback), costs)

    assert plan.costs.analysis_cost_usd == 0.00001
    assert plan.costs.compression_cost_usd == 0.00002
    assert plan.costs.cache_cost_usd == 0.00003
    assert plan.costs.attempts[1].reach_probability == pytest.approx(0.75)
    assert plan.costs.verification_cost_usd == pytest.approx(0.00003 * 1.75)
    assert plan.costs.retry_cost_usd == pytest.approx(
        0.75 * (fallback.generation_cost_usd + 0.00003)
    )
    assert plan.costs.escalation_cost_usd == pytest.approx(0.75 * 0.00004)
    assert plan.costs.review_cost_usd == pytest.approx(0.075 * 0.01)
    assert plan.costs.failure_cost_usd == pytest.approx(0.105 * 0.02)
    assert plan.expected_total_cost_usd == pytest.approx(plan.costs.total_cost_usd)
    assert plan.expected_success_probability == pytest.approx(0.895)


def test_cost_and_latency_infeasible_candidate_is_rejected() -> None:
    expensive_slow = attempt("expensive-slow", price=100.0, success=0.9, latency_ms=500)

    graph = build_candidate_graph(
        (expensive_slow,),
        PlanningConstraints(max_cost_usd=0.001, max_latency_ms=100, max_attempts=1),
    )

    assert not graph.feasible
    assert len(graph.rejected) == 1
    assert graph.rejected[0].reasons == (
        "cost budget exceeded",
        "latency budget exceeded",
    )


def test_no_eligible_candidate_has_explicit_selection_result() -> None:
    graph = build_candidate_graph(
        (attempt("too-slow", price=1.0, success=0.9, latency_ms=500),),
        PlanningConstraints(max_cost_usd=1.0, max_latency_ms=100, max_attempts=1),
    )

    selection = select_candidate_plan(graph)

    assert selection.selected is None
    assert selection.ranked == ()
    assert selection.explanation == "No eligible candidate satisfies all hard planning constraints."


def test_critical_information_risk_and_evidence_confidence_are_hard_constraints() -> None:
    risky_context = ContextCandidate(
        variant="optimized",
        compression_strategy="lossy",
        compression_level=CompressionLevel.AGGRESSIVE,
        input_tokens=50,
        information_risk=0.2,
        information_risk_upper_bound=0.35,
        evidence_confidence=0.6,
    )
    risky_attempt = replace(attempt("risky", price=0.1, success=0.95), context=risky_context)

    graph = build_candidate_graph(
        (risky_attempt,),
        PlanningConstraints(
            max_cost_usd=1.0,
            max_latency_ms=1_000,
            max_attempts=1,
            maximum_information_risk=0.1,
            minimum_evidence_confidence=0.8,
        ),
    )

    assert not graph.feasible
    assert graph.rejected[0].reasons == (
        "critical-information risk limit exceeded",
        "minimum evidence confidence not met",
    )


def test_ties_are_deterministic_independent_of_input_order() -> None:
    candidate_b = attempt("b-model", price=1.0, success=0.8)
    candidate_a = attempt("a-model", price=1.0, success=0.8)
    constraints = PlanningConstraints(max_cost_usd=1.0, max_latency_ms=1_000, max_attempts=1)

    forward = select_candidate_plan(build_candidate_graph(
        (candidate_b, candidate_a), constraints
    ))
    reverse = select_candidate_plan(build_candidate_graph(
        (candidate_a, candidate_b), constraints
    ))

    assert forward.selected is not None
    assert reverse.selected is not None
    assert forward.selected.plan_id == reverse.selected.plan_id
    assert forward.selected.primary.model.model_id == "a-model"


def test_candidate_generation_covers_context_budget_effort_and_provider_dimensions() -> None:
    contexts = (
        ContextCandidate("original", "none", CompressionLevel.NONE, 100),
        ContextCandidate("optimized", "json", CompressionLevel.BALANCED, 50, 0.1),
    )
    attempts = model_attempt_candidates(
        profile(),
        contexts,
        (model("candidate", price=1.0, success=0.8, provider="provider-a"),),
        FixedPassModel(),
        (VerificationCandidate(("grounding",), cost_usd=0.00001, latency_ms=3),),
        output_budgets=(64, 128),
        reasoning_efforts=("low", "high"),
    )

    assert len(attempts) == 8
    assert {candidate.context.variant for candidate in attempts} == {"original", "optimized"}
    assert {candidate.max_output_tokens for candidate in attempts} == {64, 128}
    assert {candidate.reasoning_effort for candidate in attempts} == {"low", "high"}
    assert {candidate.model.provider for candidate in attempts} == {"provider-a"}


def test_execution_plan_honors_global_attempt_limit() -> None:
    from app.execution_planning import build_execution_plans

    request_profile = profile()
    models = [
        model("cheap", price=0.5, success=0.2),
        model("reliable", price=1.0, success=0.9),
    ]

    single_attempt = build_execution_plans(
        request_profile,
        models,
        FixedPassModel(),
        max_attempts=1,
    )
    bounded_fallback = build_execution_plans(
        request_profile,
        models,
        FixedPassModel(),
        max_attempts=2,
    )

    assert single_attempt
    assert bounded_fallback
    single_cheap = next(plan for plan in single_attempt if plan.model_id == "cheap")
    fallback_cheap = next(plan for plan in bounded_fallback if plan.model_id == "cheap")
    assert single_cheap.expected_success_probability == pytest.approx(0.2)
    assert fallback_cheap.expected_success_probability == pytest.approx(0.92)


def test_negative_savings_are_not_softened_and_escalation_is_not_double_counted() -> None:
    strategy_rows = [
        {
            "strategy": "large_only",
            "average_quality": 1.0,
            "total_estimated_cost_usd": 0.01,
            "average_latency_ms": 100,
            "escalation_rate": 0.0,
        },
        {
            "strategy": "cora",
            "average_quality": 0.8,
            "total_estimated_cost_usd": 0.02,
            "average_latency_ms": 120,
            "escalation_rate": 1.0,
        },
    ]
    item_rows = [
        {
            "strategy": "large_only",
            "fixture_id": "fixture",
            "task_type": "summarization",
            "difficulty": "medium",
            "passed": True,
            "quality_score": 1.0,
            "total_estimated_cost_usd": 0.01,
            "inference_estimated_cost_usd": 0.008,
            "verification_estimated_cost_usd": 0.002,
            "escalation_estimated_cost_usd": 0.0,
            "latency_ms": 100,
            "attempts": ["large"],
        },
        {
            "strategy": "cora",
            "fixture_id": "fixture",
            "task_type": "summarization",
            "difficulty": "medium",
            "passed": True,
            "quality_score": 0.8,
            "total_estimated_cost_usd": 0.02,
            "inference_estimated_cost_usd": 0.014,
            "verification_estimated_cost_usd": 0.006,
            "escalation_estimated_cost_usd": 0.005,
            "latency_ms": 120,
            "attempts": ["small", "large"],
        },
    ]

    metrics = summarize_benchmark(strategy_rows, item_rows)

    assert metrics["primary_metric"]["raw_cost_savings"] == -1.0
    assert metrics["primary_metric"]["value"] == -1.0
    assert metrics["cost_breakdown"]["total_estimated_cost_usd"] == 0.02
    assert metrics["cost_breakdown"]["escalation_estimated_cost_usd"] == 0.005
