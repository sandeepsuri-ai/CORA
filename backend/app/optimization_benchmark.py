from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .benchmark_metrics import wilson_interval
from .schemas import AgentRunRequest, RunState
from .tokenization import measure_tokens


ARMS = {
    "large_original": {"strategy": "large_only", "optimize": False, "max_attempts": 1},
    "large_compressed": {"strategy": "large_only", "optimize": True, "max_attempts": 1},
    "cora_original": {"strategy": "cora", "optimize": False, "max_attempts": 3},
    "full_cora": {"strategy": "cora", "optimize": True, "max_attempts": 3},
}

METRIC_PROVENANCE_VALUES = frozenset({
    "simulated_demo",
    "estimated",
    "provider_reported",
    "measured",
})

SUPERSET_ARM_CATALOG = (
    {
        "arm_id": "unoptimized_large",
        "result_strategy": "large_original",
        "components": ["large_model"],
    },
    {
        "arm_id": "compression_only",
        "result_strategy": "large_compressed",
        "components": ["builtin_compression", "large_model"],
    },
    {
        "arm_id": "routing_only",
        "result_strategy": "cora_original",
        "components": ["builtin_routing"],
    },
    {
        "arm_id": "cache_only",
        "result_strategy": "cache_only",
        "components": ["builtin_cache"],
    },
    {
        "arm_id": "full_builtin",
        "result_strategy": "full_cora",
        "components": ["builtin_compression", "builtin_routing", "builtin_verification"],
    },
    {
        "arm_id": "adapter",
        "result_strategy": None,
        "components": ["optional_adapter"],
    },
)

UNFAVORABLE_CASE_TAGS = frozenset({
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
})

QUALITY_REGRESSION_THRESHOLD = 0.02
BOOTSTRAP_SAMPLES = 2_000


@dataclass(frozen=True)
class _BenchmarkRun:
    status: RunState
    quality_score: float
    attempts: list[Any]
    estimated_cost_usd: float
    total_input_tokens: int
    total_output_tokens: int
    latency_ms: int
    recovery_actions: list[dict[str, Any]]
    cost_breakdown: dict[str, float]
    quality_guard: dict[str, Any]
    attempt_phases: list[str]


def _attempt_evidence(run: _BenchmarkRun) -> list[dict[str, Any]]:
    return [
        {
            "phase": phase,
            "attempt": attempt.attempt,
            "model_id": attempt.model_id,
            "tier": attempt.tier,
            "passed": attempt.passed,
            "disposition": (
                "claim_quality_rejected"
                if phase == "candidate" and run.quality_guard["fallback_used"]
                else "accepted" if attempt.passed else "failed"
            ),
            "input_tokens": attempt.input_tokens,
            "output_tokens": attempt.output_tokens,
            "estimated_cost_usd": attempt.estimated_cost_usd,
            "latency_ms": attempt.latency_ms,
            "context_variant": attempt.context_variant,
            "verifications": [
                verification.model_dump(mode="json")
                for verification in attempt.verification
            ],
            "metric_provenance": "simulated_demo",
        }
        for attempt, phase in zip(run.attempts, run.attempt_phases, strict=True)
    ]


def _benchmark_run(
    candidate: Any,
    *,
    required_floor: float | None = None,
    fallback: Any | None = None,
) -> _BenchmarkRun:
    fallback_used = fallback is not None
    final = fallback or candidate
    candidate_below_floor = (
        required_floor is not None
        and candidate.status == RunState.COMPLETED
        and candidate.quality_score < required_floor
    )
    if required_floor is None:
        guard_status = "not_applicable"
    elif candidate.status != RunState.COMPLETED:
        guard_status = "candidate_incomplete"
    elif not candidate_below_floor:
        guard_status = "passed"
    elif final.status == RunState.COMPLETED and final.quality_score >= required_floor:
        guard_status = "fallback_passed"
    else:
        guard_status = "fallback_failed"
    guard_overhead_cost = 0.0
    guard_overhead_tokens = 0
    guard_overhead_latency = 0
    recovery_actions = list(candidate.recovery_actions)
    if fallback_used:
        recovery_actions.append({
            "action": "claim_quality_rejection",
            "attribution": "quality_guard",
            "reason": (
                f"Candidate quality {candidate.quality_score:.4f} was below "
                f"the preregistered floor {required_floor:.4f}."
            ),
        })
        recovery_actions.extend(fallback.recovery_actions)
    cost_breakdown = {
        key: round(
            candidate.cost_breakdown.get(key, 0)
            + (fallback.cost_breakdown.get(key, 0) if fallback_used else 0),
            8,
        )
        for key in (
            "successful_provider_attempts_usd",
            "failed_retry_escalation_usd",
            "context_optimization_usd",
            "verification_usd",
            "recovery_usd",
            "total_usd",
        )
    }
    return _BenchmarkRun(
        status=final.status,
        quality_score=final.quality_score,
        attempts=[
            *candidate.attempts,
            *(fallback.attempts if fallback_used else []),
        ],
        estimated_cost_usd=round(
            candidate.estimated_cost_usd
            + (fallback.estimated_cost_usd if fallback_used else 0)
            + guard_overhead_cost,
            8,
        ),
        total_input_tokens=(
            candidate.total_input_tokens
            + (fallback.total_input_tokens if fallback_used else 0)
            + guard_overhead_tokens
        ),
        total_output_tokens=(
            candidate.total_output_tokens
            + (fallback.total_output_tokens if fallback_used else 0)
        ),
        latency_ms=(
            candidate.latency_ms
            + (fallback.latency_ms if fallback_used else 0)
            + guard_overhead_latency
        ),
        recovery_actions=recovery_actions,
        cost_breakdown=cost_breakdown,
        quality_guard={
            "status": guard_status,
            "candidate_quality": candidate.quality_score,
            "required_floor": required_floor,
            "fallback_used": fallback_used,
            "floor_met": (
                required_floor is None
                or (
                    final.status == RunState.COMPLETED
                    and final.quality_score >= required_floor
                )
            ),
            "candidate_cost_usd": candidate.estimated_cost_usd,
            "fallback_cost_usd": (
                fallback.estimated_cost_usd if fallback_used else 0.0
            ),
            "guard_overhead_cost_usd": guard_overhead_cost,
            "guard_overhead_tokens": guard_overhead_tokens,
            "guard_overhead_latency_ms": guard_overhead_latency,
            "candidate_model_path": [
                attempt.model_id for attempt in candidate.attempts
            ],
            "fallback_model_path": (
                [attempt.model_id for attempt in fallback.attempts]
                if fallback_used else []
            ),
            "metric_provenance": "simulated_demo",
        },
        attempt_phases=[
            *("candidate" for _ in candidate.attempts),
            *(
                ("fallback" for _ in fallback.attempts)
                if fallback_used else ()
            ),
        ],
    )


def benchmark_arm_manifest(
    completed_result_strategies: set[str] | None = None,
) -> list[dict[str, Any]]:
    completed = (
        set(ARMS)
        if completed_result_strategies is None
        else completed_result_strategies
    )
    manifest = []
    for definition in SUPERSET_ARM_CATALOG:
        arm = dict(definition)
        result_strategy = arm["result_strategy"]
        if result_strategy in completed:
            arm.update({
                "availability": "builtin",
                "execution_status": "completed",
                "metric_provenance": "simulated_demo",
                "not_run_reason": None,
            })
        elif arm["arm_id"] == "cache_only":
            arm.update({
                "availability": "builtin",
                "execution_status": "not_run",
                "metric_provenance": None,
                "not_run_reason": "Requires a separately frozen repeated-query cohort.",
            })
        else:
            arm.update({
                "availability": "adapter_not_configured",
                "execution_status": "not_run",
                "metric_provenance": None,
                "not_run_reason": "No optional adapter result was supplied.",
            })
        arm["comparison_protocol"] = "same_frozen_fixture_ids_and_verifiers"
        manifest.append(arm)
    return manifest


def summarize_unfavorable_cases(
    optimization_result: dict[str, Any],
    case_tags_by_fixture: dict[str, set[str]],
) -> list[dict[str, Any]]:
    paired_by_fixture = {
        pair["fixture_id"]: pair
        for pair in optimization_result["metrics"]["paired_deltas"]
    }
    loss_fixture_ids = {
        case["fixture_id"]
        for case in optimization_result["metrics"]["loss_cases"]
    }
    cases = []
    for fixture_id, tags in sorted(case_tags_by_fixture.items()):
        unfavorable_tags = sorted(tags & UNFAVORABLE_CASE_TAGS)
        if not unfavorable_tags:
            continue
        cases.append({
            "fixture_id": fixture_id,
            "case_tags": unfavorable_tags,
            "paired_delta": paired_by_fixture.get(fixture_id),
            "observed_loss": fixture_id in loss_fixture_ids,
            "metric_provenance": "simulated_demo",
        })
    return cases


def run_superset_benchmark(
    engine: Any,
    fixtures: list[Any],
    *,
    case_tags_by_fixture: dict[str, set[str]],
    engine_factory: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    result = run_optimization_benchmark(
        engine,
        fixtures,
        engine_factory=engine_factory,
    )
    cache_row, cache_items = _run_cache_only_arm(
        engine,
        fixtures,
        engine_factory=engine_factory,
    )
    superset_result = {
        **result,
        "results": [*result["results"], cache_row],
        "items": [*result["items"], *cache_items],
    }
    completed = {row["strategy"] for row in superset_result["results"]}
    unfavorable_cases = summarize_unfavorable_cases(
        superset_result, case_tags_by_fixture
    )
    return {
        **superset_result,
        "arm_manifest": benchmark_arm_manifest(completed),
        "unfavorable_cases": unfavorable_cases,
        "unfavorable_case_count": len(unfavorable_cases),
    }


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def _percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    index = round((len(ordered) - 1) * probability)
    return ordered[index]


def _cost_per_verified_success_interval(
    runs: list[Any],
    *,
    seed: int,
) -> dict[str, Any] | None:
    if not runs or not any(run.status == RunState.COMPLETED for run in runs):
        return None
    generator = random.Random(seed)
    estimates = []
    for _ in range(BOOTSTRAP_SAMPLES):
        sample = [runs[generator.randrange(len(runs))] for _ in runs]
        passed = sum(run.status == RunState.COMPLETED for run in sample)
        if passed:
            estimates.append(sum(run.estimated_cost_usd for run in sample) / passed)
    return {
        "lower": round(_percentile(estimates, 0.025), 8),
        "upper": round(_percentile(estimates, 0.975), 8),
        "confidence": 0.95,
        "method": "deterministic_fixture_bootstrap",
        "samples": BOOTSTRAP_SAMPLES,
        "metric_provenance": "simulated_demo",
    }


def _prepare_arm_request(
    engine: Any,
    fixture: Any,
    settings: dict[str, Any],
) -> tuple[AgentRunRequest, dict[str, Any]]:
    request = AgentRunRequest(
        prompt=fixture.prompt,
        context=fixture.context,
        task_type=fixture.task_type,
        expected_answer=fixture.expected_answer,
        fixture_id=fixture.id,
        optimize_context=False,
        optimization_mode="off",
        constraints={
            "quality_threshold": fixture.quality_threshold,
            "allowed_tiers": fixture.eligible_tiers,
            "max_attempts": settings["max_attempts"],
        },
        mode="mock",
    )
    original_tokens = measure_tokens(fixture.context or "").tokens
    optimization = {
        "changed": False,
        "method": "none",
        "optimizer_id": "builtin-noop",
        "optimizer_version": "1.0",
        "original_context_tokens": original_tokens,
        "optimized_context_tokens": original_tokens,
        "tokens_saved": 0,
        "reduction_percent": 0.0,
        "metric_source": measure_tokens(fixture.context or "").source,
        "metric_provenance": "simulated_demo",
        "eligible": None,
        "refused": False,
        "skip_reason": None,
        "estimated_information_risk": 0.0,
    }
    if settings["optimize"] and fixture.context:
        analyzed = engine.analyze_and_optimize(request.model_copy(update={
            "optimize_context": True,
            "optimization_mode": "balanced",
        }))
        result = analyzed["result"]
        optimization = {
            "changed": result["changed"],
            "method": result["method"],
            "optimizer_id": result["optimizer_id"],
            "optimizer_version": result["optimizer_version"],
            "original_context_tokens": result["original_estimated_tokens"],
            "optimized_context_tokens": result["optimized_estimated_tokens"],
            "tokens_saved": result["estimated_tokens_saved"],
            "reduction_percent": result["estimated_reduction_percent"],
            "metric_source": result["metric_source"],
            "metric_provenance": "simulated_demo",
            "eligible": analyzed["plan"]["eligible"],
            "refused": not analyzed["plan"]["eligible"],
            "skip_reason": analyzed["plan"]["skip_reason"],
            "estimated_information_risk": analyzed["plan"][
                "estimated_information_risk"
            ],
        }
        if result["changed"]:
            request = request.model_copy(update={"context": result["optimized_content"]})
    return request, optimization


def summarize_outcomes(outcomes: list[dict[str, Any]]) -> dict[str, Any]:
    request_count = len(outcomes)
    verified_success_count = sum(bool(outcome.get("verified_success")) for outcome in outcomes)
    routed_request_count = sum(bool(outcome.get(
        "routing_attempted", not outcome.get("cache_hit", False)
    )) for outcome in outcomes)
    compressed_request_count = sum(bool(outcome.get("compression_applied")) for outcome in outcomes)
    retry_request_count = sum(int(outcome.get("retry_count", 0)) > 0 for outcome in outcomes)
    escalation_request_count = sum(bool(outcome.get("escalated")) for outcome in outcomes)
    review_request_count = sum(bool(outcome.get("review_required")) for outcome in outcomes)
    information_loss_failure_count = sum(
        bool(outcome.get("information_loss_failure")) for outcome in outcomes
    )
    total_cost = sum(float(outcome.get("estimated_cost_usd", 0)) for outcome in outcomes)
    return {
        "cost_per_verified_success_usd": (
            round(total_cost / verified_success_count, 8)
            if verified_success_count else None
        ),
        "retry_rate": _rate(retry_request_count, routed_request_count),
        "escalation_rate": _rate(escalation_request_count, routed_request_count),
        "review_rate": _rate(review_request_count, request_count),
        "information_loss_failure_rate": _rate(
            information_loss_failure_count, compressed_request_count
        ),
        "denominators": {
            "requests": request_count,
            "verified_successes": verified_success_count,
            "routed_requests": routed_request_count,
            "compressed_requests": compressed_request_count,
        },
    }


def _run_cache_only_arm(
    engine: Any,
    fixtures: list[Any],
    *,
    engine_factory: Callable[[], Any] | None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    arm_engine = engine_factory() if engine_factory else engine
    outcomes = []
    items = []
    for fixture in fixtures:
        request = AgentRunRequest(
            prompt=fixture.prompt,
            context=fixture.context,
            task_type=fixture.task_type,
            expected_answer=fixture.expected_answer,
            fixture_id=fixture.id,
            optimize_context=False,
            optimization_mode="off",
            constraints={
                "quality_threshold": fixture.quality_threshold,
                "allowed_tiers": fixture.eligible_tiers,
                "max_attempts": 3,
            },
            mode="mock",
            tenant_id="benchmark-tenant",
            project_id=f"cache-arm-{fixture.id}",
            retention_mode="full",
            compare_baseline=False,
        )
        warmup = arm_engine.run(request, strategy="cora", persist=True)
        observed = arm_engine.run(request, strategy="cora", persist=True)
        attempts = [*warmup.attempts, *observed.attempts]
        cost = warmup.estimated_cost_usd + observed.estimated_cost_usd
        tokens = (
            warmup.total_input_tokens
            + warmup.total_output_tokens
            + observed.total_input_tokens
            + observed.total_output_tokens
        )
        latency = warmup.latency_ms + observed.latency_ms
        outcome = {
            "verified_success": observed.status == RunState.COMPLETED,
            "estimated_cost_usd": cost,
            "cache_hit": observed.cache_hit,
            "routing_attempted": not observed.cache_hit,
            "compression_applied": False,
            "retry_count": max(0, len(observed.attempts) - 1),
            "escalated": len({
                attempt.model_id for attempt in observed.attempts
            }) > 1,
            "review_required": observed.status == RunState.REVIEW_REQUIRED,
            "information_loss_failure": False,
        }
        outcomes.append(outcome)
        items.append({
            "strategy": "cache_only",
            "fixture_id": fixture.id,
            "task_type": fixture.task_type,
            "passed": outcome["verified_success"],
            "estimated_cost_usd": round(cost, 8),
            "quality_score": observed.quality_score,
            "latency_ms": latency,
            "tokens": tokens,
            "attempts": [attempt.model_id for attempt in attempts],
            "cache_hit": observed.cache_hit,
            "cache_rejected": not observed.cache_hit,
            "setup_cost_included": True,
            "metric_source": "simulated_demo",
        })
    summary = summarize_outcomes(outcomes)
    passed = summary["denominators"]["verified_successes"]
    return ({
        "strategy": "cache_only",
        "label": "Cache Only",
        "requests": len(outcomes),
        "passed": passed,
        "success_rate": _rate(passed, len(outcomes)) or 0,
        "success_rate_ci": wilson_interval(passed, len(outcomes)),
        "average_quality": round(
            sum(item["quality_score"] for item in items) / len(items), 4
        ) if items else 0,
        "estimated_cost_usd": round(sum(
            item["estimated_cost_usd"] for item in items
        ), 8),
        "total_tokens": sum(item["tokens"] for item in items),
        "average_latency_ms": round(
            sum(item["latency_ms"] for item in items) / len(items), 2
        ) if items else 0,
        "retry_rate": summary["retry_rate"],
        "escalation_rate": summary["escalation_rate"],
        "review_rate": summary["review_rate"],
        "cost_per_verified_success_usd": summary["cost_per_verified_success_usd"],
        "information_loss_failure_rate": summary["information_loss_failure_rate"],
        "cache_hit_rate": _rate(
            sum(item["cache_hit"] for item in items), len(items)
        ) or 0,
        "cache_rejection_rate": _rate(
            sum(item["cache_rejected"] for item in items), len(items)
        ) or 0,
        "denominators": summary["denominators"],
        "setup_cost_included": True,
        "metric_source": "simulated_demo",
    }, items)


def run_optimization_benchmark(
    engine: Any,
    fixtures: list[Any],
    *,
    engine_factory: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    rows = []
    items = []
    baseline_quality_by_fixture: dict[str, float] = {}
    for arm, settings in ARMS.items():
        arm_engine = engine_factory() if engine_factory else engine
        measured_runs = []
        for fixture in fixtures:
            request, optimization = _prepare_arm_request(
                arm_engine, fixture, settings
            )
            candidate = arm_engine.run(
                request, strategy=settings["strategy"], persist=False
            )
            if arm == "large_original":
                baseline_quality_by_fixture[fixture.id] = candidate.quality_score
            required_floor = None
            fallback = None
            if arm == "full_cora":
                required_floor = max(
                    0.0,
                    baseline_quality_by_fixture[fixture.id]
                    - QUALITY_REGRESSION_THRESHOLD,
                )
                if (
                    candidate.status == RunState.COMPLETED
                    and candidate.quality_score < required_floor
                ):
                    fallback_request = request.model_copy(update={
                        "constraints": request.constraints.model_copy(update={
                            "max_attempts": 1,
                        }),
                    })
                    fallback = arm_engine.run(
                        fallback_request,
                        strategy="large_only",
                        persist=False,
                    )
            run = _benchmark_run(
                candidate,
                required_floor=required_floor,
                fallback=fallback,
            )
            measured_runs.append((run, optimization))
        runs = [run for run, _ in measured_runs]
        passed = sum(run.status == RunState.COMPLETED for run in runs)
        total_cost = sum(run.estimated_cost_usd for run in runs)
        total_tokens = sum(run.total_input_tokens + run.total_output_tokens for run in runs)
        total_input_tokens = sum(run.total_input_tokens for run in runs)
        total_output_tokens = sum(run.total_output_tokens for run in runs)
        cost_breakdown = {
            key: round(sum(run.cost_breakdown.get(key, 0) for run in runs), 8)
            for key in (
                "successful_provider_attempts_usd",
                "failed_retry_escalation_usd",
                "context_optimization_usd",
                "verification_usd",
                "recovery_usd",
                "total_usd",
            )
        }
        information_loss_failures = sum(
            any(action.get("attribution") in {"compression_loss", "missing_context"} for action in run.recovery_actions)
            for run in runs
        )
        quality_guard_fallbacks = [
            run for run in runs if run.quality_guard["fallback_used"]
        ]
        refused_optimizations = sum(
            optimization["refused"] for _, optimization in measured_runs
        )
        rows.append({
            "strategy": arm,
            "label": arm.replace("_", " ").title(),
            "requests": len(runs),
            "passed": passed,
            "success_rate": round(passed / len(runs), 4) if runs else 0,
            "success_rate_ci": wilson_interval(passed, len(runs)),
            "average_quality": round(sum(run.quality_score for run in runs) / len(runs), 4) if runs else 0,
            "estimated_cost_usd": round(total_cost, 8),
            "total_tokens": total_tokens,
            "total_input_tokens": total_input_tokens,
            "total_output_tokens": total_output_tokens,
            "context_tokens": {
                "original": sum(
                    optimization["original_context_tokens"]
                    for _, optimization in measured_runs
                ),
                "optimized": sum(
                    optimization["optimized_context_tokens"]
                    for _, optimization in measured_runs
                ),
                "saved": sum(
                    optimization["tokens_saved"]
                    for _, optimization in measured_runs
                ),
                "metric_provenance": "simulated_demo",
            },
            "cost_breakdown": cost_breakdown,
            "average_latency_ms": round(sum(run.latency_ms for run in runs) / len(runs), 2) if runs else 0,
            "first_attempt_success_rate": round(
                sum(run.status == RunState.COMPLETED and len(run.attempts) == 1 for run in runs) / len(runs), 4
            ) if runs else 0,
            "retry_rate": round(sum(len(run.attempts) > 1 for run in runs) / len(runs), 4) if runs else 0,
            "restoration_rate": round(
                sum(any(action.get("action") == "restore_original_context" for action in run.recovery_actions) for run in runs) / len(runs), 4
            ) if runs else 0,
            "escalation_rate": round(
                sum(len({attempt.model_id for attempt in run.attempts}) > 1 for run in runs) / len(runs), 4
            ) if runs else 0,
            "cost_per_verified_success_usd": round(total_cost / passed, 8) if passed else None,
            "cost_per_verified_success_ci_usd": _cost_per_verified_success_interval(
                runs,
                seed=20260918 + list(ARMS).index(arm),
            ),
            "information_loss_failure_rate": round(
                information_loss_failures / len(runs), 4
            ) if runs else 0,
            "failed_request_cost_usd": round(sum(
                run.estimated_cost_usd for run in runs if run.status != RunState.COMPLETED
            ), 8),
            "refused_optimization_count": refused_optimizations,
            "quality_guard": {
                "status": (
                    "failed" if any(
                        run.quality_guard["status"] == "fallback_failed"
                        for run in runs
                    ) else "passed"
                ),
                "fallback_count": len(quality_guard_fallbacks),
                "candidate_cost_usd": round(sum(
                    run.quality_guard["candidate_cost_usd"] for run in runs
                ), 8),
                "fallback_cost_usd": round(sum(
                    run.quality_guard["fallback_cost_usd"] for run in runs
                ), 8),
                "guard_overhead_cost_usd": round(sum(
                    run.quality_guard["guard_overhead_cost_usd"] for run in runs
                ), 8),
                "metric_provenance": "simulated_demo",
            },
            "metric_source": "simulated_demo",
        })
        items.extend({
            "strategy": arm,
            "fixture_id": fixture.id,
            "task_type": fixture.task_type,
            "passed": run.status == RunState.COMPLETED,
            "estimated_cost_usd": run.estimated_cost_usd,
            "quality_score": run.quality_score,
            "latency_ms": run.latency_ms,
            "tokens": run.total_input_tokens + run.total_output_tokens,
            "input_tokens": run.total_input_tokens,
            "output_tokens": run.total_output_tokens,
            "optimization": optimization,
            "attempts": [attempt.model_id for attempt in run.attempts],
            "attempt_evidence": _attempt_evidence(run),
            "context_variants": [
                "optimized" if optimization["changed"] else attempt.context_variant
                for attempt in run.attempts
            ],
            "information_loss_failure": any(
                action.get("attribution") in {"compression_loss", "missing_context"}
                for action in run.recovery_actions
            ),
            "retry_count": max(0, len(run.attempts) - 1),
            "restored": any(
                action.get("action") == "restore_original_context"
                for action in run.recovery_actions
            ),
            "recovery_actions": run.recovery_actions,
            "cost_breakdown": run.cost_breakdown,
            "quality_guard": run.quality_guard,
            "metric_source": "simulated_demo",
        } for fixture, (run, optimization) in zip(
            fixtures, measured_runs, strict=True
        ))
    by_arm = {row["strategy"]: row for row in rows}
    baseline = by_arm["large_original"]
    full = by_arm["full_cora"]
    net_savings = (
        (baseline["estimated_cost_usd"] - full["estimated_cost_usd"])
        / baseline["estimated_cost_usd"]
        if baseline["estimated_cost_usd"] else 0
    )
    baseline_items = {
        item["fixture_id"]: item for item in items if item["strategy"] == "large_original"
    }
    full_items = {
        item["fixture_id"]: item for item in items if item["strategy"] == "full_cora"
    }
    paired_deltas = []
    loss_cases = []
    for fixture_id in sorted(baseline_items):
        baseline_item = baseline_items[fixture_id]
        full_item = full_items[fixture_id]
        delta = round(full_item["estimated_cost_usd"] - baseline_item["estimated_cost_usd"], 8)
        pair = {
            "fixture_id": fixture_id,
            "cost_delta_usd": delta,
            "token_delta": full_item["tokens"] - baseline_item["tokens"],
            "quality_delta": round(full_item["quality_score"] - baseline_item["quality_score"], 4),
            "baseline_passed": baseline_item["passed"],
            "full_cora_passed": full_item["passed"],
        }
        paired_deltas.append(pair)
        if (
            delta > 0
            or pair["quality_delta"] < -QUALITY_REGRESSION_THRESHOLD
            or (baseline_item["passed"] and not full_item["passed"])
        ):
            loss_cases.append(pair)
    quality_regression = round(
        baseline["average_quality"] - full["average_quality"], 4
    )
    maximum_fixture_quality_regression = round(max(
        (max(0.0, -pair["quality_delta"]) for pair in paired_deltas),
        default=0.0,
    ), 4)
    quality_gate_suppressed = (
        full["passed"] < baseline["passed"]
        or quality_regression > QUALITY_REGRESSION_THRESHOLD
        or maximum_fixture_quality_regression > QUALITY_REGRESSION_THRESHOLD
    )
    return {
        "results": rows,
        "items": items,
        "metrics": {
            "objective": "cost_per_verified_success",
            "full_cora_vs_large_original_savings": round(net_savings, 4),
            "claimable_full_cora_vs_large_original_savings": (
                None if quality_gate_suppressed else round(net_savings, 4)
            ),
            "primary_cost_per_verified_success": {
                "large_original_usd": baseline["cost_per_verified_success_usd"],
                "large_original_ci_usd": baseline["cost_per_verified_success_ci_usd"],
                "full_cora_usd": full["cost_per_verified_success_usd"],
                "full_cora_ci_usd": full["cost_per_verified_success_ci_usd"],
                "metric_provenance": "simulated_demo",
            },
            "component_costs": {
                "compression_only_delta_usd": round(
                    baseline["estimated_cost_usd"]
                    - by_arm["large_compressed"]["estimated_cost_usd"],
                    8,
                ),
                "routing_only_delta_usd": round(
                    baseline["estimated_cost_usd"]
                    - by_arm["cora_original"]["estimated_cost_usd"],
                    8,
                ),
                "optimized_routing_delta_usd": round(
                    by_arm["large_compressed"]["estimated_cost_usd"]
                    - full["estimated_cost_usd"],
                    8,
                ),
                "full_cora_failed_retry_escalation_usd": full["cost_breakdown"][
                    "failed_retry_escalation_usd"
                ],
                "metric_provenance": "simulated_demo",
            },
            "quality_guard": {
                **full["quality_guard"],
                "refused_optimization_count": full[
                    "refused_optimization_count"
                ],
                "refused_optimization_cost_usd": 0.0,
            },
            "token_changes": {
                "large_original_total": baseline["total_tokens"],
                "full_cora_total": full["total_tokens"],
                "delta": full["total_tokens"] - baseline["total_tokens"],
                "optimized_context_tokens_saved": full["context_tokens"]["saved"],
                "metric_provenance": "simulated_demo",
            },
            "quality_regression_gate": {
                "status": "suppressed" if quality_gate_suppressed else "passed",
                "claim_suppressed": quality_gate_suppressed,
                "maximum_average_quality_regression": QUALITY_REGRESSION_THRESHOLD,
                "observed_average_quality_regression": quality_regression,
                "maximum_fixture_quality_regression": QUALITY_REGRESSION_THRESHOLD,
                "observed_maximum_fixture_quality_regression": (
                    maximum_fixture_quality_regression
                ),
                "baseline_verified_successes": baseline["passed"],
                "full_cora_verified_successes": full["passed"],
                "metric_provenance": "simulated_demo",
            },
            "information_loss_failures": sum(item["information_loss_failure"] for item in items if item["strategy"] == "full_cora"),
            "paired_deltas": paired_deltas,
            "loss_cases": loss_cases,
            "metric_source": "simulated_demo",
            "limitations": [
                "Mock cost, quality, token, and latency values are simulated demo data.",
                "Savings are workload-specific and include failed attempts in total cost.",
            ],
        },
    }
