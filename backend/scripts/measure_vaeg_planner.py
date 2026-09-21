from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from app.configuration import load_benchmark_dataset
from app.database import RunStore
from app.engine import CoraEngine, MockProvider, PASS_MODEL
from app.schemas import AgentRunRequest
from app.settings import Settings


def _percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    index = round((len(ordered) - 1) * probability)
    return round(ordered[index], 4)


def measure(repeats: int) -> dict[str, object]:
    fixtures = [
        fixture
        for fixture in load_benchmark_dataset("cora-superset-v1").fixtures
        if fixture.split == "evaluation"
    ]
    durations: list[float] = []
    fallbacks = 0
    truncations = 0
    with tempfile.TemporaryDirectory(prefix="cora-vaeg-performance-") as directory:
        engine = CoraEngine(
            RunStore(f"sqlite:///{Path(directory, 'performance.db').as_posix()}"),
            provider=MockProvider(),
            pass_model=PASS_MODEL,
            settings=Settings(vaeg_mode="shadow"),
        )
        try:
            for _ in range(repeats):
                for fixture in fixtures:
                    response = engine.run(AgentRunRequest(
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
                        },
                    ), persist=False)
                    vaeg = (response.execution_plan or {}).get("vaeg") or {}
                    if "planner_duration_ms" in vaeg:
                        durations.append(float(vaeg["planner_duration_ms"]))
                    fallbacks += int(bool(vaeg.get("fallback_used", False)))
                    truncations += int(bool(vaeg.get("truncated", False)))
        finally:
            engine.store.engine.dispose()
    return {
        "evidence_type": "measured_local",
        "sample_count": len(durations),
        "fixture_count": len(fixtures),
        "repeats": repeats,
        "p50_ms": _percentile(durations, 0.5),
        "p95_ms": _percentile(durations, 0.95),
        "maximum_ms": round(max(durations), 4),
        "fallback_count": fallbacks,
        "truncation_count": truncations,
        "gate_ms": 25.0,
        "gate_passed": _percentile(durations, 0.95) <= 25.0,
        "limitations": [
            "Local wall-clock measurement; not a production latency guarantee.",
            "Provider latency is excluded; only planner duration is sampled.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.repeats <= 1_000:
        raise SystemExit("repeats must be between 1 and 1000")
    print(json.dumps(measure(args.repeats), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()