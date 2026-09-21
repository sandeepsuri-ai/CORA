from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from importlib import import_module
from importlib.util import find_spec
from queue import Empty, Queue
from threading import Lock, Thread
from time import perf_counter
from typing import Protocol

from ..content_inspection import inspect_content
from ..optimization_models import (
    CompressionLevel,
    CompressionPlan,
    CompressionResult,
    ContentBundle,
    RestoredContent,
    RestoreRequest,
)
from ..optimizers.base import (
    OptimizerPluginMetadata,
    bundle_token_source,
    bundle_tokens,
    compression_ratio,
)
from ..plugins.manifest import (
    PluginImplementation,
    PluginKind,
    PluginManifest,
    PluginStatus,
)
from ..plugins.registry import PluginRegistration
from ..schemas import TaskProfile


_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:@-]*")
_ATTRIBUTION = "implementation:Microsoft/LLMLingua"
_LICENSE = "license:MIT"


class PromptCompressor(Protocol):
    def compress_prompt(self, prompt: str, *, rate: float) -> object: ...


CompressorFactory = Callable[[], PromptCompressor]


@dataclass(frozen=True)
class LLMLinguaConfig:
    enabled: bool = False
    timeout_seconds: float = 5.0
    max_input_characters: int = 60_000
    target_rate: float = 0.5
    minimum_quality_retention: float = 0.7
    max_information_risk: float = 0.3

    def __post_init__(self) -> None:
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.max_input_characters <= 0:
            raise ValueError("max_input_characters must be positive")
        for name, value in (
            ("target_rate", self.target_rate),
            ("minimum_quality_retention", self.minimum_quality_retention),
            ("max_information_risk", self.max_information_risk),
        ):
            if not 0 < value <= 1:
                raise ValueError(f"{name} must be greater than 0 and at most 1")


class LLMLinguaOptimizer(OptimizerPluginMetadata):
    optimizer_id = "llmlingua"
    plugin_id = optimizer_id
    version = "1.0"
    plugin_version = "1.0.0"
    capabilities = (
        _ATTRIBUTION,
        _LICENSE,
        "bounded_execution",
        "local_model",
        "lossy_context_compression",
        "model_artifact_download_possible",
    )

    def __init__(
        self,
        config: LLMLinguaConfig | None = None,
        *,
        compressor_factory: CompressorFactory | None = None,
    ) -> None:
        self.config = config or LLMLinguaConfig()
        self._compressor_factory = compressor_factory or _default_compressor_factory
        self._compressor: PromptCompressor | None = None
        self._compressor_lock = Lock()
        self.available = True
        self.unavailable_reason: str | None = None
        if self.config.enabled and compressor_factory is None and not _dependency_available():
            self.available = False
            self.unavailable_reason = "Optional dependency 'llmlingua' is not available."

    async def analyze(
        self,
        content: ContentBundle,
        task_profile: TaskProfile,
    ) -> CompressionPlan:
        reason = self._bypass_reason(content, task_profile)
        if reason is not None:
            return self._bypass_plan(content, reason)

        original_tokens = bundle_tokens(content)
        return CompressionPlan(
            optimizer_id=self.optimizer_id,
            optimizer_version=self.version,
            strategy="llmlingua",
            level=CompressionLevel.BALANCED,
            eligible=True,
            eligible_segment_ids=[content.segments[0].segment_id],
            target_tokens=max(1, round(original_tokens * self.config.target_rate)),
            expected_tokens_saved=max(
                0, original_tokens - round(original_tokens * self.config.target_rate)
            ),
            estimated_information_risk=self.config.max_information_risk,
            reversible=False,
            required_invariants=[
                "quality_retention",
                "required_citations",
                "resource_ceiling",
            ],
            reasons=["Optional local LLMLingua compression is enabled."],
        )

    async def compress(
        self,
        content: ContentBundle,
        plan: CompressionPlan,
    ) -> CompressionResult:
        started = perf_counter()
        if not plan.eligible:
            return self._fallback_result(
                content, started, plan.skip_reason or "plan_ineligible"
            )
        if not self.config.enabled:
            return self._fallback_result(content, started, "adapter_disabled")
        if not self.available:
            return self._fallback_result(content, started, "dependency_unavailable")
        if len(content.text) > self.config.max_input_characters:
            return self._fallback_result(content, started, "input_too_large")
        if len(content.segments) != 1 or content.segments[0].cache_frozen:
            return self._fallback_result(content, started, "exact_content_preserved")

        try:
            completed, value = _run_with_timeout(
                lambda: self._compress_text(content.text),
                self.config.timeout_seconds,
            )
        except Exception:
            return self._fallback_result(content, started, "compressor_error")
        if not completed:
            return self._fallback_result(content, started, "timeout")
        if isinstance(value, BaseException):
            return self._fallback_result(content, started, "compressor_error")
        candidate_text = value

        if not candidate_text.strip():
            return self._fallback_result(content, started, "empty_candidate")

        original_tokens = bundle_tokens(content)
        candidate = content.model_copy(deep=True)
        candidate.segments[0].content = candidate_text
        optimized_tokens = bundle_tokens(candidate)
        if optimized_tokens >= original_tokens:
            return self._fallback_result(content, started, "no_token_savings")

        quality_retention = _lexical_retention(content.text, candidate_text)
        information_risk = 1 - quality_retention
        citations_preserved = all(
            citation in candidate_text
            for segment in content.segments
            for citation in segment.required_citations
        )
        if (
            quality_retention < self.config.minimum_quality_retention
            or information_risk > self.config.max_information_risk
            or not citations_preserved
        ):
            return self._fallback_result(content, started, "quality_risk")

        return CompressionResult(
            optimizer_id=self.optimizer_id,
            optimizer_version=self.version,
            strategy=plan.strategy,
            level=plan.level,
            optimized=candidate,
            original_tokens=original_tokens,
            optimized_tokens=optimized_tokens,
            tokens_saved=original_tokens - optimized_tokens,
            compression_ratio=compression_ratio(original_tokens, optimized_tokens),
            estimated_information_risk=information_risk,
            reversible=False,
            references_preserved=citations_preserved,
            duration_ms=_elapsed_ms(started),
            token_metric_source=bundle_token_source(content),
            cost_metric_source="estimated",
            changed=True,
            invariants_checked=[
                _ATTRIBUTION,
                _LICENSE,
                "quality_retention",
                "required_citations",
                "resource_ceiling",
            ],
        )

    async def restore(self, request: RestoreRequest) -> RestoredContent:
        return RestoredContent(
            found=False,
            missing_reference_ids=request.reference_ids,
        )

    def _bypass_reason(
        self, content: ContentBundle, task_profile: TaskProfile
    ) -> str | None:
        if not self.config.enabled:
            return "adapter_disabled"
        if not self.available:
            return "dependency_unavailable"
        if len(content.text) > self.config.max_input_characters:
            return "input_too_large"
        if len(content.segments) != 1:
            return "structured_segments_preserved"
        if content.segments[0].cache_frozen:
            return "exact_content_preserved"
        inspection = inspect_content(content, task_profile)
        if task_profile.risk_level == "high":
            return "high_risk_bypass"
        if inspection.exactness_required:
            return "exactness_bypass"
        return None

    def _bypass_plan(
        self, content: ContentBundle, reason: str
    ) -> CompressionPlan:
        return CompressionPlan(
            optimizer_id=self.optimizer_id,
            optimizer_version=self.version,
            strategy="none",
            level=CompressionLevel.NONE,
            eligible=False,
            eligible_segment_ids=[],
            estimated_information_risk=0,
            reversible=False,
            required_invariants=["original_content_preserved"],
            reasons=[f"LLMLingua bypassed context: {reason}."],
            skip_reason=reason,
        )

    def _compress_text(self, text: str) -> str:
        compressor = self._get_compressor()
        result = compressor.compress_prompt(text, rate=self.config.target_rate)
        if isinstance(result, str):
            return result
        if isinstance(result, Mapping):
            for key in ("compressed_prompt", "compressed_text", "prompt"):
                value = result.get(key)
                if isinstance(value, str):
                    return value
        raise TypeError("LLMLingua returned an unsupported compression result.")

    def _get_compressor(self) -> PromptCompressor:
        with self._compressor_lock:
            if self._compressor is None:
                self._compressor = self._compressor_factory()
            return self._compressor

    def _fallback_result(
        self,
        content: ContentBundle,
        started: float,
        reason: str,
    ) -> CompressionResult:
        tokens = bundle_tokens(content)
        return CompressionResult(
            optimizer_id=self.optimizer_id,
            optimizer_version=self.version,
            strategy="none",
            level=CompressionLevel.NONE,
            optimized=content.model_copy(deep=True),
            original_tokens=tokens,
            optimized_tokens=tokens,
            tokens_saved=0,
            compression_ratio=0,
            estimated_information_risk=0,
            reversible=False,
            references_preserved=True,
            duration_ms=_elapsed_ms(started),
            token_metric_source=bundle_token_source(content),
            cost_metric_source="estimated",
            changed=False,
            invariants_checked=[
                _ATTRIBUTION,
                _LICENSE,
                "original_content_preserved",
                f"fallback_reason:{reason}",
            ],
        )


def llmlingua_plugin_registration(
    config: LLMLinguaConfig | None = None,
    *,
    compressor_factory: CompressorFactory | None = None,
) -> PluginRegistration:
    optimizer = LLMLinguaOptimizer(config, compressor_factory=compressor_factory)
    if not optimizer.config.enabled:
        status = PluginStatus.DISABLED
        reason = "LLMLingua adapter is disabled by default."
    elif not optimizer.available:
        status = PluginStatus.DEGRADED
        reason = optimizer.unavailable_reason
    else:
        status = PluginStatus.READY
        reason = None
    return PluginRegistration(
        manifest=PluginManifest(
            plugin_id=optimizer.plugin_id,
            kind=PluginKind.CONTEXT_OPTIMIZER,
            version=optimizer.plugin_version,
            implementation=PluginImplementation.ADAPTER,
            enabled=optimizer.config.enabled,
            available=optimizer.available,
            capabilities=optimizer.capabilities,
            data_egress=False,
            optional_dependency="llmlingua",
            status=status,
            reason=reason,
        ),
        plugin=optimizer,
    )


def _default_compressor_factory() -> PromptCompressor:
    module = import_module("llmlingua")
    compressor_class = getattr(module, "PromptCompressor")
    return compressor_class()


def _dependency_available() -> bool:
    try:
        return find_spec("llmlingua") is not None
    except (ImportError, ValueError):
        return False


def _lexical_retention(original: str, candidate: str) -> float:
    original_terms = {match.group(0).casefold() for match in _WORD.finditer(original)}
    if not original_terms:
        return 1.0 if candidate.strip() else 0.0
    candidate_terms = {match.group(0).casefold() for match in _WORD.finditer(candidate)}
    return len(original_terms & candidate_terms) / len(original_terms)


def _elapsed_ms(started: float) -> float:
    return max(0.0, (perf_counter() - started) * 1000)


def _run_with_timeout(
    operation: Callable[[], str], timeout_seconds: float
) -> tuple[bool, str | BaseException | None]:
    outcome: Queue[str | BaseException] = Queue(maxsize=1)

    def run() -> None:
        try:
            outcome.put(operation())
        except BaseException as error:
            outcome.put(error)

    worker = Thread(target=run, daemon=True, name="cora-llmlingua-compressor")
    worker.start()
    worker.join(timeout_seconds)
    if worker.is_alive():
        return False, None
    try:
        return True, outcome.get_nowait()
    except Empty:
        return True, RuntimeError("LLMLingua returned no result")