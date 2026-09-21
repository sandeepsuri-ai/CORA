from __future__ import annotations

import math
from collections import defaultdict
from typing import Any


def wilson_interval(successes: int, total: int, z: float = 1.96) -> dict[str, float]:
    if total == 0:
        return {"lower": 0.0, "upper": 0.0, "confidence": 0.95}
    proportion = successes / total
    denominator = 1 + z * z / total
    center = (proportion + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(proportion * (1 - proportion) / total + z * z / (4 * total * total)) / denominator
    return {"lower": round(max(0, center - margin), 4), "upper": round(min(1, center + margin), 4), "confidence": 0.95}


def _group(items: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        grouped[str(item[key])].append(item)
    return {
        group: {
            "requests": len(rows),
            "passed": sum(row["passed"] for row in rows),
            "success_rate": round(sum(row["passed"] for row in rows) / len(rows), 4),
            "average_quality": round(sum(row["quality_score"] for row in rows) / len(rows), 4),
            "estimated_cost_usd": round(sum(row["total_estimated_cost_usd"] for row in rows), 8),
            "average_latency_ms": round(sum(row["latency_ms"] for row in rows) / len(rows), 2),
        }
        for group, rows in sorted(grouped.items())
    }


def summarize_benchmark(
    strategy_rows: list[dict[str, Any]],
    item_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    by_strategy = {row["strategy"]: row for row in strategy_rows}
    baseline = by_strategy["large_only"]
    cora = by_strategy["cora"]
    quality_retention = cora["average_quality"] / baseline["average_quality"] if baseline["average_quality"] else 0
    raw_savings = (
        (baseline["total_estimated_cost_usd"] - cora["total_estimated_cost_usd"])
        / baseline["total_estimated_cost_usd"]
        if baseline["total_estimated_cost_usd"]
        else 0
    )
    verified_savings = (
        raw_savings * min(1.0, quality_retention)
        if raw_savings >= 0
        else raw_savings
    )
    cora_items = [item for item in item_rows if item["strategy"] == "cora"]
    baseline_items = {item["fixture_id"]: item for item in item_rows if item["strategy"] == "large_only"}
    loss_cases = []
    direct_large_cases = []
    for item in cora_items:
        baseline_item = baseline_items[item["fixture_id"]]
        delta = item["total_estimated_cost_usd"] - baseline_item["total_estimated_cost_usd"]
        if delta > 0:
            loss_cases.append({
                "fixture_id": item["fixture_id"],
                "task_type": item["task_type"],
                "cost_delta_usd": round(delta, 8),
                "cora_cost_usd": item["total_estimated_cost_usd"],
                "baseline_cost_usd": baseline_item["total_estimated_cost_usd"],
                "attempts": item["attempts"],
            })
        if item["attempts"] and item["attempts"][0].endswith("large"):
            direct_large_cases.append(item["fixture_id"])
    verification_cost = sum(item["verification_estimated_cost_usd"] for item in cora_items)
    inference_cost = sum(item["inference_estimated_cost_usd"] for item in cora_items)
    escalation_cost = sum(item["escalation_estimated_cost_usd"] for item in cora_items)
    passed = sum(item["passed"] for item in cora_items)
    first_attempt = sum(item["passed"] and len(item["attempts"]) == 1 for item in cora_items)
    return {
        "primary_metric": {
            "name": "quality_adjusted_savings",
            "value": round(verified_savings, 4),
            "raw_cost_savings": round(raw_savings, 4),
            "quality_retention": round(quality_retention, 4),
            "formula": "((baseline_cost - cora_cost) / baseline_cost) * min(quality_retention, 1)",
        },
        "cost_per_verified_success_usd": round(cora["total_estimated_cost_usd"] / passed, 8) if passed else 0,
        "added_routing_latency_ms": round(cora["average_latency_ms"] - baseline["average_latency_ms"], 2),
        "first_attempt_success_rate": round(first_attempt / len(cora_items), 4) if cora_items else 0,
        "first_attempt_success_ci": wilson_interval(first_attempt, len(cora_items)),
        "success_rate_ci": wilson_interval(passed, len(cora_items)),
        "cost_breakdown": {
            "inference_estimated_cost_usd": round(inference_cost, 8),
            "verification_estimated_cost_usd": round(verification_cost, 8),
            "escalation_estimated_cost_usd": round(escalation_cost, 8),
            "total_estimated_cost_usd": round(inference_cost + verification_cost, 8),
        },
        "escalation_overhead": {
            "estimated_cost_usd": round(escalation_cost, 8),
            "rate": cora["escalation_rate"],
        },
        "loss_cases": loss_cases,
        "direct_large_cases": direct_large_cases,
        "difficulty_distribution": _group(cora_items, "difficulty"),
        "performance_by_task": _group(cora_items, "task_type"),
        "limitations": [
            "Twenty-four synthetic fixtures provide directional evidence, not statistical proof.",
            "Mock quality, token, latency, and price values are simulated demo data.",
            "Wilson intervals quantify sampling uncertainty only; they do not remove benchmark-design bias.",
        ],
    }
