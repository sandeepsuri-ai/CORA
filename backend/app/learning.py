from __future__ import annotations

from typing import Any

from .database import RunStore
from .routing_model import (
    HardConstraints,
    RoutingDecision,
    RoutingFeatures,
    RoutingSuggestion,
    allocate_canary,
    evaluate,
    kill_switch_decision,
    suggest,
)


__all__ = [
    "HardConstraints",
    "RoutingDecision",
    "RoutingFeatures",
    "RoutingSuggestion",
    "allocate_canary",
    "evaluate",
    "kill_switch_decision",
    "learn_from_failures",
    "suggest",
]


def learn_from_failures(store: RunStore, project_id: str, limit: int = 100) -> dict[str, Any]:
    runs = store.list_runs(limit=limit, project_id=project_id)
    failed = [run for run in runs if run["status"] in {"FAILED", "REVIEW_REQUIRED"}]
    evaluator_counts: dict[str, int] = {}
    provider_errors = 0
    budget_failures = 0
    for run in failed:
        for attempt in run.get("attempts", []):
            if attempt.get("error"):
                provider_errors += 1
            for result in attempt.get("verification", []):
                if not result.get("passed", True):
                    evaluator = result.get("evaluator", "unknown")
                    evaluator_counts[evaluator] = evaluator_counts.get(evaluator, 0) + 1
        if any("budget" in event.get("detail", "").casefold() for event in run.get("trace", [])):
            budget_failures += 1
    recommendations: list[dict[str, Any]] = []
    for evaluator, count in sorted(evaluator_counts.items(), key=lambda item: item[1], reverse=True):
        recommendations.append({
            "rule": f"Strengthen or preflight the {evaluator} contract before generation.",
            "evidence_count": count,
            "source": "persisted_failed_runs",
        })
    if provider_errors:
        recommendations.append({"rule": "Prefer healthy alternate providers after retryable failures.", "evidence_count": provider_errors, "source": "persisted_failed_runs"})
    if budget_failures:
        recommendations.append({"rule": "Reduce context or route to an economical tier before budget exhaustion.", "evidence_count": budget_failures, "source": "persisted_failed_runs"})
    return {
        "analyzed_runs": len(runs),
        "failed_or_review_runs": len(failed),
        "recommendations": recommendations,
        "writes_instruction_files": False,
        "evidence_source": "local_cora_telemetry",
    }