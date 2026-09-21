from __future__ import annotations

import ast
import base64
import io
import json
import re
import time
from dataclasses import dataclass

from PIL import Image

from .reference_store import LocalReferenceStore, ReferenceStore
from .tokenization import measure_tokens


_CODE_MARKERS = ("def ", "class ", "function ", "import ", "#include", "public class ")
_LOG_PREFIX = re.compile(
    r"^(?:\d{4}-\d{2}-\d{2}|\[?\d{2}:\d{2}:\d{2}|TRACE|DEBUG|INFO|WARN|ERROR|FATAL)"
)
_VOLATILE_PATTERN = re.compile(
    r"(?:\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}|\b[0-9a-f]{8}-[0-9a-f-]{27,}\b|\b(?:request|trace|run)[_-]?id\b)",
    re.IGNORECASE,
)


def _estimated_tokens(value: str) -> int:
    return measure_tokens(value).tokens


@dataclass(frozen=True)
class ContextOptimization:
    compression_id: str | None
    optimized_content: str
    content_type: str
    method: str
    original_chars: int
    optimized_chars: int
    original_estimated_tokens: int
    optimized_estimated_tokens: int
    estimated_tokens_saved: int
    estimated_reduction_percent: float
    changed: bool
    reversible: bool = True
    metric_source: str = "character_estimate"
    retrieval_policy: str = "full"
    cache_stable: bool = True
    volatile_matches: int = 0
    optimizer_id: str = "builtin-legacy"
    optimizer_version: str = "1.0"
    compression_level: str = "balanced"
    estimated_information_risk: float = 0
    skip_reason: str | None = None
    duration_ms: float = 0

    def metrics(self) -> dict[str, str | int | float | bool | None]:
        return {
            "compression_id": self.compression_id,
            "content_type": self.content_type,
            "method": self.method,
            "original_chars": self.original_chars,
            "optimized_chars": self.optimized_chars,
            "original_estimated_tokens": self.original_estimated_tokens,
            "optimized_estimated_tokens": self.optimized_estimated_tokens,
            "estimated_tokens_saved": self.estimated_tokens_saved,
            "estimated_reduction_percent": self.estimated_reduction_percent,
            "changed": self.changed,
            "reversible": self.reversible,
            "metric_source": self.metric_source,
            "retrieval_policy": self.retrieval_policy,
            "cache_stable": self.cache_stable,
            "volatile_matches": self.volatile_matches,
            "optimizer_id": self.optimizer_id,
            "optimizer_version": self.optimizer_version,
            "compression_level": self.compression_level,
            "estimated_information_risk": self.estimated_information_risk,
            "skip_reason": self.skip_reason,
            "duration_ms": self.duration_ms,
        }


class ContextOptimizer:
    optimizer_id = "builtin-legacy"
    version = "1.0"

    def __init__(
        self,
        ttl_seconds: int = 3600,
        reference_store: ReferenceStore | None = None,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.reference_store = reference_store or LocalReferenceStore(ttl_seconds=ttl_seconds)
        self._operations = 0
        self._original_tokens = 0
        self._optimized_tokens = 0

    def optimize(
        self,
        content: str,
        reversible: bool = True,
        retrieval_content: str | None = None,
        retrieval_policy: str = "full",
        tenant_id: str | None = None,
        project_id: str | None = None,
        run_id: str | None = None,
    ) -> ContextOptimization:
        started = time.perf_counter()
        content_type, method, optimized = self._transform(content)
        stored = self.reference_store.put(
            retrieval_content if retrieval_content is not None else content,
            tenant_id=tenant_id,
            project_id=project_id,
            run_id=run_id,
            retention_mode=retrieval_policy,
        ) if reversible else None
        compression_id = stored.reference_id if stored else None
        original_tokens = _estimated_tokens(content)
        optimized_tokens = _estimated_tokens(optimized)
        metric_source = measure_tokens(content).source
        saved = max(0, original_tokens - optimized_tokens)
        volatile_matches = len(_VOLATILE_PATTERN.findall(content))
        self._operations += 1
        self._original_tokens += original_tokens
        self._optimized_tokens += optimized_tokens
        return ContextOptimization(
            compression_id=compression_id,
            optimized_content=optimized,
            content_type=content_type,
            method=method,
            original_chars=len(content),
            optimized_chars=len(optimized),
            original_estimated_tokens=original_tokens,
            optimized_estimated_tokens=optimized_tokens,
            estimated_tokens_saved=saved,
            estimated_reduction_percent=round(saved / original_tokens * 100, 2),
            changed=optimized != content,
            reversible=reversible,
            retrieval_policy=retrieval_policy if reversible else "none",
            cache_stable=volatile_matches == 0,
            volatile_matches=volatile_matches,
            duration_ms=max(0, (time.perf_counter() - started) * 1000),
            metric_source=metric_source,
        )

    def stats(self) -> dict[str, int | float]:
        saved = self._original_tokens - self._optimized_tokens
        return {
            "operations": self._operations,
            "original_estimated_tokens": self._original_tokens,
            "optimized_estimated_tokens": self._optimized_tokens,
            "estimated_tokens_saved": saved,
            "estimated_reduction_percent": round(
                saved / self._original_tokens * 100, 2
            ) if self._original_tokens else 0.0,
        }

    def retrieve(
        self,
        compression_id: str,
        *,
        tenant_id: str | None = None,
        project_id: str | None = None,
    ) -> str | None:
        stored = self.reference_store.get(
            compression_id,
            tenant_id=tenant_id,
            project_id=project_id,
        )
        return stored.content if stored else None

    def _transform(self, content: str) -> tuple[str, str, str]:
        stripped = content.strip()
        if not stripped:
            return "text", "none", content
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, (dict, list)):
            if self._tabular_json(parsed):
                return "json", "reversible_json_table", json.dumps(
                    self._pack_json_table(parsed), ensure_ascii=False, separators=(",", ":")
                )
            return "json", "lossless_json_minify", json.dumps(
                parsed, ensure_ascii=False, separators=(",", ":")
            )
        if any(marker in stripped[:500] for marker in _CODE_MARKERS):
            try:
                parsed_code = ast.parse(content)
            except SyntaxError:
                return "code", "code_bypass", content
            return "code", "python_ast_compaction", ast.unparse(parsed_code)
        lines = stripped.splitlines()
        if len(lines) >= 3 and sum(bool(_LOG_PREFIX.match(line.strip())) for line in lines) >= 2:
            return "log", "consecutive_log_dedup", self._compact_logs(lines)
        return "text", "paragraph_deduplication", self._compact_text(stripped)

    @staticmethod
    def _tabular_json(parsed: object) -> bool:
        if not isinstance(parsed, list) or len(parsed) < 21:
            return False
        if not all(isinstance(item, dict) for item in parsed):
            return False
        columns = list(parsed[0])
        return bool(columns) and all(list(item) == columns for item in parsed)

    @staticmethod
    def _pack_json_table(parsed: list[dict[str, object]]) -> dict[str, object]:
        columns = list(parsed[0])
        return {
            "$cora": "json-table-v1",
            "columns": columns,
            "rows": [[item[column] for column in columns] for item in parsed],
        }

    @staticmethod
    def unpack_json_table(content: str) -> object:
        parsed = json.loads(content)
        if not isinstance(parsed, dict) or parsed.get("$cora") != "json-table-v1":
            return parsed
        columns = parsed["columns"]
        return [dict(zip(columns, row, strict=True)) for row in parsed["rows"]]

    @staticmethod
    def _compact_text(content: str) -> str:
        paragraphs = [re.sub(r"[ \t]+", " ", item.strip()) for item in re.split(r"\n\s*\n", content)]
        result: list[str] = []
        seen: set[str] = set()
        for paragraph in paragraphs:
            key = paragraph.casefold()
            if paragraph and key not in seen:
                seen.add(key)
                result.append(paragraph)
        return "\n\n".join(result)

    @staticmethod
    def _compact_logs(lines: list[str]) -> str:
        compacted: list[str] = []
        index = 0
        while index < len(lines):
            line = lines[index].rstrip()
            repeat_count = 1
            while index + repeat_count < len(lines) and lines[index + repeat_count].rstrip() == line:
                repeat_count += 1
            compacted.append(line)
            if repeat_count > 1:
                compacted.append(f"[CORA: previous line repeated {repeat_count - 1} more times]")
            index += repeat_count
        return "\n".join(compacted)

@dataclass(frozen=True)
class ImageOptimization:
    optimized_base64: str
    input_format: str
    output_format: str
    original_bytes: int
    optimized_bytes: int
    bytes_saved: int
    reduction_percent: float
    width: int
    height: int


def optimize_image(
    content_base64: str,
    quality: int = 82,
    *,
    max_input_bytes: int = 10_000_000,
    max_pixels: int = 20_000_000,
) -> ImageOptimization:
    original = base64.b64decode(content_base64, validate=True)
    if len(original) > max_input_bytes:
        raise ValueError("Image exceeds the configured input byte limit.")
    with Image.open(io.BytesIO(original)) as image:
        if image.width * image.height > max_pixels:
            raise ValueError("Image exceeds the configured pixel limit.")
        image.load()
        input_format = image.format or "unknown"
        output = io.BytesIO()
        output_format = "WEBP"
        converted = image.convert("RGB") if image.mode not in {"RGB", "RGBA"} else image
        converted.save(output, format=output_format, quality=quality, method=6)
        optimized = output.getvalue()
        if len(optimized) >= len(original):
            optimized = original
            output_format = input_format
        saved = len(original) - len(optimized)
        return ImageOptimization(
            optimized_base64=base64.b64encode(optimized).decode("ascii"),
            input_format=input_format,
            output_format=output_format,
            original_bytes=len(original),
            optimized_bytes=len(optimized),
            bytes_saved=saved,
            reduction_percent=round(saved / len(original) * 100, 2) if original else 0.0,
            width=image.width,
            height=image.height,
        )