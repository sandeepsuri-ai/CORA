from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

from app.configuration import REPOSITORY_ROOT, load_benchmark_dataset
from app.database import RunStore
from app.engine import CoraEngine, MockProvider, PASS_MODEL
from app.optimization_benchmark import run_superset_benchmark


DATASET_ID = "cora-superset-v1"
ARTIFACT_VERSION = "1.1.0"
GENERATOR_VERSION = "wave2.2"
OUTPUT_PATH = (
    REPOSITORY_ROOT / "data" / "evidence" / "cora-superset-evaluation-v1.json"
)
CURATED_SCENARIOS = (
    ("redundant_json", "sup-eval-redundant-json"),
    ("redundant_log", "sup-eval-redundant-log"),
    ("redundant_rag", "sup-eval-redundant-rag"),
    ("redundant_conversation", "sup-eval-redundant-conversation"),
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _stable_sha256(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _curated_scenario_evidence(result: dict[str, Any]) -> list[dict[str, Any]]:
    items = {
        (item["strategy"], item["fixture_id"]): item
        for item in result["items"]
    }
    scenarios = []
    for scenario_id, fixture_id in CURATED_SCENARIOS:
        original = items[("large_original", fixture_id)]
        compressed = items[("large_compressed", fixture_id)]
        full = items[("full_cora", fixture_id)]
        scenarios.append({
            "scenario_id": scenario_id,
            "fixture_id": fixture_id,
            "optimizer_id": compressed["optimization"]["optimizer_id"],
            "optimizer_version": compressed["optimization"]["optimizer_version"],
            "optimization_method": compressed["optimization"]["method"],
            "optimization_changed": compressed["optimization"]["changed"],
            "original_context_tokens": compressed["optimization"][
                "original_context_tokens"
            ],
            "optimized_context_tokens": compressed["optimization"][
                "optimized_context_tokens"
            ],
            "context_token_delta": (
                compressed["optimization"]["optimized_context_tokens"]
                - compressed["optimization"]["original_context_tokens"]
            ),
            "original_provider_input_tokens": original["input_tokens"],
            "compressed_provider_input_tokens": compressed["input_tokens"],
            "provider_input_token_delta": (
                compressed["input_tokens"] - original["input_tokens"]
            ),
            "large_original_cost_usd": original["estimated_cost_usd"],
            "large_compressed_cost_usd": compressed["estimated_cost_usd"],
            "full_cora_cost_usd": full["estimated_cost_usd"],
            "compression_cost_delta_usd": round(
                compressed["estimated_cost_usd"] - original["estimated_cost_usd"],
                8,
            ),
            "full_cora_cost_delta_usd": round(
                full["estimated_cost_usd"] - original["estimated_cost_usd"],
                8,
            ),
            "large_original_quality": original["quality_score"],
            "large_compressed_quality": compressed["quality_score"],
            "full_cora_quality": full["quality_score"],
            "compression_quality_delta": round(
                compressed["quality_score"] - original["quality_score"], 4
            ),
            "large_original_verified": original["passed"],
            "large_compressed_verified": compressed["passed"],
            "full_cora_verified": full["passed"],
            "quality_guard": full["quality_guard"],
            "metric_provenance": "simulated_demo",
        })
    return scenarios


def build_evidence() -> dict[str, Any]:
    dataset_path = (
        REPOSITORY_ROOT / "data" / "benchmarks" / f"{DATASET_ID}.json"
    )
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    dataset = load_benchmark_dataset(DATASET_ID)
    fixtures = [
        fixture for fixture in dataset.fixtures if fixture.split == "evaluation"
    ]
    fixture_ids = [fixture.id for fixture in fixtures]
    case_tags_by_fixture = {
        fixture["id"]: set(fixture["case_tags"])
        for fixture in raw["fixtures"]
        if fixture["id"] in fixture_ids
    }
    with tempfile.TemporaryDirectory(prefix="cora-superset-evidence-") as directory:
        store = RunStore(f"sqlite:///{Path(directory, 'evidence.db').as_posix()}")

        def engine_factory() -> CoraEngine:
            return CoraEngine(store, provider=MockProvider(), pass_model=PASS_MODEL)

        try:
            result = run_superset_benchmark(
                engine_factory(),
                fixtures,
                case_tags_by_fixture=case_tags_by_fixture,
                engine_factory=engine_factory,
            )
        finally:
            store.engine.dispose()
    config_paths = {
        "dataset": dataset_path,
        "evaluators": REPOSITORY_ROOT / "config" / "evaluators.json",
        "models": REPOSITORY_ROOT / "config" / "models.json",
        "routing": REPOSITORY_ROOT / "config" / "routing.json",
    }
    optimizer_versions = sorted({
        (
            item["optimization"]["optimizer_id"],
            item["optimization"]["optimizer_version"],
        )
        for item in result["items"]
        if "optimization" in item
    })
    return {
        "artifact_id": "cora-superset-evaluation-v1",
        "artifact_version": ARTIFACT_VERSION,
        "evidence_type": "simulated_demo",
        "metric_provenance": "simulated_demo",
        "dataset": {
            "id": dataset.dataset_id,
            "version": dataset.version,
            "frozen_at": dataset.frozen_at,
            "split": "evaluation",
            "fixture_count": len(fixtures),
            "dataset_seed": raw["dataset_seed"],
            "split_seed": raw["split_seed"],
            "split_assignment": raw["split_assignment"],
            "evaluation_fixture_ids_sha256": _stable_sha256(fixture_ids),
        },
        "metadata_versions": {
            "generator": GENERATOR_VERSION,
            "optimizer_plugins": [
                {"optimizer_id": optimizer_id, "version": version}
                for optimizer_id, version in optimizer_versions
            ],
        },
        "configuration_sha256": {
            name: _sha256(path) for name, path in sorted(config_paths.items())
        },
        "results": result["results"],
        "items": result["items"],
        "metrics": result["metrics"],
        "quality_guard": result["metrics"]["quality_guard"],
        "arm_manifest": result["arm_manifest"],
        "loss_cases": result["metrics"]["loss_cases"],
        "unfavorable_cases": result["unfavorable_cases"],
        "curated_scenario_evidence": _curated_scenario_evidence(result),
        "limitations": [
            "All token, cost, latency, and quality values are simulated demo data.",
            "Confidence intervals quantify frozen-fixture sampling uncertainty only.",
            "Raw savings remain visible when the quality-regression gate suppresses a claim.",
            "Quality-guard candidate and fallback attempts are both included in totals.",
        ],
        "reproduction_command": (
            "cd backend && python -m scripts.generate_superset_benchmark_evidence --check"
        ),
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(build_evidence(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT_PATH.exists() or OUTPUT_PATH.read_text(encoding="utf-8") != rendered:
            raise SystemExit(
                "Superset benchmark evidence is stale; regenerate without --check."
            )
        return
    OUTPUT_PATH.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    main()