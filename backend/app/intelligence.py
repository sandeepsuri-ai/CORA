from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from threading import Lock
from typing import TYPE_CHECKING, Any, Callable, Protocol, Sequence

from .cache.models import SemanticCacheHit, SemanticCacheScope

if TYPE_CHECKING:
    from .plugins.registry import PluginRegistration


class PassProbabilityModel(Protocol):
    version: str

    def predict(
        self, complexity: str, tier: str, task_type: str, risk_level: str,
        quality_threshold: float = 0.8, historical_success_rate: float = 0.8,
    ) -> float: ...


class PriorPassProbabilityModel:
    def __init__(self, priors: dict[str, dict[str, float]], version: str) -> None:
        self.priors = priors
        self.version = version

    def predict(
        self, complexity: str, tier: str, task_type: str, risk_level: str,
        quality_threshold: float = 0.8, historical_success_rate: float = 0.8,
    ) -> float:
        band = complexity if complexity in self.priors else "medium"
        configured = (float(self.priors[band][tier]) + historical_success_rate) / 2
        quality_penalty = 1 - max(0.0, quality_threshold - 0.8) * 0.75
        risk_multiplier = {"low": 1.0, "medium": 0.9, "high": 0.75}.get(risk_level, 0.85)
        return max(0.01, min(0.99, configured * quality_penalty * risk_multiplier))


class HistoricalPassProbabilityModel:
    def __init__(
        self,
        prior: PassProbabilityModel,
        outcome_loader: Callable[[str, str, str], tuple[int, int]],
        prior_strength: int = 8,
        minimum_samples: int = 20,
        outcome_cache_ttl_seconds: float = 5.0,
    ) -> None:
        self.prior = prior
        self.outcome_loader = outcome_loader
        self.prior_strength = prior_strength
        self.minimum_samples = minimum_samples
        self.outcome_cache_ttl_seconds = outcome_cache_ttl_seconds
        self._outcome_cache: dict[tuple[str, str, str], tuple[float, tuple[int, int]]] = {}
        self._outcome_cache_lock = Lock()
        self.version = f"{prior.version}+history-v1"

    def _outcomes(self, task_type: str, risk_level: str, tier: str) -> tuple[int, int]:
        key = (task_type, risk_level, tier)
        now = time.monotonic()
        with self._outcome_cache_lock:
            cached = self._outcome_cache.get(key)
            if cached is not None and now - cached[0] < self.outcome_cache_ttl_seconds:
                return cached[1]
            outcomes = self.outcome_loader(task_type, risk_level, tier)
            self._outcome_cache[key] = (now, outcomes)
            return outcomes

    def predict(
        self, complexity: str, tier: str, task_type: str, risk_level: str,
        quality_threshold: float = 0.8, historical_success_rate: float = 0.8,
    ) -> float:
        prior = self.prior.predict(
            complexity, tier, task_type, risk_level,
            quality_threshold, historical_success_rate,
        )
        successes, total = self._outcomes(task_type, risk_level, tier)
        if total < self.minimum_samples:
            return prior
        return (prior * self.prior_strength + successes) / (self.prior_strength + total)


@dataclass(frozen=True)
class PassProbabilityRoutingContext:
    complexity: str
    task_type: str
    risk_level: str
    quality_threshold: float = 0.8


@dataclass(frozen=True)
class PassProbabilityCandidate:
    tier: str
    historical_success_rate: float = 0.8


@dataclass(frozen=True)
class PassProbabilityDecision:
    candidate: PassProbabilityCandidate
    pass_probability: float


class PassProbabilityRouterAdapter:
    plugin_kind = "model_router"
    plugin_version = "1.0.0"
    capabilities = ("pass_probability", "score_only", "stable_candidate_order")

    def __init__(self, model: PassProbabilityModel, plugin_id: str) -> None:
        self.model = model
        self.plugin_id = plugin_id

    def rank(
        self,
        context: PassProbabilityRoutingContext,
        candidates: Sequence[PassProbabilityCandidate],
    ) -> tuple[PassProbabilityDecision, ...]:
        return tuple(
            PassProbabilityDecision(
                candidate=candidate,
                pass_probability=self.model.predict(
                    context.complexity,
                    candidate.tier,
                    context.task_type,
                    context.risk_level,
                    context.quality_threshold,
                    candidate.historical_success_rate,
                ),
            )
            for candidate in candidates
        )


def builtin_intelligence_plugin_registrations(
    historical_model: HistoricalPassProbabilityModel | None = None,
) -> tuple[PluginRegistration, ...]:
    from .configuration import load_routing_config
    from .plugins.manifest import PluginImplementation, PluginKind, PluginManifest
    from .plugins.registry import PluginRegistration

    routing_config = load_routing_config()
    models: list[tuple[str, PassProbabilityModel]] = [
        (
            "builtin-prior-pass-probability",
            PriorPassProbabilityModel(
                routing_config["pass_priors"], routing_config["version"]
            ),
        )
    ]
    if historical_model is not None:
        models.append(("builtin-historical-pass-probability", historical_model))
    registrations = []
    for plugin_id, model in models:
        plugin = PassProbabilityRouterAdapter(model, plugin_id)
        registrations.append(
            PluginRegistration(
                manifest=PluginManifest(
                    plugin_id=plugin.plugin_id,
                    kind=PluginKind.MODEL_ROUTER,
                    version=plugin.plugin_version,
                    implementation=PluginImplementation.BUILTIN,
                    capabilities=plugin.capabilities,
                    data_egress=False,
                ),
                plugin=plugin,
            )
        )
    return tuple(sorted(registrations, key=lambda item: item.manifest.plugin_id))


@dataclass(frozen=True)
class CalibrationSample:
    predicted: float
    passed: bool


def expected_calibration_error(samples: list[CalibrationSample], bins: int = 10) -> float:
    if not samples:
        return 0.0
    error = 0.0
    for index in range(bins):
        lower = index / bins
        upper = (index + 1) / bins
        bucket = [sample for sample in samples if lower <= sample.predicted <= upper and (index == bins - 1 or sample.predicted < upper)]
        if not bucket:
            continue
        confidence = sum(sample.predicted for sample in bucket) / len(bucket)
        accuracy = sum(sample.passed for sample in bucket) / len(bucket)
        error += len(bucket) / len(samples) * abs(confidence - accuracy)
    return round(error, 6)


@dataclass
class SemanticEntry:
    key_hash: str
    signature: frozenset[str]
    source_run_id: str
    response: dict[str, Any]
    confidence: float


class HashedSemanticCache:
    _IGNORABLE_TOKENS = {"kindly", "please", "thanks"}

    def __init__(self, similarity_threshold: float = 0.95) -> None:
        self.similarity_threshold = similarity_threshold
        self._entries: dict[str, list[SemanticEntry]] = {}
        self._owners: dict[str, tuple[str, str]] = {}

    @staticmethod
    def _signature(text: str) -> frozenset[str]:
        tokens = {
            token.lower()
            for token in text.split()
            if token.strip() and token.lower() not in HashedSemanticCache._IGNORABLE_TOKENS
        }
        return frozenset(hashlib.sha256(token.encode("utf-8")).hexdigest()[:16] for token in tokens)

    @staticmethod
    def _similarity(left: frozenset[str], right: frozenset[str]) -> float:
        union = left | right
        return len(left & right) / len(union) if union else 1.0

    def lookup(
        self,
        scope: SemanticCacheScope | str,
        text: str,
        *,
        minimum_confidence: float = 0.0,
    ) -> SemanticCacheHit | None:
        namespace = scope.namespace_hash if isinstance(scope, SemanticCacheScope) else scope
        signature = self._signature(text)
        best: tuple[SemanticEntry, float] | None = None
        for entry in self._entries.get(namespace, []):
            if entry.confidence < minimum_confidence:
                continue
            score = self._similarity(signature, entry.signature)
            if (
                score >= self.similarity_threshold
                and signature == entry.signature
                and (best is None or score > best[1])
            ):
                best = (entry, score)
        if best is None:
            return None
        return SemanticCacheHit(
            key_hash=best[0].key_hash,
            source_run_id=best[0].source_run_id,
            response=best[0].response,
            similarity=best[1],
            confidence=best[0].confidence,
        )

    def put(
        self,
        scope: SemanticCacheScope | str,
        text: str,
        source_run_id: str,
        response: dict[str, Any],
        *,
        confidence: float = 1.0,
    ) -> None:
        namespace = scope.namespace_hash if isinstance(scope, SemanticCacheScope) else scope
        signature = self._signature(text)
        key_hash = hashlib.sha256(
            f"{namespace}\0{'|'.join(sorted(signature))}".encode("utf-8")
        ).hexdigest()
        if isinstance(scope, SemanticCacheScope):
            self._owners[namespace] = (scope.tenant_id, scope.project_id)
        self._entries.setdefault(namespace, []).append(
            SemanticEntry(key_hash, signature, source_run_id, response, confidence)
        )

    def record_hit(self, hit: SemanticCacheHit) -> None:
        return None

    def invalidate(self, tenant_id: str, project_id: str, reason: str) -> int:
        keys = [
            key
            for key, owner in self._owners.items()
            if owner == (tenant_id, project_id)
        ]
        count = sum(len(self._entries.pop(key, [])) for key in keys)
        for key in keys:
            self._owners.pop(key, None)
        return count
