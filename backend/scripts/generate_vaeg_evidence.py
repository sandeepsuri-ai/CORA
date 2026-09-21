from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from app.configuration import REPOSITORY_ROOT, load_models
from app.planning.protected_spans import (
    assess_critical_information_loss,
    extract_protected_spans,
    select_restoration_spans,
    span_category_counts,
)
from app.tokenization import estimate_tokens


DATASET_PATH = REPOSITORY_ROOT / "data" / "benchmarks" / "cora-superset-v1.json"
OUTPUT_PATH = REPOSITORY_ROOT / "data" / "evidence" / "vaeg-restoration-mechanics-v1.json"
ARTIFACT_VERSION = "1.0.0"
POLICIES = (
    "no_restoration",
    "full_context_retry",
    "selective_restoration",
    "direct_escalation",
    "selective_restoration_then_escalation",
)


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _input_cost(tokens: int, price_per_million: float) -> float:
    return round(tokens * price_per_million / 1_000_000, 8)


def build_evidence() -> dict[str, Any]:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    models = load_models()
    medium = next(model for model in models if model.tier == "medium")
    large = next(model for model in models if model.tier == "large")
    rows: list[dict[str, Any]] = []

    for fixture in dataset["fixtures"]:
        if fixture["split"] != "evaluation":
            continue
        original = str(fixture["context"])
        spans = extract_protected_spans(original, segment_id=str(fixture["id"]))
        injected = max(spans, key=lambda span: (span.priority, -span.start), default=None)
        transformed = (
            original[:injected.start] + original[injected.end:]
            if injected is not None
            else original
        )
        assessment = assess_critical_information_loss(spans, original, transformed)
        selection = select_restoration_spans(
            spans,
            assessment,
            original,
            fixture.get("verification_methods", ()),
        )
        selective_context = (
            f"{transformed}\n{selection.restored_text}"
            if selection.restored_text
            else transformed
        )
        contexts = {
            "no_restoration": transformed,
            "full_context_retry": original,
            "selective_restoration": selective_context,
            "direct_escalation": transformed,
            "selective_restoration_then_escalation": selective_context,
        }
        for policy in POLICIES:
            policy_context = contexts[policy]
            policy_assessment = assess_critical_information_loss(
                spans, original, policy_context
            )
            input_tokens = estimate_tokens(policy_context)
            if policy == "no_restoration":
                incremental_cost = 0.0
                incremental_latency = 0
                attempts = 0
            elif policy == "direct_escalation":
                incremental_cost = _input_cost(input_tokens, large.input_price_per_million)
                incremental_latency = large.average_latency_ms
                attempts = 1
            elif policy == "selective_restoration_then_escalation":
                incremental_cost = round(
                    _input_cost(input_tokens, medium.input_price_per_million)
                    + _input_cost(input_tokens, large.input_price_per_million),
                    8,
                )
                incremental_latency = medium.average_latency_ms + large.average_latency_ms
                attempts = 2
            else:
                incremental_cost = _input_cost(input_tokens, medium.input_price_per_million)
                incremental_latency = medium.average_latency_ms
                attempts = 1
            rows.append({
                "fixture_id": fixture["id"],
                "task_type": fixture["task_type"],
                "risk_level": fixture["risk_level"],
                "policy": policy,
                "fault_injection": "remove_one_highest_priority_protected_span",
                "protected_span_count": len(spans),
                "protected_span_categories": span_category_counts(spans),
                "injected_span_id": injected.span_id if injected is not None else None,
                "selected_span_ids": [span.span_id for span in selection.spans]
                if "selective" in policy
                else [],
                "policy_input_tokens": input_tokens,
                "restored_estimated_tokens": (
                    estimate_tokens(original)
                    if policy == "full_context_retry"
                    else selection.estimated_tokens
                    if "selective" in policy
                    else 0
                ),
                "critical_information_loss_risk": policy_assessment.estimate.model_dump(mode="json"),
                "incremental_attempts": attempts,
                "incremental_input_cost_usd": incremental_cost,
                "incremental_latency_ms": incremental_latency,
                "metric_provenance": "simulation",
            })

    summaries = []
    for policy in POLICIES:
        policy_rows = [row for row in rows if row["policy"] == policy]
        count = len(policy_rows)
        summaries.append({
            "policy": policy,
            "fixture_count": count,
            "mean_policy_input_tokens": round(
                sum(row["policy_input_tokens"] for row in policy_rows) / count, 4
            ),
            "mean_restored_estimated_tokens": round(
                sum(row["restored_estimated_tokens"] for row in policy_rows) / count, 4
            ),
            "mean_critical_information_loss_risk_upper_bound": round(
                sum(
                    row["critical_information_loss_risk"]["upper_bound"]
                    for row in policy_rows
                ) / count,
                6,
            ),
            "total_incremental_input_cost_usd": round(
                sum(row["incremental_input_cost_usd"] for row in policy_rows), 8
            ),
            "total_incremental_latency_ms": sum(
                row["incremental_latency_ms"] for row in policy_rows
            ),
            "metric_provenance": "simulation",
        })

    artifact: dict[str, Any] = {
        "artifact_id": "vaeg-restoration-mechanics-v1",
        "artifact_version": ARTIFACT_VERSION,
        "evidence_type": "simulated_demo",
        "generated_at": dataset["frozen_at"],
        "dataset": {
            "id": dataset["dataset_id"],
            "version": dataset["version"],
            "split": "evaluation",
            "source_sha256": _file_sha256(DATASET_PATH),
        },
        "method": {
            "kind": "deterministic_fault_injection",
            "description": (
                "Removes one highest-priority protected span, then measures span preservation "
                "and simulated incremental retry input cost/latency for five policies."
            ),
            "quality_outcomes_measured": False,
            "provider_calls_made": False,
            "claim_eligible": False,
        },
        "policies": list(POLICIES),
        "summary": summaries,
        "items": rows,
        "limitations": [
            "This is a mechanism and fault-injection study, not an end-task quality benchmark.",
            "Cost and latency values are simulated demo data from configured model metadata.",
            "No provider calls, invoice reconciliation, or human ratings were performed.",
            "The injected omission is synthetic and must not be interpreted as a natural optimizer failure rate.",
            "No savings, superiority, novelty, or production claim is supported by this artifact.",
            "VS Code Copilot host-model usage is excluded.",
        ],
        "reproduction_command": "cd backend && python -m scripts.generate_vaeg_evidence --check",
    }
    artifact["artifact_sha256"] = _canonical_sha256(artifact)
    return artifact


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(build_evidence(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT_PATH.exists() or OUTPUT_PATH.read_text(encoding="utf-8") != rendered:
            raise SystemExit("VAEG evidence artifact is stale; regenerate without --check.")
        return
    OUTPUT_PATH.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    main()