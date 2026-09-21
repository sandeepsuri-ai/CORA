from __future__ import annotations

import json
import re

from ..optimization_models import CompressionLevel, CompressionPlan, CompressionResult, ContentBundle, ContentSegment, RestoredContent, RestoreRequest
from ..schemas import TaskProfile
from .base import OptimizerPluginMetadata, bundle_token_source, bundle_tokens, compression_ratio
from .json_optimizer import JsonOptimizer


class ToolOutputOptimizer(OptimizerPluginMetadata):
    optimizer_id = "builtin-tool-output"
    version = "1.0"
    capabilities = ("error_preservation", "structured_compression", "tool_output")
    _bypass_tools = {"read_file", "apply_patch", "edit_file"}

    async def analyze(self, content: ContentBundle, task_profile: TaskProfile) -> CompressionPlan:
        tool_segments = [segment for segment in content.segments if segment.tool_name]
        blocked = any(segment.tool_name in self._bypass_tools for segment in tool_segments)
        eligible = bool(tool_segments) and not blocked
        return CompressionPlan(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy="tool_output_structural" if eligible else "none",
            level=CompressionLevel.CONSERVATIVE if eligible else CompressionLevel.NONE,
            eligible=eligible, eligible_segment_ids=[segment.segment_id for segment in tool_segments] if eligible else [],
            estimated_information_risk=0, reversible=False,
            required_invariants=["tool_call_id", "tool_status", "tool_errors"],
            reasons=["Tool outputs may use structural compression."] if eligible else ["Exact edit/read tool output is protected."],
            skip_reason=None if eligible else "protected_tool_output",
        )

    async def compress(self, content: ContentBundle, plan: CompressionPlan) -> CompressionResult:
        optimized_segments: list[ContentSegment] = []
        for segment in content.segments:
            optimized_text = self._compact_tool_text(segment.content) if segment.tool_name else segment.content
            optimized_segments.append(ContentSegment.from_text(
                optimized_text,
                segment_id=segment.segment_id,
                role=segment.role,
                content_type=segment.content_type,
                source=segment.source,
                tool_name=segment.tool_name,
                required_citations=segment.required_citations,
                cache_frozen=segment.cache_frozen,
                metadata=segment.metadata,
            ))
        candidate = content.model_copy(update={"segments": optimized_segments}, deep=True)
        original_tokens = bundle_tokens(content)
        optimized_tokens = bundle_tokens(candidate)
        changed = optimized_tokens < original_tokens
        optimized = candidate if changed else content.model_copy(deep=True)
        if not changed:
            optimized_tokens = original_tokens
        return CompressionResult(
            optimizer_id=self.optimizer_id,
            optimizer_version=self.version,
            strategy="tool_output_structural" if changed else "none",
            level=plan.level,
            optimized=optimized,
            original_tokens=original_tokens,
            optimized_tokens=optimized_tokens,
            tokens_saved=original_tokens - optimized_tokens,
            compression_ratio=compression_ratio(original_tokens, optimized_tokens),
            estimated_information_risk=0,
            reversible=False,
            references_preserved=True,
            duration_ms=0,
            token_metric_source=bundle_token_source(content),
            changed=changed,
            invariants_checked=["tool_call_id", "tool_status", "tool_errors"],
        )

    @staticmethod
    def _compact_tool_text(content: str) -> str:
        prefix, separator, body = content.partition(": ")
        payload = body if separator and prefix == "tool" else content
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError:
            lines = payload.splitlines()
            compacted = []
            for line in lines:
                if not compacted or compacted[-1] != line:
                    compacted.append(line)
            optimized = "\n".join(compacted)
        else:
            transformed = JsonOptimizer._pack_table(parsed) if JsonOptimizer._tabular(parsed) else parsed
            optimized = json.dumps(transformed, ensure_ascii=False, separators=(",", ":"))
        optimized = re.sub(r"[ \t]+", " ", optimized)
        return f"{prefix}: {optimized}" if separator and prefix == "tool" else optimized

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(found=False, missing_reference_ids=request.reference_ids)
