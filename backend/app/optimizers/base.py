from __future__ import annotations

from typing import Protocol

from ..optimization_models import (
    CompressionPlan,
    CompressionResult,
    ContentBundle,
    RestoredContent,
    RestoreRequest,
)
from ..schemas import TaskProfile
from ..tokenization import measure_tokens


def bundle_tokens(content: ContentBundle) -> int:
    return measure_tokens(content.text).tokens


def bundle_token_source(content: ContentBundle) -> str:
    return measure_tokens(content.text).source


def compression_ratio(original_tokens: int, optimized_tokens: int) -> float:
    if original_tokens <= 0:
        return 0
    return max(0, min(1, (original_tokens - optimized_tokens) / original_tokens))


class OptimizerPluginMetadata:
    plugin_kind = "context_optimizer"
    plugin_version = "1.0.0"
    capabilities: tuple[str, ...] = ()


class OptimizerProvider(Protocol):
    optimizer_id: str
    version: str
    plugin_kind: str
    plugin_version: str
    capabilities: tuple[str, ...]

    async def analyze(
        self,
        content: ContentBundle,
        task_profile: TaskProfile,
    ) -> CompressionPlan: ...

    async def compress(
        self,
        content: ContentBundle,
        plan: CompressionPlan,
    ) -> CompressionResult: ...

    async def restore(self, request: RestoreRequest) -> RestoredContent: ...
