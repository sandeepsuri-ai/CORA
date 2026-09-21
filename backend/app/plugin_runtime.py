from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import httpx

from .adapters import optional_dependency_available
from .adapters.litellm_provider import (
    CompletionCallable,
    LiteLLMProvider,
    litellm_manifest,
)
from .adapters.llmlingua import (
    CompressorFactory,
    LLMLinguaConfig,
    LLMLinguaOptimizer,
    llmlingua_plugin_registration,
)
from .adapters.semantic_router_profiler import (
    BaseProfiler,
    RouteLayerFactory,
    SemanticRouterTaskProfiler,
    semantic_router_profiler_manifest,
)
from .adapters.trulens_verifier import (
    EvaluatorCallable,
    EvaluatorFactory,
    TruLensEvaluator,
    TruLensVerifierAdapter,
    trulens_verifier_manifest,
)
from .plugins import (
    PluginReadiness,
    PluginRegistration,
    PluginRegistry,
    PluginStatus,
)
from .settings import Settings
from .telemetry import OtlpTelemetryExporter, otlp_exporter_manifest


AvailabilityCheck = Callable[[str], bool]


@dataclass(frozen=True)
class PluginRuntimeDependencies:
    llmlingua_compressor_factory: CompressorFactory | None = None
    litellm_completion: CompletionCallable | None = None
    trulens_evaluator: TruLensEvaluator | EvaluatorCallable | None = None
    trulens_evaluator_factory: EvaluatorFactory | None = None
    semantic_route_layer: object | None = None
    semantic_route_layer_factory: RouteLayerFactory | None = None
    semantic_base_profiler: BaseProfiler | None = None
    otlp_transport: httpx.AsyncBaseTransport | None = None


@dataclass(frozen=True)
class PluginRuntimeBundle:
    llmlingua: LLMLinguaOptimizer
    litellm: LiteLLMProvider
    trulens: TruLensVerifierAdapter
    semantic_router: SemanticRouterTaskProfiler
    otlp: OtlpTelemetryExporter
    registrations: tuple[PluginRegistration, ...]
    readiness: tuple[PluginReadiness, ...]
    registry: PluginRegistry
    installed_dependencies: tuple[tuple[str, bool], ...]


def build_plugin_runtime(
    settings: Settings,
    *,
    dependencies: PluginRuntimeDependencies | None = None,
    availability_check: AvailabilityCheck = optional_dependency_available,
) -> PluginRuntimeBundle:
    """Build configured B1-B5 hooks without importing optional dependencies."""
    dependencies = dependencies or PluginRuntimeDependencies()
    installed_dependencies = {
        dependency: availability_check(dependency)
        for dependency in ("litellm", "llmlingua", "semantic_router", "trulens")
    }

    llmlingua_registration = llmlingua_plugin_registration(
        LLMLinguaConfig(
            enabled=settings.llmlingua_enabled,
            timeout_seconds=settings.llmlingua_timeout_seconds,
            max_input_characters=settings.llmlingua_max_input_characters,
            target_rate=settings.llmlingua_target_rate,
            minimum_quality_retention=settings.llmlingua_minimum_quality_retention,
            max_information_risk=settings.llmlingua_max_information_risk,
        ),
        compressor_factory=dependencies.llmlingua_compressor_factory,
    )
    llmlingua = llmlingua_registration.plugin
    assert isinstance(llmlingua, LLMLinguaOptimizer)
    llmlingua_available = (
        dependencies.llmlingua_compressor_factory is not None
        or installed_dependencies["llmlingua"]
    )
    llmlingua.available = llmlingua_available
    llmlingua.unavailable_reason = (
        None
        if llmlingua_available
        else "Optional dependency 'llmlingua' is not available."
    )
    if settings.llmlingua_enabled:
        llmlingua_registration = PluginRegistration(
            manifest=llmlingua_registration.manifest.model_copy(
                update={
                    "available": llmlingua_available,
                    "status": (
                        PluginStatus.READY
                        if llmlingua_available
                        else PluginStatus.DEGRADED
                    ),
                    "reason": llmlingua.unavailable_reason,
                }
            ),
            plugin=llmlingua,
        )

    litellm = LiteLLMProvider(
        enabled=settings.litellm_enabled,
        completion=dependencies.litellm_completion,
        allowed_providers=settings.litellm_provider_allowlist(),
        api_base=settings.litellm_api_base,
        allowed_hosts=settings.litellm_host_allowlist(),
        timeout_s=settings.litellm_timeout_seconds,
    )
    litellm_available = (
        dependencies.litellm_completion is not None
        or installed_dependencies["litellm"]
    )
    litellm_registration = PluginRegistration(
        manifest=litellm_manifest(
            enabled=settings.litellm_enabled,
            dependency_available=litellm_available,
        ),
        plugin=litellm,
    )

    trulens = TruLensVerifierAdapter(
        enabled=settings.trulens_enabled,
        evaluator=dependencies.trulens_evaluator,
        evaluator_factory=dependencies.trulens_evaluator_factory,
        timeout_seconds=settings.trulens_timeout_seconds,
    )
    trulens_dependency_available = installed_dependencies["trulens"]
    trulens_available = dependencies.trulens_evaluator is not None or (
        dependencies.trulens_evaluator_factory is not None
        and trulens_dependency_available
    )
    trulens_manifest = trulens_verifier_manifest(
        enabled=settings.trulens_enabled,
        dependency_available=trulens_available,
    )
    if (
        settings.trulens_enabled
        and trulens_dependency_available
        and not trulens_available
    ):
        trulens_manifest = trulens_manifest.model_copy(
            update={"reason": "A configured TruLens evaluator is required."}
        )
    trulens_registration = PluginRegistration(
        manifest=trulens_manifest,
        plugin=trulens,
    )

    semantic_router = SemanticRouterTaskProfiler(
        enabled=settings.semantic_router_enabled,
        route_layer=dependencies.semantic_route_layer,
        route_layer_factory=dependencies.semantic_route_layer_factory,
        base_profiler=dependencies.semantic_base_profiler,
        confidence_threshold=settings.semantic_router_confidence_threshold,
        max_input_chars=settings.semantic_router_max_input_characters,
        timeout_seconds=settings.semantic_router_timeout_seconds,
    )
    semantic_dependency_available = installed_dependencies["semantic_router"]
    semantic_available = dependencies.semantic_route_layer is not None or (
        dependencies.semantic_route_layer_factory is not None
        and semantic_dependency_available
    )
    semantic_manifest = semantic_router_profiler_manifest(
        enabled=settings.semantic_router_enabled,
        available=semantic_available,
    )
    if (
        settings.semantic_router_enabled
        and semantic_dependency_available
        and not semantic_available
    ):
        semantic_manifest = semantic_manifest.model_copy(
            update={"reason": "A configured local route layer is required."}
        )
    semantic_registration = PluginRegistration(
        manifest=semantic_manifest,
        plugin=semantic_router,
    )

    otlp = OtlpTelemetryExporter(
        settings.otlp_endpoint,
        enabled=settings.otlp_enabled,
        queue_capacity=settings.otlp_queue_capacity,
        batch_size=settings.otlp_batch_size,
        timeout_seconds=settings.otlp_timeout_seconds,
        allowed_hosts=settings.otlp_host_allowlist(),
        transport=dependencies.otlp_transport,
    )
    otlp_registration = PluginRegistration(
        manifest=otlp_exporter_manifest(
            enabled=settings.otlp_enabled,
            endpoint=settings.otlp_endpoint,
            allowed_hosts=settings.otlp_host_allowlist(),
        ),
        plugin=otlp,
    )

    registrations = tuple(
        sorted(
            (
                llmlingua_registration,
                litellm_registration,
                trulens_registration,
                semantic_registration,
                otlp_registration,
            ),
            key=lambda item: (item.manifest.kind.value, item.manifest.plugin_id),
        )
    )
    registry = PluginRegistry.with_defaults(registrations)
    readiness = tuple(
        PluginReadiness.from_manifest(registration.manifest)
        for registration in registrations
    )
    return PluginRuntimeBundle(
        llmlingua=llmlingua,
        litellm=litellm,
        trulens=trulens,
        semantic_router=semantic_router,
        otlp=otlp,
        registrations=registrations,
        readiness=readiness,
        registry=registry,
        installed_dependencies=tuple(sorted(installed_dependencies.items())),
    )


__all__ = [
    "AvailabilityCheck",
    "PluginRuntimeBundle",
    "PluginRuntimeDependencies",
    "build_plugin_runtime",
]