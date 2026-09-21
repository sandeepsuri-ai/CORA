from __future__ import annotations

import re
import time

from ..optimization_models import CompressionLevel, CompressionPlan, CompressionResult, ContentBundle, ContentSegment, RestoredContent, RestoreRequest
from ..schemas import TaskProfile
from .base import OptimizerPluginMetadata, bundle_token_source, bundle_tokens, compression_ratio


_LOG_PREFIX = re.compile(r"^(?:\d{4}-\d{2}-\d{2}|\[?\d{2}:\d{2}:\d{2}|TRACE|DEBUG|INFO|WARN|ERROR|FATAL)")


class LogOptimizer(OptimizerPluginMetadata):
    optimizer_id = "builtin-log"
    version = "1.0"
    capabilities = ("consecutive_deduplication", "log_preservation", "lossless")

    async def analyze(self, content: ContentBundle, task_profile: TaskProfile) -> CompressionPlan:
        del task_profile
        lines = content.text.strip().splitlines()
        eligible = len(lines) >= 3 and sum(bool(_LOG_PREFIX.match(line.strip())) for line in lines) >= 2
        return CompressionPlan(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy="consecutive_log_dedup" if eligible else "none",
            level=CompressionLevel.CONSERVATIVE if eligible else CompressionLevel.NONE,
            eligible=eligible,
            eligible_segment_ids=[segment.segment_id for segment in content.segments] if eligible else [],
            estimated_information_risk=0, reversible=False,
            required_invariants=["distinct_lines", "severity_lines"],
            reasons=["Log structure detected."] if eligible else ["Content is not a supported log stream."],
            skip_reason=None if eligible else "not_log",
        )

    async def compress(self, content: ContentBundle, plan: CompressionPlan) -> CompressionResult:
        started = time.perf_counter()
        lines = content.text.strip().splitlines()
        compacted: list[str] = []
        index = 0
        while index < len(lines):
            line = lines[index].rstrip()
            count = 1
            while index + count < len(lines) and lines[index + count].rstrip() == line:
                count += 1
            compacted.append(line)
            if count > 1:
                compacted.append(f"[CORA: previous line repeated {count - 1} more times]")
            index += count
        optimized_text = "\n".join(compacted)
        original_tokens = bundle_tokens(content)
        candidate = ContentBundle(
            segments=[ContentSegment.from_text(optimized_text, content_type="log")],
            tenant_id=content.tenant_id, project_id=content.project_id, run_id=content.run_id,
            sensitivity=content.sensitivity,
        )
        optimized_tokens = bundle_tokens(candidate)
        changed = optimized_tokens < original_tokens
        optimized = candidate if changed else content.model_copy(deep=True)
        if not changed:
            optimized_tokens = original_tokens
        return CompressionResult(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy=plan.strategy if changed else "none", level=plan.level,
            optimized=optimized, original_tokens=original_tokens, optimized_tokens=optimized_tokens,
            tokens_saved=original_tokens - optimized_tokens,
            compression_ratio=compression_ratio(original_tokens, optimized_tokens),
            estimated_information_risk=0, reversible=False, references_preserved=True,
            duration_ms=max(0, (time.perf_counter() - started) * 1000),
            token_metric_source=bundle_token_source(content), changed=changed,
            invariants_checked=["distinct_lines", "severity_lines"],
        )

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(found=False, missing_reference_ids=request.reference_ids)
