from __future__ import annotations

import hashlib
import json
from itertools import combinations
from pathlib import Path
from typing import Any

from .engine import CoraEngine


EVIDENCE_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "evidence"
    / "cora-simulated-panel-v1.json"
)


def _strategy_for_label(fixture_id: str, label: str) -> str:
    large_first = int(hashlib.sha256(fixture_id.encode()).hexdigest()[:2], 16) % 2 == 0
    order = ("large_only", "cora") if large_first else ("cora", "large_only")
    return order[0 if label == "A" else 1]


def _fleiss_kappa(decisions: list[list[bool]]) -> float:
    if not decisions:
        return 0.0
    annotator_count = len(decisions[0])
    if annotator_count < 2:
        return 1.0
    agreement = []
    passed_total = 0
    for row in decisions:
        passed = sum(row)
        failed = annotator_count - passed
        passed_total += passed
        agreement.append(
            (passed * (passed - 1) + failed * (failed - 1))
            / (annotator_count * (annotator_count - 1))
        )
    observed = sum(agreement) / len(agreement)
    passed_probability = passed_total / (len(decisions) * annotator_count)
    expected = passed_probability**2 + (1 - passed_probability) ** 2
    return round((observed - expected) / (1 - expected), 4) if expected < 1 else 1.0


def build_simulated_panel_study(engine: CoraEngine) -> dict[str, Any]:
    panel = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    benchmark = engine.benchmark(["large_only", "cora"], split="evaluation")
    fixture_ids = {
        item["fixture_id"] for item in benchmark["items"] if item["strategy"] == "cora"
    }
    annotators = panel["annotators"]
    if panel["dataset_version"] != benchmark["dataset_version"]:
        raise RuntimeError("Panel and benchmark dataset versions do not match.")
    for annotator in annotators:
        if {rating["fixture_id"] for rating in annotator["ratings"]} != fixture_ids:
            raise RuntimeError(f"Annotator {annotator['annotator_id']} has incomplete fixture coverage.")

    indexed = {
        annotator["annotator_id"]: {
            rating["fixture_id"]: rating for rating in annotator["ratings"]
        }
        for annotator in annotators
    }
    annotator_ids = list(indexed)
    strategy_scores: dict[str, list[float]] = {"large_only": [], "cora": []}
    strategy_passes: dict[str, int] = {"large_only": 0, "cora": 0}
    decision_rows: list[list[bool]] = []
    panel_items = []
    pair_agreements = []

    for fixture_id in sorted(fixture_ids):
        item: dict[str, Any] = {"fixture_id": fixture_id, "candidates": {}}
        for label in ("A", "B"):
            ratings = [indexed[annotator_id][fixture_id][label] for annotator_id in annotator_ids]
            decisions = [rating["passed"] for rating in ratings]
            scores = [rating["score"] for rating in ratings]
            strategy = _strategy_for_label(fixture_id, label)
            majority_passed = sum(decisions) > len(decisions) / 2
            average_score = sum(scores) / len(scores)
            strategy_scores[strategy].append(average_score)
            strategy_passes[strategy] += int(majority_passed)
            decision_rows.append(decisions)
            pair_agreements.extend(
                left == right for left, right in combinations(decisions, 2)
            )
            item["candidates"][label] = {
                "strategy": strategy,
                "mean_proxy_score": round(average_score, 4),
                "proxy_pass_votes": sum(decisions),
                "proxy_fail_votes": len(decisions) - sum(decisions),
                "strict_majority_passed": majority_passed,
            }
        panel_items.append(item)

    benchmark_rows = {row["strategy"]: row for row in benchmark["results"]}
    benchmark_items = {
        strategy: [item for item in benchmark["items"] if item["strategy"] == strategy]
        for strategy in ("large_only", "cora")
    }
    strategy_summary = []
    for strategy in ("large_only", "cora"):
        majority_passes = strategy_passes[strategy]
        total_cost = benchmark_rows[strategy]["total_estimated_cost_usd"]
        strategy_summary.append(
            {
                "strategy": strategy,
                "fixtures": len(strategy_scores[strategy]),
                "mean_proxy_quality": round(
                    sum(strategy_scores[strategy]) / len(strategy_scores[strategy]), 4
                ),
                "strict_majority_passes": majority_passes,
                "strict_majority_pass_rate": round(majority_passes / len(fixture_ids), 4),
                "simulated_total_cost_usd": total_cost,
                "simulated_cost_per_majority_pass_usd": (
                    round(total_cost / majority_passes, 8) if majority_passes else None
                ),
            }
        )

    summary_by_strategy = {row["strategy"]: row for row in strategy_summary}
    baseline = summary_by_strategy["large_only"]
    cora = summary_by_strategy["cora"]
    raw_savings = (
        (baseline["simulated_total_cost_usd"] - cora["simulated_total_cost_usd"])
        / baseline["simulated_total_cost_usd"]
    )
    quality_retention = cora["mean_proxy_quality"] / baseline["mean_proxy_quality"]
    invoice_reconciliation = []
    for strategy in ("large_only", "cora"):
        telemetry_total = benchmark_rows[strategy]["total_estimated_cost_usd"]
        generated_invoice_total = round(
            sum(item["total_estimated_cost_usd"] for item in benchmark_items[strategy]), 8
        )
        invoice_reconciliation.append(
            {
                "strategy": strategy,
                "telemetry_total_usd": telemetry_total,
                "generated_invoice_total_usd": generated_invoice_total,
                "difference_usd": round(generated_invoice_total - telemetry_total, 8),
                "reconciled": abs(generated_invoice_total - telemetry_total) < 0.00000001,
            }
        )

    return {
        "study_id": panel["study_id"],
        "version": panel["version"],
        "evidence_type": panel["evidence_type"],
        "dataset_id": panel["dataset_id"],
        "dataset_version": panel["dataset_version"],
        "dataset_split": panel["dataset_split"],
        "fixture_count": len(fixture_ids),
        "annotator_count": len(annotators),
        "annotators": [
            {
                "annotator_id": annotator["annotator_id"],
                "annotator_type": annotator["annotator_type"],
                "persona": annotator["persona"],
            }
            for annotator in annotators
        ],
        "human_annotators": panel["human_annotators"],
        "live_provider_calls": panel["live_provider_calls"],
        "paid_provider_calls": panel["paid_provider_calls"],
        "candidate_labels_blinded_during_annotation": True,
        "agreement": {
            "fleiss_kappa_binary_pass": _fleiss_kappa(decision_rows),
            "pairwise_binary_agreement": round(
                sum(pair_agreements) / len(pair_agreements), 4
            ),
            "rating_units": len(decision_rows),
        },
        "strategy_summary": strategy_summary,
        "panel_quality_adjusted_savings": {
            "raw_simulated_cost_savings": round(raw_savings, 4),
            "proxy_quality_retention": round(quality_retention, 4),
            "value": round(raw_savings * min(quality_retention, 1), 4),
        },
        "invoice_reconciliation": {
            "authoritative_invoice": False,
            "independent_from_telemetry": False,
            "source": "generated_from_same_simulated_usage",
            "rows": invoice_reconciliation,
        },
        "limitations": panel["limitations"],
        "items": panel_items,
    }