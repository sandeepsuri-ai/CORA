from __future__ import annotations

from ..optimization_models import CompressionLevel, CompressionPlan, CompressionResult, ContentBundle, RestoredContent, RestoreRequest
from ..schemas import TaskProfile
from .noop import NoOpOptimizer


class CodeOptimizer(NoOpOptimizer):
    optimizer_id = "builtin-code"
    version = "1.0"
    capabilities = ("byte_identity", "code_preservation", "line_reference_preservation")

    async def analyze(self, content: ContentBundle, task_profile: TaskProfile) -> CompressionPlan:
        del task_profile
        return CompressionPlan(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy="code_bypass", level=CompressionLevel.NONE, eligible=False,
            estimated_information_risk=0.02, reversible=False,
            required_invariants=["byte_identity", "line_references"],
            reasons=["Source code is byte-preserved in the hackathon MVP."],
            skip_reason="code_preservation",
        )

    async def compress(self, content: ContentBundle, plan: CompressionPlan) -> CompressionResult:
        result = await super().compress(content, plan)
        return result.model_copy(update={
            "optimizer_id": self.optimizer_id,
            "optimizer_version": self.version,
            "strategy": "code_bypass",
            "invariants_checked": ["byte_identity", "line_references"],
        })

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(found=False, missing_reference_ids=request.reference_ids)
