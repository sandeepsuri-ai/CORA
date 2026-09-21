from __future__ import annotations

import hashlib
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class CompressionLevel(StrEnum):
    NONE = "none"
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"


class ContentSegment(BaseModel):
    segment_id: str
    content: str
    original_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    role: str | None = None
    content_type: str = "text"
    source: str | None = None
    tool_name: str | None = None
    required_citations: list[str] = Field(default_factory=list)
    cache_frozen: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_text(
        cls,
        content: str,
        *,
        segment_id: str = "context-0",
        role: str | None = None,
        content_type: str = "text",
        source: str | None = None,
        tool_name: str | None = None,
        required_citations: list[str] | None = None,
        cache_frozen: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> "ContentSegment":
        return cls(
            segment_id=segment_id,
            content=content,
            original_sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            role=role,
            content_type=content_type,
            source=source,
            tool_name=tool_name,
            required_citations=required_citations or [],
            cache_frozen=cache_frozen,
            metadata=metadata or {},
        )


class ContentBundle(BaseModel):
    segments: list[ContentSegment]
    tenant_id: str | None = None
    project_id: str | None = None
    run_id: str | None = None
    sensitivity: str = "unspecified"

    @classmethod
    def from_text(
        cls,
        content: str,
        *,
        tenant_id: str | None = None,
        project_id: str | None = None,
        run_id: str | None = None,
    ) -> "ContentBundle":
        return cls(
            segments=[ContentSegment.from_text(content)],
            tenant_id=tenant_id,
            project_id=project_id,
            run_id=run_id,
        )

    @property
    def text(self) -> str:
        return "\n".join(segment.content for segment in self.segments)


class ContentInspection(BaseModel):
    content_types: list[str]
    original_tokens: int = Field(ge=0)
    redundancy_score: float = Field(ge=0, le=1)
    density_score: float = Field(ge=0, le=1)
    exactness_required: bool = False
    evidence_critical: bool = False
    safety_signals: list[str] = Field(default_factory=list)
    metric_source: str = "estimated"


class OptimizationDecision(BaseModel):
    requested_level: CompressionLevel
    selected_level: CompressionLevel
    eligible: bool
    estimated_information_risk: float = Field(ge=0, le=1)
    reasons: list[str] = Field(default_factory=list)
    skip_reason: str | None = None


class CompressionPlan(BaseModel):
    optimizer_id: str
    optimizer_version: str
    strategy: str
    level: CompressionLevel
    eligible: bool
    eligible_segment_ids: list[str] = Field(default_factory=list)
    target_tokens: int | None = Field(default=None, ge=0)
    expected_tokens_saved: int = Field(default=0, ge=0)
    estimated_information_risk: float = Field(default=0, ge=0, le=1)
    reversible: bool = False
    required_invariants: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    skip_reason: str | None = None


class ContentReference(BaseModel):
    reference_id: str
    segment_id: str
    original_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class CompressionResult(BaseModel):
    optimizer_id: str
    optimizer_version: str
    strategy: str
    level: CompressionLevel
    optimized: ContentBundle
    original_tokens: int = Field(ge=0)
    optimized_tokens: int = Field(ge=0)
    tokens_saved: int = Field(ge=0)
    compression_ratio: float = Field(ge=0, le=1)
    estimated_information_risk: float = Field(ge=0, le=1)
    reversible: bool
    references_preserved: bool
    references: list[ContentReference] = Field(default_factory=list)
    duration_ms: float = Field(ge=0)
    token_metric_source: str
    cost_metric_source: str = "estimated"
    changed: bool
    invariants_checked: list[str] = Field(default_factory=list)


class RestoreRequest(BaseModel):
    reference_ids: list[str]
    tenant_id: str | None = None
    project_id: str | None = None
    run_id: str | None = None
    purpose: str = "verification_or_recovery"


class RestoredContent(BaseModel):
    found: bool
    content: ContentBundle | None = None
    restored_reference_ids: list[str] = Field(default_factory=list)
    missing_reference_ids: list[str] = Field(default_factory=list)


class ExecutionPlan(BaseModel):
    plan_id: str
    context_variant: str
    compression_strategy: str
    compression_level: CompressionLevel
    model_id: str
    provider: str
    max_output_tokens: int = Field(ge=1)
    reasoning_effort: str
    verification_strategy: list[str]
    fallback_sequence: list[str]
    expected_input_tokens: int = Field(ge=0)
    expected_output_tokens: int = Field(ge=0)
    expected_total_cost_usd: float = Field(ge=0)
    expected_success_probability: float = Field(ge=0, le=1)
    expected_cost_per_verified_success_usd: float = Field(ge=0)
    estimated_information_risk: float = Field(ge=0, le=1)
    critical_information_loss_risk_upper_bound: float = Field(default=0, ge=0, le=1)
    evidence_confidence: float = Field(default=1, ge=0, le=1)
    estimate_provenance: str = "deterministic_formula"
    estimated_restoration_tokens: int = Field(default=0, ge=0)
    expected_restoration_cost_usd: float = Field(default=0, ge=0)
    planned_attempts: list[dict[str, Any]] = Field(default_factory=list)
    vaeg: dict[str, Any] | None = None
    explanations: list[str] = Field(default_factory=list)


class RecoveryAction(BaseModel):
    action: str
    attribution: str
    confidence: str
    reason: str
    parent_attempt: int | None = None
    from_context_variant: str | None = None
    to_context_variant: str | None = None
    restored_span_ids: list[str] = Field(default_factory=list)
    restored_estimated_tokens: int = Field(default=0, ge=0)
