from __future__ import annotations

from ..optimization_models import CompressionLevel, CompressionPlan, CompressionResult, ContentBundle, RestoredContent, RestoreRequest
from ..schemas import TaskProfile
from .base import OptimizerPluginMetadata, bundle_token_source, bundle_tokens, compression_ratio


class ConversationOptimizer(OptimizerPluginMetadata):
    optimizer_id = "builtin-conversation"
    version = "1.0"
    capabilities = ("conversation", "exact_deduplication", "prefix_preservation")

    async def analyze(self, content: ContentBundle, task_profile: TaskProfile) -> CompressionPlan:
        del task_profile
        eligible = len(content.segments) >= 4 and any(segment.role for segment in content.segments)
        return CompressionPlan(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy="conversation_exact_dedup" if eligible else "none",
            level=CompressionLevel.CONSERVATIVE if eligible else CompressionLevel.NONE,
            eligible=eligible, eligible_segment_ids=[segment.segment_id for segment in content.segments] if eligible else [],
            estimated_information_risk=0, reversible=False,
            required_invariants=["role_order", "frozen_prefix", "latest_user_turn"],
            reasons=["Conversation history supports protected exact deduplication."] if eligible else ["No eligible conversation history detected."],
            skip_reason=None if eligible else "not_conversation",
        )

    async def compress(self, content: ContentBundle, plan: CompressionPlan) -> CompressionResult:
        seen: set[tuple[str | None, str]] = set()
        segments = []
        latest_user = max((index for index, item in enumerate(content.segments) if item.role == "user"), default=-1)
        for index, segment in enumerate(content.segments):
            protected = segment.cache_frozen or segment.role in {"system", "developer"} or index == latest_user
            key = (segment.role, segment.content)
            if protected or key not in seen:
                segments.append(segment)
                seen.add(key)
        optimized = content.model_copy(update={"segments": segments}, deep=True)
        original_tokens = bundle_tokens(content)
        optimized_tokens = bundle_tokens(optimized)
        return CompressionResult(
            optimizer_id=self.optimizer_id, optimizer_version=self.version, strategy=plan.strategy,
            level=plan.level, optimized=optimized, original_tokens=original_tokens,
            optimized_tokens=optimized_tokens, tokens_saved=max(0, original_tokens - optimized_tokens),
            compression_ratio=compression_ratio(original_tokens, optimized_tokens), estimated_information_risk=0,
            reversible=False, references_preserved=True, duration_ms=0, token_metric_source=bundle_token_source(content),
            changed=len(segments) < len(content.segments),
            invariants_checked=["role_order", "frozen_prefix", "latest_user_turn"],
        )

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(found=False, missing_reference_ids=request.reference_ids)
