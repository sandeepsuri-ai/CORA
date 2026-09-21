from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from importlib import import_module
from queue import Empty, Queue
from threading import Thread
from typing import Any

from pydantic import Field

from ..plugins import (
    PluginImplementation,
    PluginKind,
    PluginManifest,
    PluginStatus,
)
from ..schemas import AgentRunRequest, TaskProfile


SEMANTIC_ROUTER_PLUGIN_ID = "semantic-router-task-profiler"
SEMANTIC_ROUTER_VERSION = "1.0.0"
SEMANTIC_ROUTER_DEPENDENCY = "semantic-router"
_UNKNOWN_ROUTES = frozenset({"", "none", "null", "unknown"})

FeatureValue = str | float | bool
BaseProfiler = Callable[[AgentRunRequest], TaskProfile]
RouteLayerFactory = Callable[[Any], object]


class SemanticRouterProfile(TaskProfile):
    route: str
    confidence: float = Field(ge=0.0, le=1.0)
    features: dict[str, FeatureValue]


def semantic_router_profiler_manifest(
    *,
    enabled: bool = False,
    available: bool = True,
    reason: str | None = None,
) -> PluginManifest:
    if not enabled:
        status = PluginStatus.DISABLED
        reason = reason or "Semantic Router task profiling is disabled by default."
    elif not available:
        status = PluginStatus.DEGRADED
        reason = reason or "Optional dependency 'semantic-router' is not available."
    else:
        status = PluginStatus.READY
        reason = None

    return PluginManifest(
        plugin_id=SEMANTIC_ROUTER_PLUGIN_ID,
        kind=PluginKind.TASK_PROFILER,
        version=SEMANTIC_ROUTER_VERSION,
        implementation=PluginImplementation.ADAPTER,
        enabled=enabled,
        available=available,
        capabilities=(
            "bounded_input",
            "confidence_feature",
            "graceful_fallback",
            "local_offline",
            "semantic_route_feature",
        ),
        data_egress=False,
        optional_dependency=SEMANTIC_ROUTER_DEPENDENCY,
        status=status,
        reason=reason,
    )


class SemanticRouterTaskProfiler:
    plugin_id = SEMANTIC_ROUTER_PLUGIN_ID
    plugin_kind = PluginKind.TASK_PROFILER
    plugin_version = SEMANTIC_ROUTER_VERSION
    capabilities = semantic_router_profiler_manifest().capabilities

    def __init__(
        self,
        *,
        enabled: bool = False,
        route_layer: object | None = None,
        route_layer_factory: RouteLayerFactory | None = None,
        base_profiler: BaseProfiler | None = None,
        confidence_threshold: float = 0.70,
        max_input_chars: int = 8_000,
        timeout_seconds: float = 0.25,
    ) -> None:
        if not 0.0 <= confidence_threshold <= 1.0:
            raise ValueError("confidence_threshold must be between 0 and 1")
        if not 1 <= max_input_chars <= 60_000:
            raise ValueError("max_input_chars must be between 1 and 60,000")
        if not 0.0 < timeout_seconds <= 30.0:
            raise ValueError("timeout_seconds must be greater than 0 and at most 30")

        self.enabled = enabled
        self.confidence_threshold = confidence_threshold
        self.max_input_chars = max_input_chars
        self.timeout_seconds = timeout_seconds
        self._route_layer = route_layer
        self._route_layer_factory = route_layer_factory
        self._base_profiler = base_profiler or _base_profile
        self._dependency_checked = route_layer is not None
        self._dependency_available = route_layer is not None

    def profile(self, request: AgentRunRequest) -> TaskProfile:
        base_profile = self._base_profiler(request)
        if not self.enabled:
            return base_profile

        route_layer = self._get_route_layer()
        if route_layer is None:
            return base_profile

        routing_text = _routing_text(request, self.max_input_chars)
        try:
            choice = _call_with_timeout(
                route_layer,
                routing_text,
                timeout_seconds=self.timeout_seconds,
            )
            route, confidence = _route_and_confidence(choice)
        except Exception:
            return base_profile

        if (
            route is None
            or confidence is None
            or confidence < self.confidence_threshold
        ):
            return base_profile

        return SemanticRouterProfile(
            **base_profile.model_dump(),
            route=route,
            confidence=confidence,
            features={
                "semantic_route": route,
                "semantic_route_confidence": confidence,
            },
        )

    def manifest(self) -> PluginManifest:
        available = self._route_layer is not None
        reason = None
        if self.enabled and self._dependency_checked and not self._dependency_available:
            reason = "Optional dependency 'semantic-router' is not available."
        elif self.enabled and self._dependency_available and not available:
            reason = "A configured local route layer is required."
        return semantic_router_profiler_manifest(
            enabled=self.enabled,
            available=available,
            reason=reason,
        )

    def _get_route_layer(self) -> object | None:
        if self._route_layer is not None:
            return self._route_layer
        if self._dependency_checked:
            return None

        self._dependency_checked = True
        try:
            semantic_router_module = import_module("semantic_router")
        except ImportError:
            self._dependency_available = False
            return None

        self._dependency_available = True
        if self._route_layer_factory is None:
            return None
        try:
            self._route_layer = self._route_layer_factory(semantic_router_module)
        except Exception:
            return None
        return self._route_layer


def _base_profile(request: AgentRunRequest) -> TaskProfile:
    from ..engine import profile_request

    return profile_request(request)


def _routing_text(request: AgentRunRequest, max_input_chars: int) -> str:
    text = request.prompt
    if request.context:
        text = f"{text}\n\n{request.context}"
    return text[:max_input_chars]


def _call_with_timeout(
    route_layer: object,
    text: str,
    *,
    timeout_seconds: float,
) -> object:
    if not callable(route_layer):
        raise TypeError("route_layer must be callable")

    result_queue: Queue[tuple[bool, object]] = Queue(maxsize=1)

    def invoke() -> None:
        try:
            result_queue.put((True, route_layer(text)))
        except Exception as error:
            result_queue.put((False, error))

    worker = Thread(target=invoke, daemon=True)
    worker.start()
    worker.join(timeout_seconds)
    if worker.is_alive():
        raise TimeoutError("Semantic Router profiling timed out")

    try:
        succeeded, value = result_queue.get_nowait()
    except Empty as error:
        raise RuntimeError("Semantic Router returned no result") from error
    if not succeeded:
        raise RuntimeError("Semantic Router profiling failed") from value
    return value


def _route_and_confidence(choice: object) -> tuple[str | None, float | None]:
    if choice is None:
        return None, None
    if isinstance(choice, str):
        route = choice.strip()
        return (None, None) if route.casefold() in _UNKNOWN_ROUTES else (route, 1.0)

    if isinstance(choice, Mapping):
        route_value = choice.get("name", choice.get("route"))
        confidence_value = choice.get(
            "similarity_score",
            choice.get("confidence", choice.get("score")),
        )
    else:
        route_value = getattr(choice, "name", getattr(choice, "route", None))
        confidence_value = getattr(
            choice,
            "similarity_score",
            getattr(choice, "confidence", getattr(choice, "score", None)),
        )

    if route_value is None:
        return None, None
    route = str(route_value).strip()
    if route.casefold() in _UNKNOWN_ROUTES:
        return None, None
    if isinstance(confidence_value, bool):
        return None, None
    try:
        confidence = float(confidence_value)
    except (TypeError, ValueError):
        return None, None
    if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
        return None, None
    return route, confidence