from __future__ import annotations

from ..optimization_models import (
    CompressionLevel,
    CompressionPlan,
    CompressionResult,
    ContentBundle,
    RestoredContent,
    RestoreRequest,
)
from ..schemas import TaskProfile
from ..tokenization import measure_tokens
from .base import OptimizerPluginMetadata


def _estimated_tokens(content: ContentBundle) -> int:
    text = content.text
    return measure_tokens(text).tokens


class NoOpOptimizer(OptimizerPluginMetadata):
    optimizer_id = "builtin-noop"
    version = "1.0"
    capabilities = ("byte_identity", "no_op")

    async def analyze(
        self,
        content: ContentBundle,
        task_profile: TaskProfile,
    ) -> CompressionPlan:
        del task_profile
        return CompressionPlan(
            optimizer_id=self.optimizer_id,
            optimizer_version=self.version,
            strategy="none",
            level=CompressionLevel.NONE,
            eligible=True,
            eligible_segment_ids=[segment.segment_id for segment in content.segments],
            reversible=False,
            required_invariants=["byte_identity"],
            reasons=["No-op optimization preserves the original context."],
        )

    async def compress(
        self,
        content: ContentBundle,
        plan: CompressionPlan,
    ) -> CompressionResult:
        tokens = _estimated_tokens(content)
        return CompressionResult(
            optimizer_id=self.optimizer_id,
            optimizer_version=self.version,
            strategy=plan.strategy,
            level=CompressionLevel.NONE,
            optimized=content.model_copy(deep=True),
            original_tokens=tokens,
            optimized_tokens=tokens,
            tokens_saved=0,
            compression_ratio=0,
            estimated_information_risk=0,
            reversible=False,
            references_preserved=True,
            duration_ms=0,
            token_metric_source=measure_tokens(content.text).source,
            changed=False,
            invariants_checked=["byte_identity"],
        )

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(
            found=False,
            missing_reference_ids=request.reference_ids,
        )
