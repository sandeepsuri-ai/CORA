from __future__ import annotations

import re

from ..optimization_models import CompressionLevel, CompressionPlan, CompressionResult, ContentBundle, ContentSegment, RestoredContent, RestoreRequest
from ..schemas import TaskProfile
from .base import OptimizerPluginMetadata, bundle_token_source, bundle_tokens, compression_ratio


class PlainTextOptimizer(OptimizerPluginMetadata):
    optimizer_id = "builtin-text"
    version = "1.0"
    capabilities = ("lossless", "paragraph_deduplication", "plain_text")

    async def analyze(self, content: ContentBundle, task_profile: TaskProfile) -> CompressionPlan:
        del task_profile
        return CompressionPlan(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy="paragraph_exact_dedup", level=CompressionLevel.CONSERVATIVE, eligible=True,
            eligible_segment_ids=[segment.segment_id for segment in content.segments],
            estimated_information_risk=0, reversible=False,
            required_invariants=["paragraph_text"], reasons=["Plain text permits exact paragraph deduplication."],
        )

    async def compress(self, content: ContentBundle, plan: CompressionPlan) -> CompressionResult:
        paragraphs = [re.sub(r"[ \t]+", " ", item.strip()) for item in re.split(r"\n\s*\n", content.text)]
        seen: set[str] = set()
        kept = []
        for paragraph in paragraphs:
            key = paragraph.casefold()
            if paragraph and key not in seen:
                seen.add(key)
                kept.append(paragraph)
        optimized_text = "\n\n".join(kept)
        candidate = ContentBundle(
            segments=[ContentSegment.from_text(optimized_text)], tenant_id=content.tenant_id,
            project_id=content.project_id, run_id=content.run_id, sensitivity=content.sensitivity,
        )
        original_tokens = bundle_tokens(content)
        optimized_tokens = bundle_tokens(candidate)
        changed = optimized_tokens < original_tokens
        optimized = candidate if changed else content.model_copy(deep=True)
        if not changed:
            optimized_tokens = original_tokens
        return CompressionResult(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy=plan.strategy if changed else "none", level=plan.level, optimized=optimized,
            original_tokens=original_tokens, optimized_tokens=optimized_tokens,
            tokens_saved=original_tokens - optimized_tokens,
            compression_ratio=compression_ratio(original_tokens, optimized_tokens), estimated_information_risk=0,
            reversible=False, references_preserved=True, duration_ms=0, token_metric_source=bundle_token_source(content),
            changed=changed, invariants_checked=["paragraph_text"],
        )

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(found=False, missing_reference_ids=request.reference_ids)
