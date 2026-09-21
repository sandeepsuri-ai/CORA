from __future__ import annotations

import random
import tempfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Sequence

from .benchmark_metrics import wilson_interval
from .database import RunStore
from .engine import CoraEngine, MockProvider, PASS_MODEL
from .schemas import AgentRunRequest, RunState
from .settings import Settings


EXPERIMENT_VERSION = "vaeg-end-to-end-v1"
ARMS = ("legacy", "shadow", "candidate")
VERIFICATION_OPERATION_COST = Decimal("0.00000200")
RESTORATION_OPERATION_COST = Decimal("0.00000100")
BOOTSTRAP_SEED = 20260919
BOOTSTRAP_SAMPLES = 2_000


@dataclass(frozen=True)
class ExperimentThresholds:
    minimum_cost_improvement: float = 0.05
    maximum_quality_regression: float = 0.02
    maximum_planner_p95_ms: float = 25.0


def run_vaeg_end_to_end_experiment(
    fixtures: Sequence[Any],
    thresholds: ExperimentThresholds = ExperimentThresholds(),
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="cora-vaeg-e2e-") as directory:
        for arm in ARMS:
            store = RunStore(
                f"sqlite:///{Path(directory, f'{arm}.db').as_posix()}"
            )
            engine = CoraEngine(
                store,
                provider=MockProvider(),
                pass_model=PASS_MODEL,
                settings=Settings(vaeg_mode=arm),
            )
            try:
                for fixture in fixtures:
                    items.append(_run_fixture(engine, fixture, arm))
            finally:
                store.engine.dispose()

    summaries = [_summarize_arm(items, arm) for arm in ARMS]
    paired = _paired_analysis(items, thresholds)
    return {
        "experiment_version": EXPERIMENT_VERSION,
        "evidence_type": "simulated_demo",
        "bootstrap": {
            "seed": BOOTSTRAP_SEED,
            "samples": BOOTSTRAP_SAMPLES,
            "method": "paired_fixture_bootstrap",
        },
        "thresholds": {
            "minimum_cost_improvement": thresholds.minimum_cost_improvement,
            "maximum_quality_regression": thresholds.maximum_quality_regression,
            "maximum_planner_p95_ms": thresholds.maximum_planner_p95_ms,
        },
        "arms": summaries,
        "paired_candidate_vs_legacy": paired,
        "items": sorted(items, key=lambda row: (row["fixture_id"], row["arm"])),
        "limitations": [
            "All provider cost, token, latency, quality, and savings values are simulated demo data.",
            "The 18-fixture corpus is authored and is not an independent natural-omission holdout.",
            "Planner duration is measured separately because wall-clock values are not byte reproducible.",
            "No live provider calls, invoices, human ratings, customer traffic, or VS Code host-model usage are included.",
        ],
    }


def _run_fixture(engine: CoraEngine, fixture: Any, arm: str) -> dict[str, Any]:
    request = AgentRunRequest(
        prompt=fixture.prompt,
        context=fixture.context,
        task_type=fixture.task_type,
        expected_answer=fixture.expected_answer,
        fixture_id=fixture.id,
        optimize_context=True,
        optimization_mode="balanced",
        mode="mock",
        retention_mode="metadata_only",
        compare_baseline=False,
        constraints={
            "quality_threshold": fixture.quality_threshold,
            "allowed_tiers": fixture.eligible_tiers,
            "max_attempts": 3,
            "max_critical_information_loss_risk": 0.1,
        },
    )
    response = engine.run(request, strategy="cora", persist=False)
    attempt_costs = [Decimal(str(attempt.estimated_cost_usd)) for attempt in response.attempts]
    candidate_cost = attempt_costs[0] if attempt_costs else Decimal("0")
    retry_fallback_cost = sum(attempt_costs[1:], Decimal("0"))
    verification_cost = VERIFICATION_OPERATION_COST * len(response.attempts)
    restoration_actions = [
        action for action in response.recovery_actions
        if action["action"] in {"restore_protected_spans", "restore_original_context"}
    ]
    restoration_cost = RESTORATION_OPERATION_COST * len(restoration_actions)
    complete_cost = candidate_cost + retry_fallback_cost + verification_cost + restoration_cost
    plan = response.execution_plan or {}
    vaeg = plan.get("vaeg") or {}
    critical = vaeg.get("critical_information") or {}
    loss_risk = critical.get("loss_risk") or {}
    hard_violations = []
    if len(response.attempts) > request.constraints.max_attempts:
        hard_violations.append("attempt_limit")
    if Decimal(str(response.estimated_cost_usd)) > Decimal(str(request.constraints.max_cost_usd)):
        hard_violations.append("cost_budget")
    if response.latency_ms > request.constraints.max_latency_ms:
        hard_violations.append("latency_budget")
    if response.status == RunState.COMPLETED and response.attempts:
        if any(
            not verification.passed
            for verification in response.attempts[-1].verification
            if verification.mandatory
        ):
            hard_violations.append("mandatory_verification")
    return {
        "fixture_id": fixture.id,
        "task_type": str(fixture.task_type),
        "risk_level": fixture.risk_level,
        "arm": arm,
        "status": str(response.status),
        "verified_success": response.status == RunState.COMPLETED,
        "quality_score": response.quality_score,
        "input_tokens": response.total_input_tokens,
        "output_tokens": response.total_output_tokens,
        "simulated_latency_ms": response.latency_ms,
        "attempt_count": len(response.attempts),
        "model_path": [attempt.model_id for attempt in response.attempts],
        "context_path": [attempt.context_variant for attempt in response.attempts],
        "recovery_actions": [action["action"] for action in response.recovery_actions],
        "restored_estimated_tokens": sum(
            int(action.get("restored_estimated_tokens", 0))
            for action in restoration_actions
        ),
        "cost": {
            "transform_usd": "0E-8",
            "candidate_usd": _money(candidate_cost),
            "verify_usd": _money(verification_cost),
            "restore_usd": _money(restoration_cost),
            "retry_fallback_usd": _money(retry_fallback_cost),
            "total_usd": _money(complete_cost),
        },
        "planner": {
            "mode": vaeg.get("mode", "legacy"),
            "decision_applied": bool(vaeg.get("decision_applied", False)),
            "decision_different": bool(vaeg.get("decision_different", False)),
            "candidate_count": int(vaeg.get("candidate_count", 0)),
            "graph_node_count": int(vaeg.get("nodes_considered", 0)),
            "truncated": bool(vaeg.get("truncated", False)),
            "fallback_used": bool(vaeg.get("fallback_used", False)),
            "predicted_success_probability": plan.get("expected_success_probability"),
            "critical_loss_risk_upper_bound": loss_risk.get("upper_bound"),
            "natural_omission_detected": bool(loss_risk.get("value", 0) > 0),
        },
        "hard_constraint_violations": hard_violations,
        "metric_provenance": "simulated_demo",
    }


def _summarize_arm(items: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    rows = [row for row in items if row["arm"] == arm]
    successes = sum(row["verified_success"] for row in rows)
    costs = [Decimal(row["cost"]["total_usd"]) for row in rows]
    latencies = [row["simulated_latency_ms"] for row in rows]
    predictions = [
        (float(row["planner"]["predicted_success_probability"]), row["verified_success"])
        for row in rows
        if row["planner"]["predicted_success_probability"] is not None
    ]
    return {
        "arm": arm,
        "fixture_count": len(rows),
        "verified_successes": successes,
        "verified_success_rate": round(successes / len(rows), 6),
        "verified_success_ci": wilson_interval(successes, len(rows)),
        "average_quality": round(sum(row["quality_score"] for row in rows) / len(rows), 6),
        "total_cost_usd": _money(sum(costs, Decimal("0"))),
        "cost_per_verified_success_usd": _money(
            sum(costs, Decimal("0")) / successes if successes else Decimal("Infinity")
        ),
        "total_input_tokens": sum(row["input_tokens"] for row in rows),
        "total_output_tokens": sum(row["output_tokens"] for row in rows),
        "average_latency_ms": round(sum(latencies) / len(latencies), 4),
        "p50_latency_ms": _percentile(latencies, 0.5),
        "p95_latency_ms": _percentile(latencies, 0.95),
        "restoration_rate": round(
            sum(bool(row["restored_estimated_tokens"]) for row in rows) / len(rows), 6
        ),
        "escalation_rate": round(
            sum(len(set(row["model_path"])) > 1 for row in rows) / len(rows), 6
        ),
        "refusal_rate": round(
            sum(row["status"] == RunState.REVIEW_REQUIRED for row in rows) / len(rows), 6
        ),
        "hard_constraint_violation_count": sum(
            len(row["hard_constraint_violations"]) for row in rows
        ),
        "decision_difference_rate": round(
            sum(row["planner"]["decision_different"] for row in rows) / len(rows), 6
        ),
        "natural_omission_count": sum(
            row["planner"]["natural_omission_detected"] for row in rows
        ),
        "prediction_brier_score": (
            round(sum((probability - float(passed)) ** 2 for probability, passed in predictions) / len(predictions), 6)
            if predictions else None
        ),
        "metric_provenance": "simulated_demo",
    }


def _paired_analysis(
    items: list[dict[str, Any]], thresholds: ExperimentThresholds
) -> dict[str, Any]:
    by_key = {(row["fixture_id"], row["arm"]): row for row in items}
    fixture_ids = sorted({row["fixture_id"] for row in items})
    pairs = []
    for fixture_id in fixture_ids:
        legacy = by_key[(fixture_id, "legacy")]
        candidate = by_key[(fixture_id, "candidate")]
        quality_delta = candidate["quality_score"] - legacy["quality_score"]
        cost_delta = Decimal(candidate["cost"]["total_usd"]) - Decimal(
            legacy["cost"]["total_usd"]
        )
        observed_verified_costs = [
            Decimal(row["cost"]["total_usd"])
            for row in (legacy, candidate)
            if row["verified_success"]
        ]
        regret = (
            Decimal(candidate["cost"]["total_usd"]) - min(observed_verified_costs)
            if candidate["verified_success"] and observed_verified_costs
            else Decimal("0")
        )
        pairs.append({
            "fixture_id": fixture_id,
            "legacy_verified": legacy["verified_success"],
            "candidate_verified": candidate["verified_success"],
            "quality_delta": round(quality_delta, 6),
            "complete_cost_delta_usd": _money(cost_delta),
            "candidate_regret_usd": _money(regret),
            "decision_different": candidate["planner"]["decision_different"],
            "natural_omission_detected": candidate["planner"]["natural_omission_detected"],
        })

    summaries = {row["arm"]: row for row in (_summarize_arm(items, arm) for arm in ARMS)}
    legacy_cost = Decimal(summaries["legacy"]["cost_per_verified_success_usd"])
    candidate_cost = Decimal(summaries["candidate"]["cost_per_verified_success_usd"])
    improvement = (
        float((legacy_cost - candidate_cost) / legacy_cost)
        if legacy_cost and legacy_cost.is_finite() and candidate_cost.is_finite()
        else 0.0
    )
    quality_regressions = [max(0.0, -pair["quality_delta"]) for pair in pairs]
    bootstrap = _paired_bootstrap(items, fixture_ids)
    natural_omissions = sum(pair["natural_omission_detected"] for pair in pairs)
    decision_differences = sum(pair["decision_different"] for pair in pairs)
    hard_violations = summaries["candidate"]["hard_constraint_violation_count"]
    gates = {
        "cost_improvement": improvement >= thresholds.minimum_cost_improvement,
        "verified_success_noninferiority": (
            summaries["candidate"]["verified_successes"]
            >= summaries["legacy"]["verified_successes"]
        ),
        "maximum_quality_regression": max(quality_regressions, default=0.0)
        <= thresholds.maximum_quality_regression,
        "hard_constraints": hard_violations == 0,
        "confidence_interval_excludes_zero": bootstrap["upper"] < 0,
        "mechanism_exercised": natural_omissions > 0 and decision_differences > 0,
    }
    return {
        "complete_cost_per_verified_success_improvement": round(improvement, 6),
        "average_quality_delta": round(
            sum(pair["quality_delta"] for pair in pairs) / len(pairs), 6
        ),
        "maximum_quality_regression": round(max(quality_regressions, default=0.0), 6),
        "verified_success_delta": (
            summaries["candidate"]["verified_successes"]
            - summaries["legacy"]["verified_successes"]
        ),
        "decision_difference_count": decision_differences,
        "natural_omission_count": natural_omissions,
        "mean_candidate_regret_usd": _money(
            sum((Decimal(pair["candidate_regret_usd"]) for pair in pairs), Decimal("0"))
            / len(pairs)
        ),
        "paired_cost_delta_bootstrap_ci": bootstrap,
        "gates": gates,
        "promotion_eligible": all(gates.values()),
        "pairs": pairs,
    }


def _paired_bootstrap(
    items: list[dict[str, Any]], fixture_ids: list[str]
) -> dict[str, Any]:
    by_key = {(row["fixture_id"], row["arm"]): row for row in items}
    generator = random.Random(BOOTSTRAP_SEED)
    deltas: list[float] = []
    for _ in range(BOOTSTRAP_SAMPLES):
        sample = [fixture_ids[generator.randrange(len(fixture_ids))] for _ in fixture_ids]
        legacy_rows = [by_key[(fixture_id, "legacy")] for fixture_id in sample]
        candidate_rows = [by_key[(fixture_id, "candidate")] for fixture_id in sample]
        legacy_passed = sum(row["verified_success"] for row in legacy_rows)
        candidate_passed = sum(row["verified_success"] for row in candidate_rows)
        if not legacy_passed or not candidate_passed:
            continue
        legacy_cost = sum(Decimal(row["cost"]["total_usd"]) for row in legacy_rows) / legacy_passed
        candidate_cost = sum(Decimal(row["cost"]["total_usd"]) for row in candidate_rows) / candidate_passed
        deltas.append(float(candidate_cost - legacy_cost))
    return {
        "lower": round(_percentile(deltas, 0.025), 8),
        "upper": round(_percentile(deltas, 0.975), 8),
        "confidence": 0.95,
        "samples": len(deltas),
        "metric_provenance": "simulated_demo",
    }


def _percentile(values: Sequence[float | int], probability: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = round((len(ordered) - 1) * probability)
    return float(ordered[index])


def _money(value: Decimal) -> str:
    if not value.is_finite():
        return "Infinity"
    return str(value.quantize(Decimal("0.00000001")))