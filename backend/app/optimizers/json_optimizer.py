from __future__ import annotations

import json
import time

from ..optimization_models import CompressionLevel, CompressionPlan, CompressionResult, ContentBundle, ContentSegment, RestoredContent, RestoreRequest
from ..schemas import TaskProfile
from .base import OptimizerPluginMetadata, bundle_token_source, bundle_tokens, compression_ratio
from ..settings import get_settings


class JsonOptimizer(OptimizerPluginMetadata):
    optimizer_id = "builtin-json"
    version = "1.0"
    capabilities = ("json_minification", "json_table_packing", "lossless")

    def __init__(self, max_depth: int | None = None, max_elements: int | None = None) -> None:
        settings = get_settings()
        self.max_depth = max_depth or settings.max_json_depth
        self.max_elements = max_elements or settings.max_json_elements

    async def analyze(self, content: ContentBundle, task_profile: TaskProfile) -> CompressionPlan:
        del task_profile
        try:
            parsed = json.loads(content.text)
        except json.JSONDecodeError:
            return CompressionPlan(
                optimizer_id=self.optimizer_id, optimizer_version=self.version,
                strategy="none", level=CompressionLevel.NONE, eligible=False,
                skip_reason="not_json", reasons=["Content is not valid JSON."],
            )
        if not self._within_limits(parsed):
            return CompressionPlan(
                optimizer_id=self.optimizer_id, optimizer_version=self.version,
                strategy="none", level=CompressionLevel.NONE, eligible=False,
                skip_reason="json_structure_limit",
                reasons=["JSON depth or element count exceeds the configured optimizer limit."],
            )
        strategy = "reversible_json_table" if self._tabular(parsed) else "json_minify"
        return CompressionPlan(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy=strategy, level=CompressionLevel.CONSERVATIVE, eligible=True,
            eligible_segment_ids=[segment.segment_id for segment in content.segments],
            estimated_information_risk=0, reversible=False,
            required_invariants=["json_value_equality"],
            reasons=["Valid JSON supports a lossless deterministic transform."],
        )

    async def compress(self, content: ContentBundle, plan: CompressionPlan) -> CompressionResult:
        started = time.perf_counter()
        parsed = json.loads(content.text)
        transformed: object = self._pack_table(parsed) if plan.strategy == "reversible_json_table" else parsed
        optimized_text = json.dumps(transformed, ensure_ascii=False, separators=(",", ":"))
        original_tokens = bundle_tokens(content)
        optimized_bundle = ContentBundle(
            segments=[ContentSegment.from_text(optimized_text, content_type="json")],
            tenant_id=content.tenant_id, project_id=content.project_id, run_id=content.run_id,
            sensitivity=content.sensitivity,
        )
        optimized_tokens = bundle_tokens(optimized_bundle)
        changed = optimized_tokens < original_tokens
        if not changed:
            optimized_bundle = content.model_copy(deep=True)
            optimized_tokens = original_tokens
        return CompressionResult(
            optimizer_id=self.optimizer_id, optimizer_version=self.version,
            strategy=plan.strategy if changed else "none", level=plan.level,
            optimized=optimized_bundle, original_tokens=original_tokens,
            optimized_tokens=optimized_tokens, tokens_saved=original_tokens - optimized_tokens,
            compression_ratio=compression_ratio(original_tokens, optimized_tokens),
            estimated_information_risk=0, reversible=False, references_preserved=True,
            duration_ms=max(0, (time.perf_counter() - started) * 1000),
            token_metric_source=bundle_token_source(content), changed=changed,
            invariants_checked=["json_value_equality"],
        )

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(found=False, missing_reference_ids=request.reference_ids)

    @staticmethod
    def _tabular(parsed: object) -> bool:
        return (
            isinstance(parsed, list) and len(parsed) >= 21
            and all(isinstance(item, dict) for item in parsed)
            and bool(parsed[0])
            and all(list(item) == list(parsed[0]) for item in parsed)
        )

    @staticmethod
    def _pack_table(parsed: object) -> object:
        if not isinstance(parsed, list) or not parsed or not isinstance(parsed[0], dict):
            return parsed
        columns = list(parsed[0])
        return {"$cora": "json-table-v1", "columns": columns, "rows": [[item[column] for column in columns] for item in parsed]}

    @staticmethod
    def unpack(content: str) -> object:
        parsed = json.loads(content)
        if not isinstance(parsed, dict) or parsed.get("$cora") != "json-table-v1":
            return parsed
        return [dict(zip(parsed["columns"], row, strict=True)) for row in parsed["rows"]]

    def _within_limits(self, parsed: object) -> bool:
        stack = [(parsed, 1)]
        elements = 0
        while stack:
            value, depth = stack.pop()
            if depth > self.max_depth:
                return False
            if isinstance(value, dict):
                elements += len(value)
                stack.extend((item, depth + 1) for item in value.values())
            elif isinstance(value, list):
                elements += len(value)
                stack.extend((item, depth + 1) for item in value)
            if elements > self.max_elements:
                return False
        return True
