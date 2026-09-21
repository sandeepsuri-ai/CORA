from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from app.adapters import semantic_router_profiler as adapter_module
from app.adapters.semantic_router_profiler import (
    SemanticRouterProfile,
    SemanticRouterTaskProfiler,
    semantic_router_profiler_manifest,
)
from app.engine import profile_request
from app.plugins import (
    PluginImplementation,
    PluginKind,
    PluginStatus,
    TaskProfiler,
)
from app.schemas import AgentRunRequest, RunConstraints, TaskProfile, TaskType


class RecordingRouteLayer:
    def __init__(self, choice: object) -> None:
        self.choice = choice
        self.inputs: list[str] = []

    def __call__(self, text: str) -> object:
        self.inputs.append(text)
        return self.choice


def test_disabled_by_default_does_not_import_or_call_optional_package(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported: list[str] = []

    def unexpected_import(name: str) -> object:
        imported.append(name)
        raise AssertionError("disabled adapter must not import optional packages")

    monkeypatch.setattr(adapter_module, "import_module", unexpected_import)
    profiler = SemanticRouterTaskProfiler()
    request = AgentRunRequest(prompt="Classify this support ticket")

    assert profiler.profile(request) == profile_request(request)
    assert imported == []
    assert profiler.manifest().status is PluginStatus.DISABLED


def test_missing_optional_package_falls_back_to_base_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing_package(name: str) -> object:
        assert name == "semantic_router"
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(adapter_module, "import_module", missing_package)
    profiler = SemanticRouterTaskProfiler(enabled=True)
    request = AgentRunRequest(prompt="Summarize this context", context="evidence")

    assert profiler.profile(request) == profile_request(request)
    assert profiler.manifest().status is PluginStatus.DEGRADED
    assert profiler.manifest().data_egress is False


def test_known_route_above_threshold_adds_advisory_features_with_bounded_input() -> None:
    route_layer = RecordingRouteLayer(
        SimpleNamespace(name="support", similarity_score=0.91)
    )
    profiler = SemanticRouterTaskProfiler(
        enabled=True,
        route_layer=route_layer,
        confidence_threshold=0.80,
        max_input_chars=12,
    )

    result = profiler.profile(
        AgentRunRequest(prompt="Classify this long support request", context="private context")
    )

    assert isinstance(result, SemanticRouterProfile)
    assert result.route == "support"
    assert result.confidence == pytest.approx(0.91)
    assert result.features == {
        "semantic_route": "support",
        "semantic_route_confidence": pytest.approx(0.91),
    }
    assert route_layer.inputs == ["Classify thi"]


@pytest.mark.parametrize(
    "choice",
    [
        SimpleNamespace(name="support", similarity_score=0.79),
        SimpleNamespace(name=None, similarity_score=None),
        {"route": "unknown", "confidence": 0.99},
    ],
)
def test_low_confidence_and_unknown_routes_return_base_profile(choice: object) -> None:
    request = AgentRunRequest(prompt="Review this ad policy claim")
    result = SemanticRouterTaskProfiler(
        enabled=True,
        route_layer=RecordingRouteLayer(choice),
        confidence_threshold=0.80,
    ).profile(request)

    assert type(result) is TaskProfile
    assert result == profile_request(request)


@pytest.mark.parametrize("behavior", ["timeout", "error"])
def test_timeout_and_errors_fall_back_without_weakening_profile(behavior: str) -> None:
    def failing_layer(text: str) -> object:
        if behavior == "timeout":
            time.sleep(0.05)
            return {"route": "unsafe", "confidence": 1.0}
        raise RuntimeError("route layer failed")

    constraints = RunConstraints(
        quality_threshold=0.97,
        max_cost_usd=0.01,
        max_latency_ms=500,
        allowed_tiers=["large"],
        allowed_providers=["private-provider"],
    )
    request = AgentRunRequest(
        prompt="Review this ad policy claim",
        task_type=TaskType.POLICY_AD_REVIEW,
        constraints=constraints,
    )
    expected = profile_request(request)
    result = SemanticRouterTaskProfiler(
        enabled=True,
        route_layer=failing_layer,
        timeout_seconds=0.01,
    ).profile(request)

    assert result == expected
    assert result.risk_level == "high"
    assert result.quality_threshold == 0.97
    assert result.max_cost_usd == 0.01
    assert result.max_latency_ms == 500
    assert result.allowed_tiers == ["large"]
    assert result.allowed_providers == ["private-provider"]


def test_enrichment_preserves_every_base_profile_field() -> None:
    request = AgentRunRequest(
        prompt="Review this ad policy claim",
        context="ground truth",
        constraints=RunConstraints(
            quality_threshold=0.96,
            allowed_tiers=["medium", "large"],
            allowed_providers=["local"],
            requires_tools=True,
        ),
    )
    base = profile_request(request)
    result = SemanticRouterTaskProfiler(
        enabled=True,
        route_layer=RecordingRouteLayer({"name": "policy", "score": 0.95}),
    ).profile(request)

    assert isinstance(result, SemanticRouterProfile)
    for field_name in TaskProfile.model_fields:
        assert getattr(result, field_name) == getattr(base, field_name)


def test_adapter_is_profiler_only_and_manifest_is_local_offline() -> None:
    profiler = SemanticRouterTaskProfiler(
        enabled=True,
        route_layer=RecordingRouteLayer("support"),
    )
    manifest = profiler.manifest()
    default_manifest = semantic_router_profiler_manifest()

    assert isinstance(profiler, TaskProfiler)
    assert not hasattr(profiler, "generate")
    assert not hasattr(profiler, "execute")
    assert manifest.kind is PluginKind.TASK_PROFILER
    assert manifest.implementation is PluginImplementation.ADAPTER
    assert manifest.status is PluginStatus.READY
    assert manifest.data_egress is False
    assert "local_offline" in manifest.capabilities
    assert default_manifest.enabled is False
    assert default_manifest.status is PluginStatus.DISABLED