from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence


MODEL_VERSION = "experimental-routing-calibration-v1"
EVIDENCE_TYPE = "simulated_demo"
DEFAULT_FALLBACK_STRATEGY = "cora"
ROUTE_STRATEGY_MAP = {
    "cora_original": "cora",
    "large_original": "large_only",
}


@dataclass(frozen=True)
class RoutingFeatures:
    task_type: str
    risk_level: str


@dataclass(frozen=True)
class RoutingSuggestion:
    strategy: str
    success_probability: float
    model_version: str
    evidence_type: str
    lookup_key: str


@dataclass(frozen=True)
class HardConstraints:
    allowed_strategies: frozenset[str]
    fallback_strategy: str = DEFAULT_FALLBACK_STRATEGY
    prohibited_strategies: frozenset[str] = frozenset()
    minimum_success_probability: float = 0.0
    kill_switch_active: bool = False

    def __post_init__(self) -> None:
        if self.fallback_strategy not in self.allowed_strategies:
            raise ValueError("fallback_strategy must be allowed")
        if self.fallback_strategy in self.prohibited_strategies:
            raise ValueError("fallback_strategy cannot be prohibited")
        if not 0.0 <= self.minimum_success_probability <= 1.0:
            raise ValueError("minimum_success_probability must be between 0 and 1")


@dataclass(frozen=True)
class RoutingDecision:
    strategy: str
    suggested_strategy: str
    success_probability: float
    accepted: bool
    reason: str
    fallback_used: bool
    model_version: str
    evidence_type: str


@dataclass(frozen=True)
class CanaryAllocation:
    strategy: str
    canary: bool
    bucket: int
    allocation_basis_points: int
    reason: str


@dataclass(frozen=True)
class KillSwitchDecision:
    strategy: str
    kill_switch_active: bool
    reason: str


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value, separators=(",", ":"), sort_keys=True, ensure_ascii=True
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def assign_fixture_splits(
    fixture_ids: Iterable[str], split_seed: str
) -> dict[str, list[str]]:
    ranked = sorted(
        set(fixture_ids),
        key=lambda fixture_id: (
            hashlib.sha256(f"{split_seed}:{fixture_id}".encode("utf-8")).hexdigest(),
            fixture_id,
        ),
    )
    if len(ranked) < 5:
        raise ValueError("at least five fixtures are required for fixed splits")
    train_count = round(len(ranked) * 0.6)
    validation_count = round(len(ranked) * 0.2)
    return {
        "train": sorted(ranked[:train_count]),
        "validation": sorted(ranked[train_count : train_count + validation_count]),
        "holdout": sorted(ranked[train_count + validation_count :]),
    }


def build_observations(
    benchmark: Mapping[str, Any], evidence: Mapping[str, Any]
) -> list[dict[str, Any]]:
    if evidence.get("evidence_type") != EVIDENCE_TYPE:
        raise ValueError("routing evidence must be labeled simulated_demo")
    fixtures = {fixture["id"]: fixture for fixture in benchmark.get("fixtures", [])}
    observations: list[dict[str, Any]] = []
    for item in evidence.get("items", []):
        strategy = ROUTE_STRATEGY_MAP.get(str(item.get("strategy")))
        if strategy is None:
            continue
        fixture_id = str(item["fixture_id"])
        fixture = fixtures.get(fixture_id)
        if fixture is None:
            raise ValueError(f"evidence fixture is missing from benchmark: {fixture_id}")
        observations.append(
            {
                "fixture_id": fixture_id,
                "task_type": str(fixture["task_type"]),
                "risk_level": str(fixture["risk_level"]),
                "strategy": strategy,
                "passed": bool(item["passed"]),
                "estimated_cost_usd": float(item["estimated_cost_usd"]),
            }
        )
    observations.sort(key=lambda row: (row["fixture_id"], row["strategy"]))
    expected_pairs = {
        (fixture_id, strategy)
        for fixture_id in {row["fixture_id"] for row in observations}
        for strategy in sorted(set(ROUTE_STRATEGY_MAP.values()))
    }
    actual_pairs = {(row["fixture_id"], row["strategy"]) for row in observations}
    if (
        not observations
        or actual_pairs != expected_pairs
        or len(observations) != len(expected_pairs)
    ):
        raise ValueError("frozen evidence must contain one paired observation per strategy")
    return observations


def _calibration_rows(observations: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str], list[Mapping[str, Any]]] = {}
    for observation in observations:
        key = (
            str(observation["task_type"]),
            str(observation["risk_level"]),
            str(observation["strategy"]),
        )
        grouped.setdefault(key, []).append(observation)
    rows = []
    for (task_type, risk_level, strategy), group in sorted(grouped.items()):
        successes = sum(bool(item["passed"]) for item in group)
        rows.append(
            {
                "key": f"{task_type}|{risk_level}|{strategy}",
                "task_type": task_type,
                "risk_level": risk_level,
                "strategy": strategy,
                "successes": successes,
                "total": len(group),
                "probability": round((successes + 1) / (len(group) + 2), 6),
            }
        )
    return rows


def _strategy_priors(observations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    priors: dict[str, Any] = {}
    for strategy in sorted({str(row["strategy"]) for row in observations}):
        group = [row for row in observations if row["strategy"] == strategy]
        successes = sum(bool(item["passed"]) for item in group)
        priors[strategy] = {
            "successes": successes,
            "total": len(group),
            "probability": round((successes + 1) / (len(group) + 2), 6),
            "mean_estimated_cost_usd": round(
                sum(float(item["estimated_cost_usd"]) for item in group) / len(group),
                9,
            ),
        }
    return priors


def predict_probability(
    model: Mapping[str, Any], features: RoutingFeatures, strategy: str
) -> tuple[float, str]:
    key = f"{features.task_type}|{features.risk_level}|{strategy}"
    row = next(
        (entry for entry in model["calibration_table"] if entry["key"] == key),
        None,
    )
    if row is not None:
        return float(row["probability"]), key
    prior = model["strategy_priors"].get(strategy)
    if prior is not None:
        return float(prior["probability"]), f"strategy_prior|{strategy}"
    return 0.0, "unsupported_strategy"


def evaluate(
    suggestion: RoutingSuggestion, constraints: HardConstraints
) -> RoutingDecision:
    reason = "accepted"
    if constraints.kill_switch_active:
        reason = "kill_switch_active"
    elif suggestion.strategy not in constraints.allowed_strategies:
        reason = "strategy_not_allowed"
    elif suggestion.strategy in constraints.prohibited_strategies:
        reason = "strategy_prohibited"
    elif suggestion.success_probability < constraints.minimum_success_probability:
        reason = "below_minimum_success_probability"
    accepted = reason == "accepted"
    strategy = suggestion.strategy if accepted else constraints.fallback_strategy
    return RoutingDecision(
        strategy=strategy,
        suggested_strategy=suggestion.strategy,
        success_probability=suggestion.success_probability,
        accepted=accepted,
        reason=reason,
        fallback_used=not accepted,
        model_version=suggestion.model_version,
        evidence_type=suggestion.evidence_type,
    )


def suggest(
    model: Mapping[str, Any],
    features: RoutingFeatures,
    candidates: Sequence[str],
    constraints: HardConstraints,
) -> RoutingDecision:
    supported = set(model["strategy_priors"])
    ranked = []
    for strategy in sorted(set(candidates) & supported):
        probability, lookup_key = predict_probability(model, features, strategy)
        mean_cost = float(
            model["strategy_priors"][strategy]["mean_estimated_cost_usd"]
        )
        ranked.append((strategy, probability, mean_cost, lookup_key))
    if not ranked:
        raw = RoutingSuggestion(
            strategy=constraints.fallback_strategy,
            success_probability=0.0,
            model_version=str(model["model_version"]),
            evidence_type=str(model["evidence_type"]),
            lookup_key="deterministic_default_fallback",
        )
    else:
        strategy, probability, _, lookup_key = sorted(
            ranked, key=lambda item: (-item[1], item[2], item[0])
        )[0]
        raw = RoutingSuggestion(
            strategy=strategy,
            success_probability=probability,
            model_version=str(model["model_version"]),
            evidence_type=str(model["evidence_type"]),
            lookup_key=lookup_key,
        )
    return evaluate(raw, constraints)


def expected_calibration_error(
    predictions: Sequence[tuple[float, bool]], bins: int = 10
) -> float:
    if not predictions:
        return 0.0
    error = 0.0
    for index in range(bins):
        lower = index / bins
        upper = (index + 1) / bins
        bucket = [
            item
            for item in predictions
            if lower <= item[0] <= upper and (index == bins - 1 or item[0] < upper)
        ]
        if bucket:
            confidence = sum(item[0] for item in bucket) / len(bucket)
            accuracy = sum(item[1] for item in bucket) / len(bucket)
            error += len(bucket) / len(predictions) * abs(confidence - accuracy)
    return round(error, 6)


def evaluate_observations(
    model: Mapping[str, Any], observations: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    predictions = []
    for observation in observations:
        features = RoutingFeatures(
            task_type=str(observation["task_type"]),
            risk_level=str(observation["risk_level"]),
        )
        probability, _ = predict_probability(
            model, features, str(observation["strategy"])
        )
        predictions.append((probability, bool(observation["passed"])))
    return {
        "observation_count": len(predictions),
        "success_rate": round(sum(item[1] for item in predictions) / len(predictions), 6),
        "ece": expected_calibration_error(predictions),
        "brier_score": round(
            sum((probability - float(passed)) ** 2 for probability, passed in predictions)
            / len(predictions),
            6,
        ),
    }


def compare_with_deterministic_baseline(
    model: Mapping[str, Any],
    observations: Sequence[Mapping[str, Any]],
    baseline_strategy: str = "large_only",
) -> dict[str, Any]:
    by_fixture: dict[str, list[Mapping[str, Any]]] = {}
    for observation in observations:
        by_fixture.setdefault(str(observation["fixture_id"]), []).append(observation)

    learned_predictions: list[tuple[float, bool]] = []
    baseline_predictions: list[tuple[float, bool]] = []
    learned_cost = 0.0
    baseline_cost = 0.0
    selected_counts: dict[str, int] = {}
    for fixture_id in sorted(by_fixture):
        choices = by_fixture[fixture_id]
        features = RoutingFeatures(
            task_type=str(choices[0]["task_type"]),
            risk_level=str(choices[0]["risk_level"]),
        )
        ranked = []
        for choice in choices:
            strategy = str(choice["strategy"])
            probability, _ = predict_probability(model, features, strategy)
            ranked.append(
                (
                    choice,
                    probability,
                    float(model["strategy_priors"][strategy]["mean_estimated_cost_usd"]),
                )
            )
        learned_choice, learned_probability, _ = sorted(
            ranked,
            key=lambda item: (-item[1], item[2], str(item[0]["strategy"])),
        )[0]
        baseline_choice = next(
            choice for choice in choices if choice["strategy"] == baseline_strategy
        )
        baseline_probability, _ = predict_probability(
            model, features, baseline_strategy
        )
        learned_predictions.append(
            (learned_probability, bool(learned_choice["passed"]))
        )
        baseline_predictions.append(
            (baseline_probability, bool(baseline_choice["passed"]))
        )
        learned_cost += float(learned_choice["estimated_cost_usd"])
        baseline_cost += float(baseline_choice["estimated_cost_usd"])
        selected_strategy = str(learned_choice["strategy"])
        selected_counts[selected_strategy] = selected_counts.get(selected_strategy, 0) + 1

    def summarize(
        predictions: Sequence[tuple[float, bool]], total_cost: float
    ) -> dict[str, Any]:
        return {
            "fixture_count": len(predictions),
            "success_rate": round(
                sum(passed for _, passed in predictions) / len(predictions), 6
            ),
            "ece": expected_calibration_error(predictions),
            "mean_estimated_cost_usd": round(total_cost / len(predictions), 9),
        }

    learned = summarize(learned_predictions, learned_cost)
    baseline = summarize(baseline_predictions, baseline_cost)
    learned["selected_strategy_counts"] = dict(sorted(selected_counts.items()))
    return {
        "baseline_strategy": baseline_strategy,
        "learned_policy": learned,
        "deterministic_baseline": baseline,
        "delta": {
            "success_rate": round(
                learned["success_rate"] - baseline["success_rate"], 6
            ),
            "ece": round(learned["ece"] - baseline["ece"], 6),
            "mean_estimated_cost_usd": round(
                learned["mean_estimated_cost_usd"]
                - baseline["mean_estimated_cost_usd"],
                9,
            ),
        },
    }


def allocate_canary(
    assignment_key: str,
    candidate_strategy: str,
    fallback_strategy: str = DEFAULT_FALLBACK_STRATEGY,
    allocation_percent: float = 0.0,
    salt: str = MODEL_VERSION,
    kill_switch_active: bool = False,
) -> CanaryAllocation:
    if not 0.0 <= allocation_percent <= 100.0:
        raise ValueError("allocation_percent must be between 0 and 100")
    basis_points = round(allocation_percent * 100)
    bucket = int(
        hashlib.sha256(f"{salt}:{assignment_key}".encode("utf-8")).hexdigest()[:8],
        16,
    ) % 10_000
    canary = not kill_switch_active and bucket < basis_points
    reason = "canary" if canary else "kill_switch_active" if kill_switch_active else "fallback"
    return CanaryAllocation(
        strategy=candidate_strategy if canary else fallback_strategy,
        canary=canary,
        bucket=bucket,
        allocation_basis_points=basis_points,
        reason=reason,
    )


def kill_switch_decision(
    candidate_strategy: str,
    active: bool,
    fallback_strategy: str = DEFAULT_FALLBACK_STRATEGY,
    reason: str = "operator_controlled",
) -> KillSwitchDecision:
    return KillSwitchDecision(
        strategy=fallback_strategy if active else candidate_strategy,
        kill_switch_active=active,
        reason=reason if active else "inactive",
    )


def build_model(
    observations: Sequence[Mapping[str, Any]],
    split_seed: str,
) -> dict[str, Any]:
    splits = assign_fixture_splits(
        (str(row["fixture_id"]) for row in observations), split_seed
    )
    split_sets = {name: set(fixture_ids) for name, fixture_ids in splits.items()}
    split_rows = {
        name: [row for row in observations if row["fixture_id"] in fixture_ids]
        for name, fixture_ids in split_sets.items()
    }
    train_rows = split_rows["train"]
    model: dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "evidence_type": EVIDENCE_TYPE,
        "status": "experimental",
        "production_router": False,
        "feature_schema": {
            "task_type": {"type": "categorical", "required": True},
            "risk_level": {"type": "categorical", "required": True},
            "candidate_strategy": {
                "type": "categorical",
                "values": sorted({str(row["strategy"]) for row in observations}),
            },
        },
        "method": {
            "type": "empirical_calibration_table",
            "smoothing": "laplace_alpha_1_beta_1",
            "external_ml_dependency": False,
        },
        "split_protocol": {
            "seed": split_seed,
            "assignment": "sha256_seeded_fixture_rank",
            "target_proportions": {
                "train": 0.6,
                "validation": 0.2,
                "holdout": 0.2,
            },
        },
        "calibration_table": _calibration_rows(train_rows),
        "strategy_priors": _strategy_priors(train_rows),
        "splits": {
            name: {
                "fixture_ids": fixture_ids,
                "fixture_count": len(fixture_ids),
                "observation_count": len(split_rows[name]),
                "sha256": canonical_sha256(fixture_ids),
            }
            for name, fixture_ids in splits.items()
        },
    }
    model["metrics"] = {
        name: {
            "candidate_calibration": evaluate_observations(model, split_rows[name]),
            "baseline_comparison": compare_with_deterministic_baseline(
                model, split_rows[name]
            ),
        }
        for name in ("validation", "holdout")
    }
    return model