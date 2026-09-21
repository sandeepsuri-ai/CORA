from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Sequence

from ..execution_planning import build_execution_plans
from ..intelligence import PassProbabilityModel
from ..optimization_models import CompressionResult, ExecutionPlan
from ..schemas import ModelSpec, TaskProfile
from .graph import ExecutionGraph, build_execution_graph
from .protected_spans import ProtectedSpan, SpanRiskAssessment


@dataclass(frozen=True)
class VAEGDecision:
    selected: ExecutionPlan | None
    ranked: tuple[ExecutionPlan, ...]
    graph: ExecutionGraph
    fallback_used: bool
    duration_ms: float
    candidate_count: int
    truncated: bool


class VAEGPlanningError(RuntimeError):
    pass


class VAEGPlanningTimeout(VAEGPlanningError):
    pass


class VAEGPlanningCancelled(VAEGPlanningError):
    pass


class VAEGPlanningLimitExceeded(VAEGPlanningError):
    pass


def plan_vaeg(
    profile: TaskProfile,
    models: list[ModelSpec],
    pass_model: PassProbabilityModel,
    spans: Sequence[ProtectedSpan],
    assessment: SpanRiskAssessment,
    *,
    caller_output_cap: int | None = None,
    max_attempts: int = 2,
    compression: CompressionResult | None = None,
    reasoning_effort: str = "medium",
    maximum_information_risk: float = 0.1,
    minimum_evidence_confidence: float = 0.8,
    timeout_ms: int = 25,
    max_candidate_plans: int = 64,
    max_graph_nodes: int = 512,
    cancelled: Callable[[], bool] | None = None,
) -> VAEGDecision:
    started = time.perf_counter()
    deadline = started + timeout_ms / 1_000

    def check_guard() -> None:
        if cancelled is not None and cancelled():
            raise VAEGPlanningCancelled("VAEG planning was cancelled.")
        if time.perf_counter() > deadline:
            raise VAEGPlanningTimeout("VAEG planner timeout exceeded.")

    check_guard()
    plans = build_execution_plans(
        profile,
        models,
        pass_model,
        caller_output_cap=caller_output_cap,
        max_attempts=max_attempts,
        compression=compression,
        reasoning_effort=reasoning_effort,
        information_risk_upper_bound=assessment.estimate.upper_bound,
        evidence_confidence=assessment.estimate.confidence,
        maximum_information_risk=maximum_information_risk,
        minimum_evidence_confidence=minimum_evidence_confidence,
        selective_restoration=bool(assessment.omitted_span_ids),
    )
    check_guard()
    fallback_used = False
    if not plans:
        fallback_used = True
        plans = build_execution_plans(
            profile,
            models,
            pass_model,
            caller_output_cap=caller_output_cap,
            max_attempts=max_attempts,
            reasoning_effort=reasoning_effort,
        )
        check_guard()
    candidate_count = len(plans)
    truncated = candidate_count > max_candidate_plans
    if truncated:
        plans = plans[:max_candidate_plans]
    if not plans:
        raise VAEGPlanningLimitExceeded("VAEG produced no complete candidate path.")
    model_by_identity = {(model.provider, model.model_id): model for model in models}
    omitted_ids = set(assessment.omitted_span_ids)
    restoration_tokens = sum(
        max(1, (span.end - span.start + 3) // 4)
        for span in spans
        if span.span_id in omitted_ids
    )
    original_input_tokens = {
        (plan.provider, plan.model_id): min(
            candidate.expected_input_tokens
            for candidate in plans
            if candidate.context_variant == "original"
            and candidate.provider == plan.provider
            and candidate.model_id == plan.model_id
        )
        for plan in plans
        if plan.context_variant == "original"
    }
    priced: list[ExecutionPlan] = []
    for plan in plans:
        if "restore_protected_spans" in plan.fallback_sequence and restoration_tokens:
            full_retry_tokens = original_input_tokens.get((plan.provider, plan.model_id))
            if (
                full_retry_tokens is not None
                and plan.expected_input_tokens + restoration_tokens >= full_retry_tokens
            ):
                plan = plan.model_copy(update={
                    "fallback_sequence": [
                        action
                        for action in plan.fallback_sequence
                        if action != "restore_protected_spans"
                    ],
                    "explanations": [
                        *plan.explanations,
                        (
                            "Selective restoration was dominated by full-context retry "
                            "after composed input-token accounting."
                        ),
                    ],
                })
                priced.append(plan)
                continue
            primary_probability = (
                float(plan.planned_attempts[0]["success_probability"])
                if plan.planned_attempts
                else plan.expected_success_probability
            )
            reach_probability = 1 - primary_probability
            model = model_by_identity[(plan.provider, plan.model_id)]
            expected_restoration_cost = (
                reach_probability
                * restoration_tokens
                * model.input_price_per_million
                / 1_000_000
            )
            expected_total = plan.expected_total_cost_usd + expected_restoration_cost
            cost_per_success = (
                expected_total / plan.expected_success_probability
                if plan.expected_success_probability > 0
                else float("inf")
            )
            plan = plan.model_copy(update={
                "expected_total_cost_usd": round(expected_total, 8),
                "expected_cost_per_verified_success_usd": round(cost_per_success, 8),
                "estimated_restoration_tokens": restoration_tokens,
                "expected_restoration_cost_usd": round(expected_restoration_cost, 8),
                "explanations": [
                    *plan.explanations,
                    (
                        f"Selective restoration adds {restoration_tokens} estimated input "
                        f"tokens and {expected_restoration_cost:.8f} expected USD."
                    ),
                ],
            })
        priced.append(plan)
    ranked = tuple(sorted(
        priced,
        key=lambda plan: (
            plan.expected_cost_per_verified_success_usd,
            plan.expected_total_cost_usd,
            plan.critical_information_loss_risk_upper_bound,
            0 if plan.context_variant == "original" else 1,
            plan.provider,
            plan.model_id,
            plan.plan_id,
        ),
    ))
    check_guard()
    try:
        graph = build_execution_graph(
            ranked,
            spans,
            assessment,
            fallback_used=fallback_used,
            truncated=truncated,
            max_nodes=max_graph_nodes,
        )
    except ValueError as error:
        raise VAEGPlanningLimitExceeded(str(error)) from error
    check_guard()
    return VAEGDecision(
        selected=ranked[0] if ranked else None,
        ranked=ranked,
        graph=graph,
        fallback_used=fallback_used,
        duration_ms=round((time.perf_counter() - started) * 1_000, 4),
        candidate_count=candidate_count,
        truncated=truncated,
    )