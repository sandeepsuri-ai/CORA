from __future__ import annotations

from importlib.util import find_spec

from ..plugins import PluginRegistration
from ..telemetry import OtlpTelemetryExporter, otlp_exporter_manifest
from .litellm_provider import LiteLLMProvider, litellm_manifest
from .llmlingua import LLMLinguaOptimizer, llmlingua_plugin_registration
from .semantic_router_profiler import (
    SemanticRouterTaskProfiler,
    semantic_router_profiler_manifest,
)
from .trulens_verifier import TruLensVerifierAdapter, trulens_verifier_manifest


def optional_plugin_registrations() -> tuple[PluginRegistration, ...]:
    """Return disabled adapter registrations without importing optional packages."""
    llmlingua = llmlingua_plugin_registration()
    registrations = (
        PluginRegistration(
            manifest=llmlingua.manifest.model_copy(
                update={"available": optional_dependency_available("llmlingua")}
            ),
            plugin=llmlingua.plugin,
        ),
        PluginRegistration(
            manifest=litellm_manifest(
                enabled=False,
                dependency_available=optional_dependency_available("litellm"),
            ),
            plugin=LiteLLMProvider(),
        ),
        PluginRegistration(
            manifest=trulens_verifier_manifest(
                enabled=False,
                dependency_available=optional_dependency_available("trulens"),
            ),
            plugin=TruLensVerifierAdapter(),
        ),
        PluginRegistration(
            manifest=semantic_router_profiler_manifest(
                enabled=False,
                available=optional_dependency_available("semantic_router"),
            ),
            plugin=SemanticRouterTaskProfiler(),
        ),
        PluginRegistration(
            manifest=otlp_exporter_manifest(enabled=False),
            plugin=OtlpTelemetryExporter(),
        ),
    )
    return tuple(
        sorted(
            registrations,
            key=lambda item: (item.manifest.kind.value, item.manifest.plugin_id),
        )
    )


def optional_dependency_available(module_name: str) -> bool:
    try:
        return find_spec(module_name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


__all__ = [
    "LLMLinguaOptimizer",
    "LiteLLMProvider",
    "OtlpTelemetryExporter",
    "SemanticRouterTaskProfiler",
    "TruLensVerifierAdapter",
    "optional_dependency_available",
    "optional_plugin_registrations",
]