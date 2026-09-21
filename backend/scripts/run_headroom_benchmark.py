from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from app.adapters.headroom_worker import (
    HeadroomBenchmarkWorker,
    HeadroomWorkerConfig,
)
from app.configuration import load_benchmark_dataset


DATASET_ID = "cora-superset-v1"


def build_report(
    worker: HeadroomBenchmarkWorker,
    *,
    split: str = "evaluation",
) -> dict[str, Any]:
    dataset = load_benchmark_dataset(DATASET_ID)
    fixtures = [fixture for fixture in dataset.fixtures if fixture.split == split]
    readiness = worker.status()
    items = []
    if readiness.ready:
        for fixture in fixtures:
            result = worker.run_benchmark({
                "purpose": "benchmark",
                "operation": "compress",
                "fixture_id": fixture.id,
                "prompt": fixture.prompt,
                "context": fixture.context,
                "task_type": fixture.task_type.value,
                "expected_answer": fixture.expected_answer,
                "quality_threshold": fixture.quality_threshold,
                "risk_level": fixture.risk_level,
                "compression_expectation": fixture.compression_expectation,
            })
            items.append(result.to_dict())
    status_counts = Counter(item["status"] for item in items)
    return {
        "schema_version": "cora.headroom-benchmark-report.v1",
        "benchmark_only": True,
        "dataset_id": dataset.dataset_id,
        "dataset_version": dataset.version,
        "dataset_frozen_at": dataset.frozen_at,
        "dataset_split": split,
        "fixture_count": len(fixtures),
        "execution_status": readiness.to_dict(),
        "manifest": readiness.manifest,
        "labels": {
            "headroom_result_provenance": [
                "third_party_simulated",
                "locally_measured",
            ],
            "worker_metrics": "locally_measured",
            "host_model_usage_included": False,
            "evidence_written_by_default": False,
            "network_isolation": "best_effort_offline_environment; not an OS sandbox",
        },
        "summary": {
            "attempted": len(items),
            "completed": status_counts.get("completed", 0),
            "status_counts": dict(sorted(status_counts.items())),
        },
        "items": items,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the frozen A6 context corpus through an isolated external "
            "Headroom JSON-stdio benchmark process."
        )
    )
    parser.add_argument("--enable-headroom", action="store_true")
    parser.add_argument("--executable", default="headroom")
    parser.add_argument(
        "--command-arg",
        action="append",
        default=[],
        help="Argument for the external JSON-stdio Headroom process; repeat as needed.",
    )
    parser.add_argument("--expected-version")
    parser.add_argument("--split", choices=["development", "evaluation"], default="evaluation")
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    parser.add_argument("--max-input-bytes", type=int, default=1_048_576)
    parser.add_argument("--max-output-bytes", type=int, default=4_194_304)
    parser.add_argument(
        "--allow-network",
        action="store_true",
        help="Explicitly opt in to network access for the external process.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Explicit report path. Without this option the report is printed only.",
    )
    return parser


def main() -> None:
    args = _parser().parse_args()
    worker = HeadroomBenchmarkWorker(HeadroomWorkerConfig(
        enabled=args.enable_headroom,
        executable=args.executable,
        command_args=tuple(args.command_arg),
        expected_version=args.expected_version,
        timeout_seconds=args.timeout_seconds,
        max_input_bytes=args.max_input_bytes,
        max_output_bytes=args.max_output_bytes,
        allow_network=args.allow_network,
    ))
    report = build_report(worker, split=args.split)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(rendered, end="")
        return
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    main()