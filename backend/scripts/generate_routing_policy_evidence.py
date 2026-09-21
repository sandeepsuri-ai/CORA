from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from app.routing_model import (
    DEFAULT_FALLBACK_STRATEGY,
    EVIDENCE_TYPE,
    build_model,
    build_observations,
    canonical_sha256,
)


BACKEND_ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_PATH = BACKEND_ROOT / "data" / "benchmarks" / "cora-context-v1.json"
OUTCOME_PATH = (
    BACKEND_ROOT / "data" / "evidence" / "cora-context-evaluation-v1.json"
)
OUTPUT_PATH = (
    BACKEND_ROOT / "data" / "evidence" / "experimental-routing-calibration-v1.json"
)
SPLIT_SEED = "cora-wave2-routing-20260918"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_evidence() -> dict[str, Any]:
    benchmark = _load(BENCHMARK_PATH)
    outcomes = _load(OUTCOME_PATH)
    observations = build_observations(benchmark, outcomes)
    artifact = build_model(observations, SPLIT_SEED)
    artifact.update(
        {
            "artifact_kind": "experimental_learned_routing_evidence",
            "generated_at": benchmark["frozen_at"],
            "dataset": {
                "benchmark_id": benchmark["dataset_id"],
                "benchmark_version": benchmark["version"],
                "outcome_evidence_type": outcomes["evidence_type"],
                "observation_count": len(observations),
                "unique_fixture_count": len(
                    {row["fixture_id"] for row in observations}
                ),
                "source_sha256": {
                    "benchmark": _sha256(BENCHMARK_PATH),
                    "outcomes": _sha256(OUTCOME_PATH),
                },
                "observations_sha256": canonical_sha256(observations),
            },
            "deployment": {
                "experimental": True,
                "default_fallback_strategy": DEFAULT_FALLBACK_STRATEGY,
                "default_canary_allocation_percent": 0,
                "suggested_initial_canary_allocation_percent": 5,
                "canary_assignment": "sha256_salted_basis_points",
                "kill_switch": {
                    "operator_controlled": True,
                    "fallback_strategy": DEFAULT_FALLBACK_STRATEGY,
                    "overrides_suggestions": True,
                },
            },
            "limitations": [
                "Experimental offline calibration table; it is not a trained production router.",
                "All outcomes are deterministic mock results labeled simulated demo data.",
                "The corpus has 16 fixtures and does not estimate live-provider behavior.",
                "Paired route outcomes are derived only from original-context benchmark arms.",
                "Sparse feature groups fall back to strategy-level Laplace-smoothed priors.",
                "Holdout results are descriptive and too small for production promotion.",
                "VS Code Copilot host-model usage is excluded from all cost evidence.",
            ],
            "reproduction_command": (
                "cd backend && python -m scripts.generate_routing_policy_evidence --check"
            ),
        }
    )
    artifact["artifact_sha256"] = canonical_sha256(artifact)
    if artifact["evidence_type"] != EVIDENCE_TYPE:
        raise ValueError("generated evidence must remain simulated_demo")
    return artifact


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(build_evidence(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT_PATH.exists() or OUTPUT_PATH.read_text(encoding="utf-8") != rendered:
            raise SystemExit("Routing evidence artifact is stale; regenerate without --check.")
        return
    OUTPUT_PATH.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    main()