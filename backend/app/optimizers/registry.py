from __future__ import annotations

from typing import TYPE_CHECKING

from .base import OptimizerProvider
from .code_optimizer import CodeOptimizer
from .conversation_optimizer import ConversationOptimizer
from .json_optimizer import JsonOptimizer
from .log_optimizer import LogOptimizer
from .noop import NoOpOptimizer
from .plain_text_optimizer import PlainTextOptimizer
from .rag_optimizer import RagOptimizer
from .tool_output_optimizer import ToolOutputOptimizer
from ..optimization_models import ContentBundle
from ..settings import Settings, get_settings

if TYPE_CHECKING:
    from ..intelligence import HistoricalPassProbabilityModel
    from ..plugins.registry import PluginRegistration
    from ..reference_store import LocalReferenceStore


class OptimizerRegistry:
    def __init__(self, settings: Settings | None = None) -> None:
        settings = settings or get_settings()
        self.providers: list[OptimizerProvider] = [
            ToolOutputOptimizer(),
            RagOptimizer(),
            ConversationOptimizer(),
            JsonOptimizer(settings.max_json_depth, settings.max_json_elements),
            LogOptimizer(),
            CodeOptimizer(),
            PlainTextOptimizer(),
        ]

    def candidates(self, content: ContentBundle) -> list[OptimizerProvider]:
        if any(segment.tool_name for segment in content.segments):
            return [self.providers[0]]
        if any(segment.content_type == "rag" for segment in content.segments):
            return [self.providers[1]]
        if any(segment.role for segment in content.segments):
            return [self.providers[2]]
        return self.providers[3:]


def builtin_optimizer_plugin_registrations(
    settings: Settings | None = None,
) -> tuple[PluginRegistration, ...]:
    from ..plugins.manifest import PluginImplementation, PluginKind, PluginManifest
    from ..plugins.registry import PluginRegistration

    providers = (NoOpOptimizer(), *OptimizerRegistry(settings).providers)
    return tuple(
        PluginRegistration(
            manifest=PluginManifest(
                plugin_id=provider.optimizer_id,
                kind=PluginKind.CONTEXT_OPTIMIZER,
                version=provider.plugin_version,
                implementation=PluginImplementation.BUILTIN,
                capabilities=provider.capabilities,
                data_egress=False,
            ),
            plugin=provider,
        )
        for provider in sorted(providers, key=lambda item: item.optimizer_id)
    )


def builtin_plugin_registrations(
    settings: Settings | None = None,
    *,
    reference_store: LocalReferenceStore | None = None,
    historical_pass_model: HistoricalPassProbabilityModel | None = None,
) -> tuple[PluginRegistration, ...]:
    from ..intelligence import builtin_intelligence_plugin_registrations
    from ..reference_store import builtin_reference_store_plugin_registration
    from ..verification import builtin_verifier_plugin_registration

    registrations = (
        *builtin_optimizer_plugin_registrations(settings),
        builtin_verifier_plugin_registration(),
        builtin_reference_store_plugin_registration(reference_store),
        *builtin_intelligence_plugin_registrations(historical_pass_model),
    )
    return tuple(
        sorted(
            registrations,
            key=lambda item: (item.manifest.kind.value, item.manifest.plugin_id),
        )
    )
