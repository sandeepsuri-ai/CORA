from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from .schemas import BenchmarkDataset, ModelSpec


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def _load_json(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as source:
            value = json.load(source)
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Unable to load CORA configuration at {path}: {error}") from error
    if not isinstance(value, dict):
        raise RuntimeError(f"CORA configuration at {path} must contain a JSON object.")
    return value


@lru_cache
def load_models() -> list[ModelSpec]:
    path = Path(os.getenv("CORA_MODELS_CONFIG", REPOSITORY_ROOT / "config" / "models.json"))
    payload = _load_json(path)
    models = TypeAdapter(list[ModelSpec]).validate_python(payload.get("models", []))
    if {model.tier for model in models} != {"small", "medium", "large"}:
        raise RuntimeError("Model registry must define exactly the small, medium, and large tiers.")
    return models


@lru_cache
def load_routing_config() -> dict[str, Any]:
    path = Path(os.getenv("CORA_ROUTING_CONFIG", REPOSITORY_ROOT / "config" / "routing.json"))
    payload = _load_json(path)
    priors = payload.get("pass_priors", {})
    required = {"low", "medium", "high"}
    if set(priors) != required:
        raise RuntimeError("Routing configuration must define low, medium, and high pass priors.")
    return payload


@lru_cache
def load_evaluator_config() -> dict[str, Any]:
    path = Path(os.getenv("CORA_EVALUATORS_CONFIG", REPOSITORY_ROOT / "config" / "evaluators.json"))
    payload = _load_json(path)
    task_evaluators = payload.get("task_evaluators", {})
    if len(task_evaluators) != 8 or any(not evaluators for evaluators in task_evaluators.values()):
        raise RuntimeError("Evaluator configuration must define non-empty chains for all eight task types.")
    supported = {
        "non_empty", "json_schema", "allowed_labels", "required_fields",
        "business_rules", "length_compliance", "grounding", "exact_match",
        "safe_unit_test", "rubric",
        "numeric_consistency",
        "customer_policy",
        "citation_support",
    }
    unknown = {
        evaluator
        for evaluators in task_evaluators.values()
        for evaluator in evaluators
        if evaluator not in supported
    }
    if unknown:
        raise RuntimeError(f"Unsupported evaluators configured: {', '.join(sorted(unknown))}.")
    return payload


@lru_cache
def load_benchmark_dataset(dataset_id: str = "cora-v1") -> BenchmarkDataset:
    directory = Path(os.getenv("CORA_BENCHMARK_DIR", REPOSITORY_ROOT / "data" / "benchmarks"))
    dataset = BenchmarkDataset.model_validate(_load_json(directory / f"{dataset_id}.json"))
    if dataset.dataset_id != dataset_id:
        raise RuntimeError(f"Dataset ID mismatch: requested {dataset_id}, loaded {dataset.dataset_id}.")
    fixture_ids = [fixture.id for fixture in dataset.fixtures]
    if len(fixture_ids) != len(set(fixture_ids)):
        raise RuntimeError(f"Dataset {dataset_id} contains duplicate fixture IDs.")
    return dataset
