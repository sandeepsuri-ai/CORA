from __future__ import annotations

import re

from ..optimization_models import CompressionLevel, CompressionPlan, CompressionResult, ContentBundle, RestoredContent, RestoreRequest
from ..schemas import TaskProfile
from .base import OptimizerPluginMetadata, bundle_token_source, bundle_tokens, compression_ratio


class RagOptimizer(OptimizerPluginMetadata):
    optimizer_id = "builtin-rag"
    version = "1.0"
    capabilities = ("citation_preservation", "exact_deduplication", "rag")

    async def analyze(self, content: ContentBundle, task_profile: TaskProfile) -> CompressionPlan:
        del task_profile
        eligible = len(content.segments) > 1 and any(segment.content_type == "rag" for segment in content.segments)
        return CompressionPlan(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy="rag_exact_dedup" if eligible else "none",
            level=CompressionLevel.CONSERVATIVE if eligible else CompressionLevel.NONE,
            eligible=eligible, eligible_segment_ids=[segment.segment_id for segment in content.segments] if eligible else [],
            estimated_information_risk=0, reversible=False,
            required_invariants=["citation_ids", "source_boundaries"],
            reasons=["RAG segments support exact normalized deduplication."] if eligible else ["No multi-segment RAG bundle detected."],
            skip_reason=None if eligible else "not_rag",
        )

    async def compress(self, content: ContentBundle, plan: CompressionPlan) -> CompressionResult:
        seen: set[str] = set()
        segments = []
        for segment in content.segments:
            key = re.sub(r"\s+", " ", segment.content).strip().casefold()
            citation_key = tuple(segment.required_citations)
            compound = repr((key, citation_key))
            if compound not in seen:
                seen.add(compound)
                segments.append(segment)
        optimized = content.model_copy(update={"segments": segments}, deep=True)
        original_tokens = bundle_tokens(content)
        optimized_tokens = bundle_tokens(optimized)
        return CompressionResult(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy=plan.strategy, level=plan.level, optimized=optimized,
            original_tokens=original_tokens, optimized_tokens=optimized_tokens,
            tokens_saved=max(0, original_tokens - optimized_tokens),
            compression_ratio=compression_ratio(original_tokens, optimized_tokens),
            estimated_information_risk=0, reversible=False, references_preserved=True,
            duration_ms=0, token_metric_source=bundle_token_source(content), changed=len(segments) < len(content.segments),
            invariants_checked=["citation_ids", "source_boundaries"],
        )

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(found=False, missing_reference_ids=request.reference_ids)
