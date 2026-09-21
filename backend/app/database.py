from __future__ import annotations

import json
import hashlib
import secrets
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, Index, Integer, Numeric, String, Text, UniqueConstraint, create_engine, func, insert, inspect, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .audit_integrity import (
    AUDIT_CHAIN_VERSION,
    AUDIT_GENESIS_DIGEST,
    audit_event_digest,
    audit_scope_key,
    canonical_json,
)
from .money import quantize_usd, sum_usd, usd_json
from .privacy import apply_retention


class Base(DeclarativeBase):
    pass


class RunRecord(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), default="demo-tenant", index=True)
    project_id: Mapped[str] = mapped_column(String(36), default="demo-project", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    status: Mapped[str] = mapped_column(String(24))
    task_type: Mapped[str] = mapped_column(String(40))
    prompt_preview: Mapped[str] = mapped_column(String(160))
    selected_model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    total_input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    quality_score: Mapped[float] = mapped_column(Float, default=0)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    response_json: Mapped[str] = mapped_column(Text)


class CacheRecord(Base):
    __tablename__ = "cache_entries"

    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_run_id: Mapped[str] = mapped_column(String(36))
    response_json: Mapped[str] = mapped_column(Text)
    expires_at_epoch: Mapped[float] = mapped_column(Float)
    hit_count: Mapped[int] = mapped_column(Integer, default=0)


class SemanticCacheRecord(Base):
    __tablename__ = "semantic_cache_entries"

    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    namespace_hash: Mapped[str] = mapped_column(String(64), index=True)
    signature_json: Mapped[str] = mapped_column(Text)
    source_run_id: Mapped[str] = mapped_column(String(36), index=True)
    response_json: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    created_at_epoch: Mapped[float] = mapped_column(Float, index=True)
    expires_at_epoch: Mapped[float] = mapped_column(Float, index=True)
    invalidated_at_epoch: Mapped[float | None] = mapped_column(Float, nullable=True)
    invalidation_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    hit_count: Mapped[int] = mapped_column(Integer, default=0)


class ReferenceObjectRecord(Base):
    __tablename__ = "reference_objects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    segment_id: Mapped[str] = mapped_column(String(80))
    object_uri: Mapped[str] = mapped_column(Text)
    algorithm: Mapped[str] = mapped_column(String(40))
    key_version: Mapped[str] = mapped_column(String(64))
    ciphertext_sha256: Mapped[str] = mapped_column(String(64))
    retention_mode: Mapped[str] = mapped_column(String(24))
    expires_at_epoch: Mapped[float] = mapped_column(Float, index=True)
    deleted_at_epoch: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)


class CacheEventRecord(Base):
    __tablename__ = "cache_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36))
    key_hash: Mapped[str] = mapped_column(String(64))
    event: Mapped[str] = mapped_column(String(16))
    source_run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class RequestProfileRecord(Base):
    __tablename__ = "request_profiles"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_type: Mapped[str] = mapped_column(String(40))
    complexity: Mapped[str] = mapped_column(String(16))
    risk_level: Mapped[str] = mapped_column(String(16))
    profile_json: Mapped[str] = mapped_column(Text)


class ModelSnapshotRecord(Base):
    __tablename__ = "model_snapshots"

    model_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    provider: Mapped[str] = mapped_column(String(40))
    tier: Mapped[str] = mapped_column(String(16))
    healthy: Mapped[bool] = mapped_column(Boolean)
    config_json: Mapped[str] = mapped_column(Text)


class ModelAttemptRecord(Base):
    __tablename__ = "model_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    model_id: Mapped[str] = mapped_column(String(80))
    tier: Mapped[str] = mapped_column(String(16))
    passed: Mapped[bool] = mapped_column(Boolean)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    estimated_cost_usd: Mapped[float] = mapped_column(Float)
    latency_ms: Mapped[int] = mapped_column(Integer)
    answer_json: Mapped[str] = mapped_column(Text)


class VerificationRecord(Base):
    __tablename__ = "verification_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    attempt_ordinal: Mapped[int] = mapped_column(Integer)
    evaluator: Mapped[str] = mapped_column(String(64))
    evaluator_version: Mapped[str] = mapped_column(String(24), default="1.0")
    score: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    passed: Mapped[bool] = mapped_column(Boolean)
    deterministic: Mapped[bool] = mapped_column(Boolean)
    mandatory: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str] = mapped_column(Text)


class TokenUsageRecord(Base):
    __tablename__ = "token_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    attempt_ordinal: Mapped[int] = mapped_column(Integer)
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(16), default="estimated")


class RunEventRecord(Base):
    __tablename__ = "run_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(24))
    detail: Mapped[str] = mapped_column(Text)


class OptimizationPlanRecord(Base):
    __tablename__ = "optimization_plans"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    optimizer_id: Mapped[str] = mapped_column(String(80))
    optimizer_version: Mapped[str] = mapped_column(String(24))
    strategy: Mapped[str] = mapped_column(String(80))
    compression_level: Mapped[str] = mapped_column(String(24))
    information_risk: Mapped[float] = mapped_column(Float, default=0)
    skip_reason: Mapped[str | None] = mapped_column(String(80), nullable=True)
    plan_json: Mapped[str] = mapped_column(Text)


class CompressionResultRecord(Base):
    __tablename__ = "compression_results"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    compression_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    original_tokens: Mapped[int] = mapped_column(Integer)
    optimized_tokens: Mapped[int] = mapped_column(Integer)
    tokens_saved: Mapped[int] = mapped_column(Integer)
    reduction_percent: Mapped[float] = mapped_column(Float)
    duration_ms: Mapped[float] = mapped_column(Float, default=0)
    reversible: Mapped[bool] = mapped_column(Boolean, default=False)
    metric_source: Mapped[str] = mapped_column(String(40))
    retrieval_policy: Mapped[str] = mapped_column(String(24))


class ExecutionPlanRecord(Base):
    __tablename__ = "execution_plans"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    plan_id: Mapped[str] = mapped_column(String(36), index=True)
    context_variant: Mapped[str] = mapped_column(String(24))
    model_id: Mapped[str] = mapped_column(String(80))
    provider: Mapped[str] = mapped_column(String(40))
    max_output_tokens: Mapped[int] = mapped_column(Integer)
    expected_cost_usd: Mapped[float] = mapped_column(Float)
    expected_success_probability: Mapped[float] = mapped_column(Float)
    plan_json: Mapped[str] = mapped_column(Text)


class RecoveryActionRecord(Base):
    __tablename__ = "recovery_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(40))
    attribution: Mapped[str] = mapped_column(String(40))
    confidence: Mapped[str] = mapped_column(String(16))
    parent_attempt: Mapped[int | None] = mapped_column(Integer, nullable=True)
    details_json: Mapped[str] = mapped_column(Text)


class BenchmarkExecutionRecord(Base):
    __tablename__ = "benchmark_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(80))
    dataset_version: Mapped[str] = mapped_column(String(24))
    fixture_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    summary_json: Mapped[str] = mapped_column(Text)


class BenchmarkItemRecord(Base):
    __tablename__ = "benchmark_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    benchmark_id: Mapped[str] = mapped_column(String(36), index=True)
    strategy: Mapped[str] = mapped_column(String(24))
    fixture_id: Mapped[str] = mapped_column(String(80))
    task_type: Mapped[str] = mapped_column(String(40))
    passed: Mapped[bool] = mapped_column(Boolean)
    quality_score: Mapped[float] = mapped_column(Float)
    estimated_cost_usd: Mapped[float] = mapped_column(Float)
    tokens: Mapped[int] = mapped_column(Integer)
    latency_ms: Mapped[int] = mapped_column(Integer)


class TenantRecord(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    retention_mode: Mapped[str] = mapped_column(String(24), default="metadata_only")


class ProjectRecord(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class ApiKeyRecord(Base):
    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(120))
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    key_prefix: Mapped[str] = mapped_column(String(16))
    roles_json: Mapped[str] = mapped_column(Text, default='["user"]')
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProjectQuotaRecord(Base):
    __tablename__ = "project_quotas"

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    monthly_requests: Mapped[int] = mapped_column(Integer, default=10000)
    monthly_tokens: Mapped[int] = mapped_column(Integer, default=10_000_000)
    monthly_cost_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("1000.00000000"))


class ProjectPolicyRecord(Base):
    __tablename__ = "project_policies"

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    min_quality: Mapped[float] = mapped_column(Float, default=0.8)
    max_cost_usd: Mapped[float] = mapped_column(Float, default=1.0)
    max_latency_ms: Mapped[int] = mapped_column(Integer, default=30000)
    allowed_tiers_json: Mapped[str] = mapped_column(Text, default='["small","medium","large"]')
    allowed_providers_json: Mapped[str] = mapped_column(Text, default="[]")


class ProjectComplianceRecord(Base):
    __tablename__ = "project_compliance"

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    residency_region: Mapped[str] = mapped_column(String(64), default="global")
    auto_delete_days: Mapped[int] = mapped_column(Integer, default=30)
    legal_hold: Mapped[bool] = mapped_column(Boolean, default=False)
    data_classification: Mapped[str] = mapped_column(String(32), default="internal")
    version: Mapped[int] = mapped_column(Integer, default=1)


class RateLimitBucketRecord(Base):
    __tablename__ = "rate_limit_buckets"

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    window_start_epoch: Mapped[int] = mapped_column(Integer, primary_key=True)
    requests: Mapped[int] = mapped_column(Integer, default=0)


class UsageMeterRecord(Base):
    __tablename__ = "usage_meter"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    run_id: Mapped[str] = mapped_column(String(36), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    tokens: Mapped[int] = mapped_column(Integer)
    estimated_cost_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    baseline_cost_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    successful: Mapped[bool] = mapped_column(Boolean)


class ProviderInvoiceRecord(Base):
    __tablename__ = "provider_invoices"
    __table_args__ = (UniqueConstraint("tenant_id", "provider", "invoice_id", name="uq_provider_invoice"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    provider: Mapped[str] = mapped_column(String(64))
    invoice_id: Mapped[str] = mapped_column(String(120))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    period_start: Mapped[str] = mapped_column(String(32))
    period_end: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ProviderInvoiceItemRecord(Base):
    __tablename__ = "provider_invoice_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    invoice_record_id: Mapped[str] = mapped_column(String(36), index=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    amount_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)


class AuditEventRecord(Base):
    __tablename__ = "audit_events"
    __table_args__ = (UniqueConstraint("scope_key", "sequence", name="uq_audit_scope_sequence"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(16))
    details_json: Mapped[str] = mapped_column(Text)
    scope_key: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    previous_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    chain_version: Mapped[str] = mapped_column(String(24), default="legacy-unverified")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AuditChainHeadRecord(Base):
    __tablename__ = "audit_chain_heads"

    scope_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    latest_sequence: Mapped[int] = mapped_column(Integer)
    latest_digest: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RunInputRecord(Base):
    __tablename__ = "run_inputs"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    retention_mode: Mapped[str] = mapped_column(String(24))
    request_json: Mapped[str] = mapped_column(Text)


class ReplayRecord(Base):
    __tablename__ = "replays"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), default="demo-tenant", index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    original_run_id: Mapped[str] = mapped_column(String(36))
    replay_run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    mode: Mapped[str] = mapped_column(String(24))
    cost_delta_usd: Mapped[float] = mapped_column(Float)
    quality_delta: Mapped[float] = mapped_column(Float)
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ExperimentRecord(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", index=True)
    arms_json: Mapped[str] = mapped_column(Text)
    allocation_salt: Mapped[str] = mapped_column(String(64))
    fallback_arm: Mapped[str] = mapped_column(String(80))
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ExperimentAssignmentRecord(Base):
    __tablename__ = "experiment_assignments"
    __table_args__ = (UniqueConstraint("experiment_id", "assignment_key_hash", name="uq_experiment_assignment_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(String(36), index=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    assignment_key_hash: Mapped[str] = mapped_column(String(64))
    arm_name: Mapped[str] = mapped_column(String(80))
    bucket: Mapped[int] = mapped_column(Integer)
    hash_algorithm: Mapped[str] = mapped_column(String(24), default="sha256-v1")
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    execution_status: Mapped[str] = mapped_column(String(24), default="PENDING")
    outcome_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class LearnedRoutingPolicyRecord(Base):
    __tablename__ = "learned_routing_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    experiment_id: Mapped[str] = mapped_column(String(36), index=True)
    strategy: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(24), default="PROPOSED", index=True)
    evidence_json: Mapped[str] = mapped_column(Text)
    evidence_sha256: Mapped[str] = mapped_column(String(64))
    max_quality_regression: Mapped[float] = mapped_column(Float)
    parent_policy_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    promoted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RouteOutcomeRecord(Base):
    __tablename__ = "route_outcomes"
    __table_args__ = (
        UniqueConstraint("run_id", "attempt_ordinal", name="uq_route_outcome_attempt"),
        Index(
            "ix_route_outcome_scope_signature",
            "tenant_id",
            "project_id",
            "signature_hash",
            "behavior_version",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    signature_hash: Mapped[str] = mapped_column(String(64), index=True)
    behavior_version: Mapped[str] = mapped_column(String(64), index=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    attempt_ordinal: Mapped[int] = mapped_column(Integer)
    model_id: Mapped[str] = mapped_column(String(80))
    tier: Mapped[str] = mapped_column(String(16), index=True)
    passed: Mapped[bool] = mapped_column(Boolean)
    deterministic_failure: Mapped[bool] = mapped_column(Boolean, default=False)
    failed_evaluators_json: Mapped[str] = mapped_column(Text, default="[]")
    context_variant: Mapped[str] = mapped_column(String(32), default="original")
    estimated_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(precision=20, scale=8), default=Decimal("0")
    )
    expires_at_epoch: Mapped[float] = mapped_column(Float, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class WebhookSubscriptionRecord(Base):
    __tablename__ = "webhook_subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    url: Mapped[str] = mapped_column(Text)
    event_types_json: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class OutboundEventRecord(Base):
    __tablename__ = "outbound_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    payload_json: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class WebhookDeliveryRecord(Base):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (UniqueConstraint("event_id", "webhook_id", name="uq_event_webhook_delivery"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    webhook_id: Mapped[str] = mapped_column(String(36), index=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    next_retry_epoch: Mapped[float] = mapped_column(Float, default=0, index=True)
    claimed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    claimed_until_epoch: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class HumanReviewRecord(Base):
    __tablename__ = "human_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    project_id: Mapped[str] = mapped_column(String(36), index=True)
    source_run_id: Mapped[str] = mapped_column(String(36), index=True)
    reason: Mapped[str] = mapped_column(Text)
    content_json: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    claimed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    claimed_until_epoch: Mapped[float | None] = mapped_column(Float, nullable=True)
    resolution: Mapped[str | None] = mapped_column(String(32), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class RunStore:
    def __init__(
        self,
        database_url: str = "sqlite:///./cora.db",
        *,
        pool_size: int = 5,
        max_overflow: int = 10,
        pool_timeout_seconds: float = 30.0,
        pool_recycle_seconds: int = 1_800,
        pool_pre_ping: bool = False,
    ) -> None:
        connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
        engine_options: dict[str, Any] = {"connect_args": connect_args}
        if not database_url.startswith("sqlite"):
            engine_options.update(
                pool_size=pool_size,
                max_overflow=max_overflow,
                pool_timeout=pool_timeout_seconds,
                pool_recycle=pool_recycle_seconds,
                pool_pre_ping=pool_pre_ping,
            )
        self.engine = create_engine(database_url, **engine_options)
        self._audit_append_lock = Lock()
        Base.metadata.create_all(self.engine)
        self._migrate_legacy_schema()
        self.ensure_default_tenant()

    def _migrate_legacy_schema(self) -> None:
        if self.engine.dialect.name != "sqlite":
            return
        columns = {column["name"] for column in inspect(self.engine).get_columns("runs")}
        if "cache_hit" not in columns:
            with self.engine.begin() as connection:
                connection.execute(text("ALTER TABLE runs ADD COLUMN cache_hit BOOLEAN NOT NULL DEFAULT 0"))
        columns = {column["name"] for column in inspect(self.engine).get_columns("runs")}
        with self.engine.begin() as connection:
            if "tenant_id" not in columns:
                connection.execute(text("ALTER TABLE runs ADD COLUMN tenant_id VARCHAR(36) NOT NULL DEFAULT 'demo-tenant'"))
            if "project_id" not in columns:
                connection.execute(text("ALTER TABLE runs ADD COLUMN project_id VARCHAR(36) NOT NULL DEFAULT 'demo-project'"))
        verification_columns = {column["name"] for column in inspect(self.engine).get_columns("verification_results")}
        if "evaluator_version" not in verification_columns:
            with self.engine.begin() as connection:
                connection.execute(text("ALTER TABLE verification_results ADD COLUMN evaluator_version VARCHAR(24) NOT NULL DEFAULT '1.0'"))

    def ensure_default_tenant(self) -> None:
        with Session(self.engine) as session:
            if session.get(TenantRecord, "demo-tenant") is None:
                session.add(TenantRecord(id="demo-tenant", name="CORA Demo", retention_mode="pii_redacted"))
            if session.get(ProjectRecord, "demo-project") is None:
                session.add(ProjectRecord(id="demo-project", tenant_id="demo-tenant", name="Sandbox"))
            if session.get(ProjectQuotaRecord, "demo-project") is None:
                session.add(ProjectQuotaRecord(project_id="demo-project"))
            if session.get(ProjectPolicyRecord, "demo-project") is None:
                session.add(ProjectPolicyRecord(project_id="demo-project"))
            if session.get(ProjectComplianceRecord, "demo-project") is None:
                session.add(ProjectComplianceRecord(project_id="demo-project"))
            session.commit()

    def default_context(self) -> dict[str, str]:
        with Session(self.engine) as session:
            tenant = session.get(TenantRecord, "demo-tenant")
            return {
                "tenant_id": "demo-tenant",
                "project_id": "demo-project",
                "retention_mode": tenant.retention_mode if tenant else "pii_redacted",
            }

    def create_project(self, tenant_id: str, name: str) -> dict[str, Any]:
        project_id = str(uuid4())
        with Session(self.engine) as session:
            session.add(ProjectRecord(id=project_id, tenant_id=tenant_id, name=name))
            session.add(ProjectQuotaRecord(project_id=project_id))
            session.add(ProjectPolicyRecord(project_id=project_id))
            session.add(ProjectComplianceRecord(project_id=project_id))
            session.commit()
        return {"id": project_id, "tenant_id": tenant_id, "name": name, "active": True}

    def get_project(self, tenant_id: str, project_id: str) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(ProjectRecord, project_id)
            if row is None or row.tenant_id != tenant_id:
                return None
            return {"id": row.id, "tenant_id": row.tenant_id, "name": row.name, "active": row.active}

    def context_for_project(self, tenant_id: str, project_id: str) -> dict[str, str]:
        with Session(self.engine) as session:
            project = session.get(ProjectRecord, project_id)
            tenant = session.get(TenantRecord, tenant_id)
            if project is None or tenant is None or project.tenant_id != tenant_id:
                raise LookupError("Project not found.")
            return {
                "tenant_id": tenant_id,
                "project_id": project_id,
                "retention_mode": tenant.retention_mode,
            }

    def create_api_key(
        self, tenant_id: str, project_id: str, name: str, roles: list[str]
    ) -> dict[str, Any]:
        secret = f"cora_{secrets.token_urlsafe(32)}"
        key_id = str(uuid4())
        key_hash = hashlib.sha256(secret.encode("utf-8")).hexdigest()
        with Session(self.engine) as session:
            project = session.get(ProjectRecord, project_id)
            if project is None or project.tenant_id != tenant_id:
                raise ValueError("Project not found.")
            session.add(
                ApiKeyRecord(
                    id=key_id,
                    tenant_id=tenant_id,
                    project_id=project_id,
                    name=name,
                    key_hash=key_hash,
                    key_prefix=secret[:12],
                    roles_json=json.dumps(sorted(set(roles))),
                )
            )
            session.commit()
        return {"id": key_id, "secret": secret, "prefix": secret[:12], "roles": sorted(set(roles))}

    def ensure_bootstrap_api_key(self, secret: str) -> None:
        key_hash = hashlib.sha256(secret.encode("utf-8")).hexdigest()
        with Session(self.engine) as session:
            existing = session.scalar(
                select(ApiKeyRecord).where(ApiKeyRecord.key_hash == key_hash)
            )
            if existing is None:
                session.add(
                    ApiKeyRecord(
                        id=str(uuid4()),
                        tenant_id="demo-tenant",
                        project_id="demo-project",
                        name="Environment bootstrap administrator",
                        key_hash=key_hash,
                        key_prefix=secret[:12],
                        roles_json=json.dumps(sorted({"admin", "billing_reader", "user"})),
                    )
                )
                session.commit()

    def list_api_keys(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            rows = session.scalars(
                select(ApiKeyRecord).where(
                    ApiKeyRecord.tenant_id == tenant_id,
                    ApiKeyRecord.project_id == project_id,
                ).order_by(ApiKeyRecord.created_at.desc())
            ).all()
            return [{"id": row.id, "name": row.name, "prefix": row.key_prefix, "roles": json.loads(row.roles_json), "active": row.active, "created_at": row.created_at.isoformat(), "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None} for row in rows]

    def revoke_api_key(self, tenant_id: str, project_id: str, key_id: str) -> bool:
        with Session(self.engine) as session:
            row = session.get(ApiKeyRecord, key_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id:
                return False
            row.active = False
            session.commit()
            return True

    def update_retention(self, tenant_id: str, mode: str) -> dict[str, str]:
        with Session(self.engine) as session:
            row = session.get(TenantRecord, tenant_id)
            if row is None:
                raise ValueError("Tenant not found.")
            row.retention_mode = mode
            session.commit()
        return {"tenant_id": tenant_id, "retention_mode": mode}

    def authenticate(
        self,
        secret: str,
        *,
        touch_interval_seconds: int = 60,
    ) -> dict[str, Any] | None:
        key_hash = hashlib.sha256(secret.encode("utf-8")).hexdigest()
        with Session(self.engine) as session:
            result = session.execute(
                select(ApiKeyRecord, ProjectRecord, TenantRecord)
                .join(ProjectRecord, ProjectRecord.id == ApiKeyRecord.project_id)
                .join(TenantRecord, TenantRecord.id == ApiKeyRecord.tenant_id)
                .where(
                    ApiKeyRecord.key_hash == key_hash,
                    ApiKeyRecord.active.is_(True),
                    ProjectRecord.active.is_(True),
                    TenantRecord.active.is_(True),
                )
            ).one_or_none()
            if result is None:
                return None
            row, _, tenant = result
            now = datetime.now(timezone.utc)
            last_used_at = row.last_used_at
            if last_used_at is None or (
                now - last_used_at.replace(tzinfo=last_used_at.tzinfo or timezone.utc)
            ).total_seconds() >= touch_interval_seconds:
                row.last_used_at = now
                session.commit()
            return {
                "tenant_id": row.tenant_id,
                "project_id": row.project_id,
                "key_id": row.id,
                "roles": json.loads(row.roles_json),
                "retention_mode": tenant.retention_mode,
            }

    def _require_project_scope(self, tenant_id: str, project_id: str) -> None:
        with Session(self.engine) as session:
            project = session.get(ProjectRecord, project_id)
            if project is None or project.tenant_id != tenant_id:
                raise LookupError("Project not found.")

    def quota_status(self, project_id: str, tenant_id: str | None = None) -> dict[str, Any]:
        if tenant_id:
            self._require_project_scope(tenant_id, project_id)
        now = datetime.now(timezone.utc)
        period_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        with Session(self.engine) as session:
            quota = session.get(ProjectQuotaRecord, project_id)
            if quota is None:
                raise ValueError("Project quota not found.")
            rows = session.scalars(
                select(UsageMeterRecord).where(
                    UsageMeterRecord.project_id == project_id,
                    UsageMeterRecord.created_at >= period_start,
                )
            ).all()
            used_requests = len(rows)
            used_tokens = sum(row.tokens for row in rows)
            used_cost = sum_usd(row.estimated_cost_usd for row in rows)
            return {
                "period": now.strftime("%Y-%m"),
                "limits": {"requests": quota.monthly_requests, "tokens": quota.monthly_tokens, "estimated_cost_usd": usd_json(quota.monthly_cost_usd)},
                "used": {"requests": used_requests, "tokens": used_tokens, "estimated_cost_usd": usd_json(used_cost)},
                "remaining": {"requests": max(0, quota.monthly_requests - used_requests), "tokens": max(0, quota.monthly_tokens - used_tokens), "estimated_cost_usd": usd_json(max(Decimal("0"), quota.monthly_cost_usd - used_cost))},
                "exceeded": used_requests >= quota.monthly_requests or used_tokens >= quota.monthly_tokens or used_cost >= quota.monthly_cost_usd,
            }

    def execution_governance(self, tenant_id: str, project_id: str) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        period_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        with Session(self.engine) as session:
            row = session.execute(
                select(
                    ProjectRecord,
                    ProjectComplianceRecord,
                    ProjectQuotaRecord,
                    ProjectPolicyRecord,
                )
                .outerjoin(
                    ProjectComplianceRecord,
                    ProjectComplianceRecord.project_id == ProjectRecord.id,
                )
                .outerjoin(
                    ProjectQuotaRecord,
                    ProjectQuotaRecord.project_id == ProjectRecord.id,
                )
                .outerjoin(
                    ProjectPolicyRecord,
                    ProjectPolicyRecord.project_id == ProjectRecord.id,
                )
                .where(
                    ProjectRecord.id == project_id,
                    ProjectRecord.tenant_id == tenant_id,
                    ProjectRecord.active.is_(True),
                )
            ).one_or_none()
            if row is None:
                raise LookupError("Project not found.")
            _, compliance, quota, policy = row
            if quota is None or policy is None:
                raise RuntimeError("Project governance records are incomplete.")
            used_requests, used_tokens, used_cost = session.execute(
                select(
                    func.count(UsageMeterRecord.id),
                    func.coalesce(func.sum(UsageMeterRecord.tokens), 0),
                    func.coalesce(func.sum(UsageMeterRecord.estimated_cost_usd), 0),
                ).where(
                    UsageMeterRecord.project_id == project_id,
                    UsageMeterRecord.created_at >= period_start,
                )
            ).one()
            normalized_cost = quantize_usd(used_cost)
            compliance_payload = None
            if compliance is not None:
                compliance_payload = {
                    "project_id": compliance.project_id,
                    "residency_region": compliance.residency_region,
                    "auto_delete_days": compliance.auto_delete_days,
                    "legal_hold": compliance.legal_hold,
                    "data_classification": compliance.data_classification,
                    "version": compliance.version,
                }
            return {
                "compliance": compliance_payload,
                "quota": {
                    "period": now.strftime("%Y-%m"),
                    "limits": {
                        "requests": quota.monthly_requests,
                        "tokens": quota.monthly_tokens,
                        "estimated_cost_usd": usd_json(quota.monthly_cost_usd),
                    },
                    "used": {
                        "requests": used_requests,
                        "tokens": used_tokens,
                        "estimated_cost_usd": usd_json(normalized_cost),
                    },
                    "remaining": {
                        "requests": max(0, quota.monthly_requests - used_requests),
                        "tokens": max(0, quota.monthly_tokens - used_tokens),
                        "estimated_cost_usd": usd_json(
                            max(Decimal("0"), quota.monthly_cost_usd - normalized_cost)
                        ),
                    },
                    "exceeded": (
                        used_requests >= quota.monthly_requests
                        or used_tokens >= quota.monthly_tokens
                        or normalized_cost >= quota.monthly_cost_usd
                    ),
                },
                "policy": {
                    "project_id": policy.project_id,
                    "version": policy.version,
                    "min_quality": policy.min_quality,
                    "max_cost_usd": policy.max_cost_usd,
                    "max_latency_ms": policy.max_latency_ms,
                    "allowed_tiers": json.loads(policy.allowed_tiers_json),
                    "allowed_providers": json.loads(policy.allowed_providers_json),
                },
            }

    def update_quota(
        self, project_id: str, monthly_requests: int, monthly_tokens: int,
        monthly_cost_usd: float, tenant_id: str | None = None,
    ) -> dict[str, Any]:
        if tenant_id:
            self._require_project_scope(tenant_id, project_id)
        with Session(self.engine) as session:
            quota = session.get(ProjectQuotaRecord, project_id)
            if quota is None:
                raise ValueError("Project quota not found.")
            quota.monthly_requests = monthly_requests
            quota.monthly_tokens = monthly_tokens
            quota.monthly_cost_usd = quantize_usd(monthly_cost_usd)
            session.commit()
        return self.quota_status(project_id, tenant_id)

    def get_policy(self, project_id: str, tenant_id: str | None = None) -> dict[str, Any]:
        if tenant_id:
            self._require_project_scope(tenant_id, project_id)
        with Session(self.engine) as session:
            row = session.get(ProjectPolicyRecord, project_id)
            if row is None:
                raise ValueError("Project policy not found.")
            return {"project_id": row.project_id, "version": row.version, "min_quality": row.min_quality, "max_cost_usd": row.max_cost_usd, "max_latency_ms": row.max_latency_ms, "allowed_tiers": json.loads(row.allowed_tiers_json), "allowed_providers": json.loads(row.allowed_providers_json)}

    def update_policy(
        self, project_id: str, policy: dict[str, Any], tenant_id: str | None = None
    ) -> dict[str, Any]:
        if tenant_id:
            self._require_project_scope(tenant_id, project_id)
        with Session(self.engine) as session:
            row = session.get(ProjectPolicyRecord, project_id)
            if row is None:
                raise ValueError("Project policy not found.")
            row.version += 1
            row.min_quality = policy["min_quality"]
            row.max_cost_usd = policy["max_cost_usd"]
            row.max_latency_ms = policy["max_latency_ms"]
            row.allowed_tiers_json = json.dumps(policy["allowed_tiers"])
            row.allowed_providers_json = json.dumps(policy["allowed_providers"])
            session.commit()
        return self.get_policy(project_id, tenant_id)

    def get_compliance(self, project_id: str, tenant_id: str | None = None) -> dict[str, Any] | None:
        if tenant_id and self.get_project(tenant_id, project_id) is None:
            return None
        with Session(self.engine) as session:
            row = session.get(ProjectComplianceRecord, project_id)
            if row is None:
                return None
            return {
                "project_id": row.project_id,
                "residency_region": row.residency_region,
                "auto_delete_days": row.auto_delete_days,
                "legal_hold": row.legal_hold,
                "data_classification": row.data_classification,
                "version": row.version,
            }

    def update_compliance(self, project_id: str, tenant_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self.get_project(tenant_id, project_id) is None:
            raise ValueError("Project not found")
        with Session(self.engine) as session:
            row = session.get(ProjectComplianceRecord, project_id)
            if row is None:
                row = ProjectComplianceRecord(project_id=project_id)
                session.add(row)
            row.residency_region = payload["residency_region"]
            row.auto_delete_days = payload["auto_delete_days"]
            row.legal_hold = payload["legal_hold"]
            row.data_classification = payload["data_classification"]
            row.version += 1
            session.commit()
        result = self.get_compliance(project_id, tenant_id)
        assert result is not None
        return result

    def reserve_rate_limit(self, project_id: str, now_epoch: float, window_seconds: int, limit: int, retry_count: int = 0) -> dict[str, Any]:
        window_start = int(now_epoch // window_seconds) * window_seconds
        with Session(self.engine) as session:
            result = session.execute(
                update(RateLimitBucketRecord)
                .where(
                    RateLimitBucketRecord.project_id == project_id,
                    RateLimitBucketRecord.window_start_epoch == window_start,
                    RateLimitBucketRecord.requests < limit,
                )
                .values(requests=RateLimitBucketRecord.requests + 1)
                .returning(RateLimitBucketRecord.requests)
            )
            used = result.scalar_one_or_none()
            if used is not None:
                session.commit()
                return {"allowed": True, "used": used, "limit": limit, "reset_epoch": window_start + window_seconds}
            row = session.get(RateLimitBucketRecord, (project_id, window_start))
            if row is not None:
                return {"allowed": False, "used": row.requests, "limit": limit, "reset_epoch": window_start + window_seconds}
            session.add(RateLimitBucketRecord(project_id=project_id, window_start_epoch=window_start, requests=1))
            try:
                session.commit()
                return {"allowed": True, "used": 1, "limit": limit, "reset_epoch": window_start + window_seconds}
            except IntegrityError:
                session.rollback()
        if retry_count >= 3:
            return {"allowed": False, "used": limit, "limit": limit, "reset_epoch": window_start + window_seconds}
        return self.reserve_rate_limit(project_id, now_epoch, window_seconds, limit, retry_count + 1)

    def record_usage(self, tenant_id: str, project_id: str, response: dict[str, Any]) -> None:
        baseline = response.get("baseline_comparison") or {}
        with Session(self.engine) as session:
            session.add(
                UsageMeterRecord(
                    tenant_id=tenant_id,
                    project_id=project_id,
                    run_id=response["run_id"],
                    tokens=response["total_input_tokens"] + response["total_output_tokens"],
                    estimated_cost_usd=quantize_usd(response["estimated_cost_usd"]),
                    baseline_cost_usd=quantize_usd(baseline.get("estimated_cost_usd", 0)),
                    successful=response["status"] == "COMPLETED",
                )
            )
            try:
                session.commit()
            except IntegrityError:
                session.rollback()

    def pass_outcomes(self, task_type: str, risk_level: str, tier: str) -> tuple[int, int]:
        with Session(self.engine) as session:
            outcomes = session.scalars(
                select(ModelAttemptRecord.passed)
                .join(RequestProfileRecord, RequestProfileRecord.run_id == ModelAttemptRecord.run_id)
                .where(
                    RequestProfileRecord.task_type == task_type,
                    RequestProfileRecord.risk_level == risk_level,
                    ModelAttemptRecord.tier == tier,
                    ModelAttemptRecord.error.is_(None),
                )
            ).all()
        return sum(outcomes), len(outcomes)

    def route_outcomes(
        self,
        tenant_id: str,
        project_id: str,
        signature_hash: str,
        behavior_version: str,
        now_epoch: float,
    ) -> dict[str, dict[str, int]]:
        with Session(self.engine) as session:
            rows = session.scalars(
                select(RouteOutcomeRecord).where(
                    RouteOutcomeRecord.tenant_id == tenant_id,
                    RouteOutcomeRecord.project_id == project_id,
                    RouteOutcomeRecord.signature_hash == signature_hash,
                    RouteOutcomeRecord.behavior_version == behavior_version,
                    RouteOutcomeRecord.expires_at_epoch > now_epoch,
                )
            ).all()
        outcomes: dict[str, dict[str, int]] = {}
        for row in rows:
            tier = outcomes.setdefault(
                row.tier,
                {"successes": 0, "deterministic_failures": 0, "total": 0},
            )
            tier["total"] += 1
            tier["successes"] += int(row.passed)
            tier["deterministic_failures"] += int(row.deterministic_failure)
        return outcomes

    def audit(
        self, tenant_id: str, project_id: str | None, actor: str, event_type: str, status: str, details: dict[str, Any]
    ) -> str:
        with self._audit_append_lock:
            return self._append_audit(
                tenant_id, project_id, actor, event_type, status, details
            )

    def _append_audit(
        self, tenant_id: str, project_id: str | None, actor: str, event_type: str, status: str, details: dict[str, Any]
    ) -> str:
        scope_key = audit_scope_key(tenant_id, project_id)
        for attempt in range(3):
            event_id = str(uuid4())
            created_at = datetime.now(timezone.utc)
            with Session(self.engine) as session:
                try:
                    head = session.scalar(
                        select(AuditChainHeadRecord)
                        .where(AuditChainHeadRecord.scope_key == scope_key)
                        .with_for_update()
                    )
                    sequence = head.latest_sequence + 1 if head else 1
                    previous_digest = head.latest_digest if head else AUDIT_GENESIS_DIGEST
                    digest = audit_event_digest(
                        event_id=event_id,
                        tenant_id=tenant_id,
                        project_id=project_id,
                        sequence=sequence,
                        previous_digest=previous_digest,
                        actor=actor,
                        event_type=event_type,
                        status=status,
                        details=details,
                        created_at=created_at,
                    )
                    session.add(
                        AuditEventRecord(
                            id=event_id,
                            tenant_id=tenant_id,
                            project_id=project_id,
                            actor=actor,
                            event_type=event_type,
                            status=status,
                            details_json=canonical_json(details),
                            scope_key=scope_key,
                            sequence=sequence,
                            previous_digest=previous_digest,
                            event_digest=digest,
                            chain_version=AUDIT_CHAIN_VERSION,
                            created_at=created_at,
                        )
                    )
                    if head is None:
                        session.add(
                            AuditChainHeadRecord(
                                scope_key=scope_key,
                                tenant_id=tenant_id,
                                project_id=project_id,
                                latest_sequence=sequence,
                                latest_digest=digest,
                                updated_at=created_at,
                            )
                        )
                    else:
                        head.latest_sequence = sequence
                        head.latest_digest = digest
                        head.updated_at = created_at
                    session.commit()
                    return event_id
                except IntegrityError:
                    session.rollback()
            if attempt == 2:
                raise RuntimeError("Audit chain append failed after concurrent updates.")
        raise AssertionError("unreachable")

    def verify_audit_chain(self, tenant_id: str, project_id: str | None) -> dict[str, Any]:
        with self._audit_append_lock:
            return self._verify_audit_chain(tenant_id, project_id)

    def _verify_audit_chain(self, tenant_id: str, project_id: str | None) -> dict[str, Any]:
        scope_key = audit_scope_key(tenant_id, project_id)
        with Session(self.engine) as session:
            statement = select(AuditEventRecord).where(
                AuditEventRecord.tenant_id == tenant_id,
                AuditEventRecord.project_id == project_id,
            )
            all_rows = session.scalars(statement).all()
            rows = sorted(
                (row for row in all_rows if row.chain_version == AUDIT_CHAIN_VERSION),
                key=lambda row: row.sequence if row.sequence is not None else -1,
            )
            head = session.get(AuditChainHeadRecord, scope_key)

        errors: list[str] = []
        previous_digest = AUDIT_GENESIS_DIGEST
        for expected_sequence, row in enumerate(rows, start=1):
            if row.scope_key != scope_key:
                errors.append(f"event {row.id} has an invalid scope key")
            if row.sequence != expected_sequence:
                errors.append(f"event {row.id} has sequence {row.sequence}; expected {expected_sequence}")
            if row.previous_digest != previous_digest:
                errors.append(f"event {row.id} has an invalid previous digest")
            try:
                details = json.loads(row.details_json)
                expected_digest = audit_event_digest(
                    event_id=row.id,
                    tenant_id=row.tenant_id,
                    project_id=row.project_id,
                    sequence=row.sequence or 0,
                    previous_digest=row.previous_digest or "",
                    actor=row.actor,
                    event_type=row.event_type,
                    status=row.status,
                    details=details,
                    created_at=row.created_at,
                )
            except (TypeError, ValueError, json.JSONDecodeError):
                errors.append(f"event {row.id} has invalid canonical data")
                expected_digest = ""
            if row.event_digest != expected_digest:
                errors.append(f"event {row.id} digest mismatch")
            previous_digest = row.event_digest or ""

        if rows and head is None:
            errors.append("audit chain head is missing")
        elif not rows and head is not None:
            errors.append("audit chain events are missing")
        elif rows and head and (
            head.latest_sequence != len(rows) or head.latest_digest != rows[-1].event_digest
        ):
            errors.append("audit chain head does not match the latest event")

        legacy_count = len(all_rows) - len(rows)
        return {
            "valid": not errors,
            "scope_key": scope_key,
            "verified_events": len(rows),
            "legacy_unverified_events": legacy_count,
            "latest_sequence": head.latest_sequence if head else 0,
            "latest_digest": head.latest_digest if head else None,
            "errors": errors,
        }

    def list_audit_events(self, tenant_id: str, project_id: str | None, limit: int = 100) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            statement = select(AuditEventRecord).where(AuditEventRecord.tenant_id == tenant_id)
            if project_id:
                statement = statement.where(AuditEventRecord.project_id == project_id)
            rows = session.scalars(statement.order_by(AuditEventRecord.created_at.desc()).limit(limit)).all()
            return [{"id": row.id, "project_id": row.project_id, "actor": row.actor, "event_type": row.event_type, "status": row.status, "details": json.loads(row.details_json), "sequence": row.sequence, "event_digest": row.event_digest, "chain_version": row.chain_version, "created_at": row.created_at.isoformat()} for row in rows]

    def billing_export(self, tenant_id: str, project_id: str | None = None) -> dict[str, Any]:
        with Session(self.engine) as session:
            statement = select(UsageMeterRecord).where(UsageMeterRecord.tenant_id == tenant_id)
            if project_id:
                statement = statement.where(UsageMeterRecord.project_id == project_id)
            rows = session.scalars(statement.order_by(UsageMeterRecord.created_at)).all()
            estimated_cost = sum_usd(row.estimated_cost_usd for row in rows)
            baseline_cost = sum_usd(row.baseline_cost_usd for row in rows)
            return {
                "currency": "USD",
                "authoritative_billing": False,
                "requests": len(rows),
                "tokens": sum(row.tokens for row in rows),
                "estimated_cost_usd": usd_json(estimated_cost),
                "baseline_estimated_cost_usd": usd_json(baseline_cost),
                "estimated_savings_usd": usd_json(baseline_cost - estimated_cost),
                "items": [{"run_id": row.run_id, "project_id": row.project_id, "tokens": row.tokens, "estimated_cost_usd": usd_json(row.estimated_cost_usd), "baseline_estimated_cost_usd": usd_json(row.baseline_cost_usd), "successful": row.successful, "created_at": row.created_at.isoformat()} for row in rows],
            }

    def import_provider_invoice(self, tenant_id: str, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        record_id = str(uuid4())
        with Session(self.engine) as session:
            existing = session.scalar(select(ProviderInvoiceRecord).where(ProviderInvoiceRecord.tenant_id == tenant_id, ProviderInvoiceRecord.provider == payload["provider"], ProviderInvoiceRecord.invoice_id == payload["invoice_id"]))
            if existing is not None:
                return {"id": existing.id, "invoice_id": existing.invoice_id, "imported": False}
            run_ids = {item["run_id"] for item in payload["items"]}
            valid_runs = set(session.scalars(select(RunRecord.id).where(RunRecord.tenant_id == tenant_id, RunRecord.project_id == project_id, RunRecord.id.in_(run_ids))).all())
            if valid_runs != run_ids:
                raise ValueError("Invoice items contain unknown or cross-tenant run IDs.")
            session.add(ProviderInvoiceRecord(id=record_id, tenant_id=tenant_id, project_id=project_id, provider=payload["provider"], invoice_id=payload["invoice_id"], currency=payload["currency"], period_start=payload["period_start"], period_end=payload["period_end"]))
            for item in payload["items"]:
                session.add(ProviderInvoiceItemRecord(id=str(uuid4()), invoice_record_id=record_id, run_id=item["run_id"], amount_usd=quantize_usd(item["amount_usd"]), input_tokens=item["input_tokens"], output_tokens=item["output_tokens"]))
            session.commit()
        return {"id": record_id, "invoice_id": payload["invoice_id"], "imported": True}

    def billing_reconciliation(self, tenant_id: str, project_id: str) -> dict[str, Any]:
        with Session(self.engine) as session:
            usage = session.scalars(select(UsageMeterRecord).where(UsageMeterRecord.tenant_id == tenant_id, UsageMeterRecord.project_id == project_id)).all()
            invoices = session.scalars(select(ProviderInvoiceRecord).where(ProviderInvoiceRecord.tenant_id == tenant_id, ProviderInvoiceRecord.project_id == project_id)).all()
            invoice_ids = [invoice.id for invoice in invoices]
            items = session.scalars(select(ProviderInvoiceItemRecord).where(ProviderInvoiceItemRecord.invoice_record_id.in_(invoice_ids))).all() if invoice_ids else []
        billed_by_run = {item.run_id: item for item in items}
        rows = []
        for row in usage:
            item = billed_by_run.get(row.run_id)
            rows.append({"run_id": row.run_id, "estimated_cost_usd": usd_json(row.estimated_cost_usd), "provider_billed_cost_usd": usd_json(item.amount_usd) if item else None, "estimated_tokens": row.tokens, "provider_billed_tokens": item.input_tokens + item.output_tokens if item else None, "matched": item is not None})
        matched = sum(item["matched"] for item in rows)
        return {"currency": "USD", "authoritative_invoice_present": bool(invoices), "matched_runs": matched, "unmatched_runs": len(rows) - matched, "estimated_total_usd": usd_json(sum_usd(row.estimated_cost_usd for row in usage)), "provider_billed_total_usd": usd_json(sum_usd(item.amount_usd for item in items)), "items": rows}

    def get_replay_input(self, run_id: str, project_id: str) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(RunInputRecord, run_id)
            if row is None or row.project_id != project_id:
                return None
            return json.loads(row.request_json)

    def save_replay(
        self, project_id: str, original_run_id: str, replay_run_id: str | None,
        mode: str, cost_delta_usd: float, quality_delta: float,
        *, tenant_id: str = "demo-tenant", details: dict[str, Any] | None = None,
    ) -> str:
        replay_id = str(uuid4())
        with Session(self.engine) as session:
            session.add(
                ReplayRecord(
                    id=replay_id,
                    tenant_id=tenant_id,
                    project_id=project_id,
                    original_run_id=original_run_id,
                    replay_run_id=replay_run_id,
                    mode=mode,
                    cost_delta_usd=cost_delta_usd,
                    quality_delta=quality_delta,
                    details_json=json.dumps(details or {}),
                )
            )
            session.commit()
        return replay_id

    def list_replays(self, tenant_id: str, project_id: str, limit: int = 100) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            rows = session.scalars(select(ReplayRecord).where(ReplayRecord.tenant_id == tenant_id, ReplayRecord.project_id == project_id).order_by(ReplayRecord.created_at.desc()).limit(limit)).all()
            return [{"id": row.id, "original_run_id": row.original_run_id, "replay_run_id": row.replay_run_id, "mode": row.mode, "cost_delta_usd": row.cost_delta_usd, "quality_delta": row.quality_delta, "details": json.loads(row.details_json), "created_at": row.created_at.isoformat()} for row in rows]

    def create_experiment(self, tenant_id: str, project_id: str, name: str, arms: list[dict[str, Any]]) -> dict[str, Any]:
        row = ExperimentRecord(id=str(uuid4()), tenant_id=tenant_id, project_id=project_id, name=name, status="DRAFT", arms_json=json.dumps(arms, sort_keys=True), allocation_salt=secrets.token_hex(32), fallback_arm=next(arm["name"] for arm in arms if arm["control"]))
        with Session(self.engine) as session:
            session.add(row)
            session.commit()
            return self._experiment_payload(row)

    def get_experiment(self, experiment_id: str, tenant_id: str, project_id: str, *, include_secret: bool = False) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(ExperimentRecord, experiment_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id:
                return None
            return self._experiment_payload(row, include_secret=include_secret)

    def transition_experiment(self, experiment_id: str, tenant_id: str, project_id: str, target_status: str, reason: str) -> dict[str, Any] | None:
        allowed = {("DRAFT", "RUNNING"), ("RUNNING", "STOPPED"), ("RUNNING", "ROLLED_BACK"), ("STOPPED", "ROLLED_BACK")}
        with Session(self.engine) as session:
            row = session.get(ExperimentRecord, experiment_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id:
                return None
            if (row.status, target_status) not in allowed:
                raise ValueError(f"Experiment cannot transition from {row.status} to {target_status}.")
            row.status = target_status
            row.decision_reason = reason
            if target_status == "ROLLED_BACK":
                row.allocation_salt = secrets.token_hex(32)
                pending = session.scalars(select(ExperimentAssignmentRecord).where(ExperimentAssignmentRecord.experiment_id == experiment_id, ExperimentAssignmentRecord.execution_status == "PENDING")).all()
                for assignment in pending:
                    assignment.execution_status = "ROLLED_BACK"
            row.updated_at = datetime.now(timezone.utc)
            session.commit()
            return self._experiment_payload(row)

    def reserve_experiment_assignment(self, *, experiment_id: str, tenant_id: str, project_id: str, assignment_key_hash: str, arm_name: str, bucket: int, hash_algorithm: str) -> tuple[dict[str, Any], bool]:
        with Session(self.engine) as session:
            existing = session.scalar(select(ExperimentAssignmentRecord).where(ExperimentAssignmentRecord.experiment_id == experiment_id, ExperimentAssignmentRecord.assignment_key_hash == assignment_key_hash, ExperimentAssignmentRecord.tenant_id == tenant_id, ExperimentAssignmentRecord.project_id == project_id))
            if existing is not None:
                return self._assignment_payload(existing), False
            row = ExperimentAssignmentRecord(id=str(uuid4()), experiment_id=experiment_id, tenant_id=tenant_id, project_id=project_id, assignment_key_hash=assignment_key_hash, arm_name=arm_name, bucket=bucket, hash_algorithm=hash_algorithm, execution_status="PENDING")
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                existing = session.scalar(select(ExperimentAssignmentRecord).where(ExperimentAssignmentRecord.experiment_id == experiment_id, ExperimentAssignmentRecord.assignment_key_hash == assignment_key_hash))
                if existing is None:
                    raise
                return self._assignment_payload(existing), False
            return self._assignment_payload(row), True

    def complete_experiment_assignment(self, assignment_id: str, tenant_id: str, project_id: str, run_id: str | None, outcome: dict[str, Any], status: str = "COMPLETED") -> None:
        with Session(self.engine) as session:
            row = session.get(ExperimentAssignmentRecord, assignment_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id:
                raise ValueError("Experiment assignment was not found.")
            row.run_id = run_id
            row.outcome_json = json.dumps(outcome)
            row.execution_status = status
            session.commit()

    def experiment_summary(self, experiment_id: str, tenant_id: str, project_id: str) -> dict[str, Any] | None:
        experiment = self.get_experiment(experiment_id, tenant_id, project_id)
        if experiment is None:
            return None
        with Session(self.engine) as session:
            rows = session.scalars(select(ExperimentAssignmentRecord).where(ExperimentAssignmentRecord.experiment_id == experiment_id, ExperimentAssignmentRecord.tenant_id == tenant_id, ExperimentAssignmentRecord.project_id == project_id)).all()
        summaries = {}
        for arm in experiment["arms"]:
            arm_rows = [row for row in rows if row.arm_name == arm["name"]]
            outcomes = [json.loads(row.outcome_json) for row in arm_rows if row.outcome_json]
            summaries[arm["name"]] = {"assignments": len(arm_rows), "completed": len(outcomes), "successful": sum(item.get("status") == "COMPLETED" for item in outcomes), "average_estimated_cost_usd": round(sum(float(item.get("estimated_cost_usd", 0)) for item in outcomes) / len(outcomes), 8) if outcomes else 0, "average_quality_score": round(sum(float(item.get("quality_score", 0)) for item in outcomes) / len(outcomes), 4) if outcomes else 0, "average_latency_ms": round(sum(float(item.get("latency_ms", 0)) for item in outcomes) / len(outcomes), 2) if outcomes else 0}
        return {**experiment, "assignment_count": len(rows), "arms_summary": summaries, "statistical_significance": None, "winner_arm": None}

    def create_routing_policy_proposal(self, tenant_id: str, project_id: str, experiment_id: str, strategy: str, evidence: dict[str, Any], max_quality_regression: float) -> dict[str, Any]:
        policy_id = str(uuid4())
        evidence_json = json.dumps(evidence, sort_keys=True, separators=(",", ":"))
        with Session(self.engine) as session:
            active = session.scalar(select(LearnedRoutingPolicyRecord).where(LearnedRoutingPolicyRecord.tenant_id == tenant_id, LearnedRoutingPolicyRecord.project_id == project_id, LearnedRoutingPolicyRecord.status == "ACTIVE"))
            row = LearnedRoutingPolicyRecord(id=policy_id, tenant_id=tenant_id, project_id=project_id, experiment_id=experiment_id, strategy=strategy, evidence_json=evidence_json, evidence_sha256=hashlib.sha256(evidence_json.encode()).hexdigest(), max_quality_regression=max_quality_regression, parent_policy_id=active.id if active else None)
            session.add(row)
            session.commit()
            return self._routing_policy_payload(row)

    def get_routing_policy(self, policy_id: str, tenant_id: str, project_id: str) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(LearnedRoutingPolicyRecord, policy_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id:
                return None
            return self._routing_policy_payload(row)

    def get_active_routing_policy(self, tenant_id: str, project_id: str) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.scalar(select(LearnedRoutingPolicyRecord).where(LearnedRoutingPolicyRecord.tenant_id == tenant_id, LearnedRoutingPolicyRecord.project_id == project_id, LearnedRoutingPolicyRecord.status == "ACTIVE"))
            return self._routing_policy_payload(row) if row else None

    def promote_routing_policy(self, policy_id: str, tenant_id: str, project_id: str) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(LearnedRoutingPolicyRecord, policy_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id or row.status != "PROPOSED":
                return None
            if hashlib.sha256(row.evidence_json.encode()).hexdigest() != row.evidence_sha256:
                return None
            evidence = json.loads(row.evidence_json)
            if float(evidence.get("quality_regression", 1)) > row.max_quality_regression:
                return None
            current = session.scalars(select(LearnedRoutingPolicyRecord).where(LearnedRoutingPolicyRecord.tenant_id == tenant_id, LearnedRoutingPolicyRecord.project_id == project_id, LearnedRoutingPolicyRecord.status == "ACTIVE")).all()
            for active in current:
                active.status = "SUPERSEDED"
            row.status = "ACTIVE"
            row.promoted_at = datetime.now(timezone.utc)
            session.commit()
            return self._routing_policy_payload(row)

    def rollback_routing_policy(self, policy_id: str, tenant_id: str, project_id: str, reason: str) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(LearnedRoutingPolicyRecord, policy_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id or row.status not in {"ACTIVE", "PAUSED"}:
                return None
            row.status = "ROLLED_BACK"
            evidence = json.loads(row.evidence_json)
            evidence["rollback_reason"] = reason
            row.evidence_json = json.dumps(evidence)
            if row.parent_policy_id:
                parent = session.get(LearnedRoutingPolicyRecord, row.parent_policy_id)
                if parent is not None:
                    parent.status = "ACTIVE"
            session.commit()
            return self._routing_policy_payload(row)

    def pause_routing_policy(self, policy_id: str, tenant_id: str, project_id: str, reason: str) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(LearnedRoutingPolicyRecord, policy_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id or row.status != "ACTIVE":
                return None
            row.status = "PAUSED"
            evidence = json.loads(row.evidence_json)
            evidence["pause_reason"] = reason
            row.evidence_json = json.dumps(evidence)
            session.commit()
            return self._routing_policy_payload(row)

    @staticmethod
    def _routing_policy_payload(row: LearnedRoutingPolicyRecord) -> dict[str, Any]:
        evidence_valid = hashlib.sha256(row.evidence_json.encode()).hexdigest() == row.evidence_sha256
        return {"id": row.id, "project_id": row.project_id, "experiment_id": row.experiment_id, "strategy": row.strategy, "status": row.status, "evidence": json.loads(row.evidence_json), "evidence_valid": evidence_valid, "max_quality_regression": row.max_quality_regression, "parent_policy_id": row.parent_policy_id, "created_at": row.created_at.isoformat(), "promoted_at": row.promoted_at.isoformat() if row.promoted_at else None}

    @staticmethod
    def _experiment_payload(row: ExperimentRecord, *, include_secret: bool = False) -> dict[str, Any]:
        payload = {"id": row.id, "project_id": row.project_id, "name": row.name, "status": row.status, "arms": json.loads(row.arms_json), "fallback_arm": row.fallback_arm, "decision_reason": row.decision_reason, "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat()}
        if include_secret:
            payload["allocation_salt"] = row.allocation_salt
        return payload

    @staticmethod
    def _assignment_payload(row: ExperimentAssignmentRecord) -> dict[str, Any]:
        return {"id": row.id, "experiment_id": row.experiment_id, "arm_name": row.arm_name, "bucket": row.bucket, "hash_algorithm": row.hash_algorithm, "run_id": row.run_id, "execution_status": row.execution_status, "outcome": json.loads(row.outcome_json) if row.outcome_json else None, "assigned_at": row.assigned_at.isoformat()}

    def create_webhook(
        self, tenant_id: str, project_id: str, url: str, event_types: list[str]
    ) -> dict[str, Any]:
        webhook_id = str(uuid4())
        with Session(self.engine) as session:
            session.add(WebhookSubscriptionRecord(id=webhook_id, tenant_id=tenant_id, project_id=project_id, url=url, event_types_json=json.dumps(sorted(set(event_types)))))
            session.commit()
        return {"id": webhook_id, "project_id": project_id, "url": url, "event_types": sorted(set(event_types)), "active": True}

    def list_webhooks(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            rows = session.scalars(select(WebhookSubscriptionRecord).where(WebhookSubscriptionRecord.tenant_id == tenant_id, WebhookSubscriptionRecord.project_id == project_id)).all()
            return [{"id": row.id, "project_id": row.project_id, "url": row.url, "event_types": json.loads(row.event_types_json), "active": row.active, "created_at": row.created_at.isoformat()} for row in rows]

    def enqueue_event(self, tenant_id: str, project_id: str, event_type: str, payload: dict[str, Any]) -> str:
        event_id = str(uuid4())
        with Session(self.engine) as session:
            session.add(OutboundEventRecord(id=event_id, tenant_id=tenant_id, project_id=project_id, event_type=event_type, payload_json=json.dumps(payload)))
            subscriptions = session.scalars(select(WebhookSubscriptionRecord).where(WebhookSubscriptionRecord.tenant_id == tenant_id, WebhookSubscriptionRecord.project_id == project_id, WebhookSubscriptionRecord.active.is_(True))).all()
            for webhook in subscriptions:
                if event_type in json.loads(webhook.event_types_json):
                    session.add(WebhookDeliveryRecord(id=str(uuid4()), event_id=event_id, webhook_id=webhook.id, tenant_id=tenant_id, project_id=project_id, idempotency_key=hashlib.sha256(f"{event_id}:{webhook.id}".encode()).hexdigest()))
            session.commit()
        return event_id

    def list_events(self, tenant_id: str, project_id: str, limit: int = 100) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            rows = session.scalars(select(OutboundEventRecord).where(OutboundEventRecord.tenant_id == tenant_id, OutboundEventRecord.project_id == project_id).order_by(OutboundEventRecord.created_at.desc()).limit(limit)).all()
            return [{"id": row.id, "event_type": row.event_type, "payload": json.loads(row.payload_json), "status": row.status, "created_at": row.created_at.isoformat()} for row in rows]

    def claim_webhook_deliveries(self, worker_id: str, now_epoch: float, lease_seconds: int, limit: int = 10) -> list[dict[str, Any]]:
        claimed: list[dict[str, Any]] = []
        with Session(self.engine) as session:
            candidates = session.scalars(select(WebhookDeliveryRecord).where(WebhookDeliveryRecord.status.in_(["pending", "retry"]), WebhookDeliveryRecord.next_retry_epoch <= now_epoch).order_by(WebhookDeliveryRecord.created_at).limit(limit)).all()
            for row in candidates:
                result = session.execute(update(WebhookDeliveryRecord).where(WebhookDeliveryRecord.id == row.id, WebhookDeliveryRecord.status.in_(["pending", "retry"]), (WebhookDeliveryRecord.claimed_until_epoch.is_(None) | (WebhookDeliveryRecord.claimed_until_epoch <= now_epoch))).values(status="claimed", claimed_by=worker_id, claimed_until_epoch=now_epoch + lease_seconds))
                if result.rowcount != 1:
                    continue
                event = session.get(OutboundEventRecord, row.event_id)
                webhook = session.get(WebhookSubscriptionRecord, row.webhook_id)
                if event and webhook:
                    claimed.append({"id": row.id, "event_id": event.id, "webhook_id": webhook.id, "tenant_id": row.tenant_id, "project_id": row.project_id, "url": webhook.url, "event_type": event.event_type, "payload": json.loads(event.payload_json), "idempotency_key": row.idempotency_key, "attempt_count": row.attempt_count})
            session.commit()
        return claimed

    def finish_webhook_delivery(self, delivery_id: str, *, delivered: bool, retryable: bool, now_epoch: float, max_attempts: int, status_code: int | None, error: str | None) -> str:
        with Session(self.engine) as session:
            row = session.get(WebhookDeliveryRecord, delivery_id)
            if row is None:
                raise ValueError("Webhook delivery was not found.")
            row.attempt_count += 1
            row.last_status_code = status_code
            row.error = error
            row.claimed_by = None
            row.claimed_until_epoch = None
            if delivered:
                row.status = "delivered"
            elif retryable and row.attempt_count < max_attempts:
                row.status = "retry"
                row.next_retry_epoch = now_epoch + min(3600, 2 ** row.attempt_count)
            else:
                row.status = "dlq"
            session.commit()
            return row.status

    def enqueue_review(self, tenant_id: str, project_id: str, run_id: str, reason: str, content: dict[str, Any]) -> str:
        review_id = str(uuid4())
        with Session(self.engine) as session:
            session.add(HumanReviewRecord(id=review_id, tenant_id=tenant_id, project_id=project_id, source_run_id=run_id, reason=reason, content_json=json.dumps(content)))
            session.commit()
        return review_id

    def list_reviews(self, tenant_id: str, project_id: str, status: str | None = None) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            statement = select(HumanReviewRecord).where(HumanReviewRecord.tenant_id == tenant_id, HumanReviewRecord.project_id == project_id)
            if status:
                statement = statement.where(HumanReviewRecord.status == status)
            rows = session.scalars(statement.order_by(HumanReviewRecord.created_at)).all()
            return [{"id": row.id, "source_run_id": row.source_run_id, "reason": row.reason, "content": json.loads(row.content_json), "status": row.status, "claimed_by": row.claimed_by, "resolution": row.resolution} for row in rows]

    def claim_review(self, review_id: str, tenant_id: str, project_id: str, reviewer: str, now_epoch: float, lease_seconds: int = 300) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            result = session.execute(update(HumanReviewRecord).where(HumanReviewRecord.id == review_id, HumanReviewRecord.tenant_id == tenant_id, HumanReviewRecord.project_id == project_id, HumanReviewRecord.status == "pending", (HumanReviewRecord.claimed_until_epoch.is_(None) | (HumanReviewRecord.claimed_until_epoch <= now_epoch))).values(status="claimed", claimed_by=reviewer, claimed_until_epoch=now_epoch + lease_seconds))
            session.commit()
            if result.rowcount != 1:
                return None
        return next((item for item in self.list_reviews(tenant_id, project_id) if item["id"] == review_id), None)

    def resolve_review(self, review_id: str, tenant_id: str, project_id: str, reviewer: str, resolution: str, notes: str) -> bool:
        with Session(self.engine) as session:
            row = session.get(HumanReviewRecord, review_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id or row.status != "claimed" or row.claimed_by != reviewer:
                return False
            row.status = "resolved"
            row.resolution = resolution
            row.resolution_notes = notes
            row.resolved_at = datetime.now(timezone.utc)
            session.commit()
            return True

    def save(self, payload: dict[str, Any]) -> None:
        retention_mode = payload.pop("_retention_mode", "metadata_only")
        payload = apply_retention(payload, retention_mode)
        request_snapshot = payload.pop("_request_payload", None)
        route_outcome_signature = payload.pop("_route_outcome_signature", None)
        route_behavior_version = payload.pop("_route_behavior_version", None)
        route_outcome_expires_at = payload.pop("_route_outcome_expires_at", None)
        attempts = payload["attempts"]
        with Session(self.engine) as session:
            session.add(
                RunRecord(
                    id=payload["run_id"],
                    tenant_id=payload.get("tenant_id") or "demo-tenant",
                    project_id=payload.get("project_id") or "demo-project",
                    status=payload["status"],
                    task_type=payload["profile"]["task_type"],
                    prompt_preview=payload.pop("_prompt_preview"),
                    selected_model=attempts[-1]["model_id"] if attempts else None,
                    attempt_count=len(attempts),
                    total_input_tokens=payload["total_input_tokens"],
                    total_output_tokens=payload["total_output_tokens"],
                    estimated_cost_usd=payload["estimated_cost_usd"],
                    latency_ms=payload["latency_ms"],
                    quality_score=payload["quality_score"],
                    cache_hit=payload.get("cache_hit", False),
                    response_json=json.dumps(payload),
                )
            )
            profile = payload["profile"]
            session.add(
                RequestProfileRecord(
                    run_id=payload["run_id"],
                    task_type=profile["task_type"],
                    complexity=profile["complexity"],
                    risk_level=profile["risk_level"],
                    profile_json=json.dumps(profile),
                )
            )
            if request_snapshot is not None:
                session.add(
                    RunInputRecord(
                        run_id=payload["run_id"],
                        project_id=payload.get("project_id") or "demo-project",
                        retention_mode=retention_mode,
                        request_json=json.dumps(request_snapshot),
                    )
                )
            if attempts:
                session.execute(
                    insert(ModelAttemptRecord),
                    [
                        {
                            "run_id": payload["run_id"],
                            "ordinal": attempt["attempt"],
                            "model_id": attempt["model_id"],
                            "tier": attempt["tier"],
                            "passed": attempt["passed"],
                            "error": attempt.get("error"),
                            "input_tokens": attempt["input_tokens"],
                            "output_tokens": attempt["output_tokens"],
                            "estimated_cost_usd": attempt["estimated_cost_usd"],
                            "latency_ms": attempt["latency_ms"],
                            "answer_json": json.dumps(attempt.get("answer")),
                        }
                        for attempt in attempts
                    ],
                )
                session.execute(
                    insert(TokenUsageRecord),
                    [
                        {
                            "run_id": payload["run_id"],
                            "attempt_ordinal": attempt["attempt"],
                            "input_tokens": attempt["input_tokens"],
                            "output_tokens": attempt["output_tokens"],
                        }
                        for attempt in attempts
                    ],
                )
                verification_rows = [
                    {
                    "run_id": payload["run_id"],
                    "attempt_ordinal": attempt["attempt"],
                    "evaluator": result["evaluator"],
                    "evaluator_version": result.get("evaluator_version", "1.0"),
                    "score": result["score"],
                    "threshold": result["threshold"],
                    "passed": result["passed"],
                    "deterministic": result["deterministic"],
                    "mandatory": result.get("mandatory", True),
                    "reason": result["reason"],
                    }
                    for attempt in attempts
                    for result in attempt["verification"]
                ]
                if verification_rows:
                    session.execute(insert(VerificationRecord), verification_rows)
                if (
                    route_outcome_signature
                    and route_behavior_version
                    and route_outcome_expires_at is not None
                ):
                    route_outcome_rows = [
                            {
                                "id": str(uuid4()),
                                "tenant_id": payload.get("tenant_id") or "demo-tenant",
                                "project_id": payload.get("project_id") or "demo-project",
                                "signature_hash": route_outcome_signature,
                                "behavior_version": route_behavior_version,
                                "run_id": payload["run_id"],
                                "attempt_ordinal": attempt["attempt"],
                                "model_id": attempt["model_id"],
                                "tier": attempt["tier"],
                                "passed": attempt["passed"],
                                "deterministic_failure": (
                                    not attempt["passed"]
                                    and attempt.get("error") is None
                                    and any(
                                        result.get("mandatory", True)
                                        and result.get("deterministic", False)
                                        and not result["passed"]
                                        for result in attempt["verification"]
                                    )
                                ),
                                "failed_evaluators_json": json.dumps(sorted(
                                    result["evaluator"]
                                    for result in attempt["verification"]
                                    if result.get("mandatory", True) and not result["passed"]
                                )),
                                "context_variant": attempt.get("context_variant", "original"),
                                "estimated_cost_usd": quantize_usd(
                                    attempt["estimated_cost_usd"]
                                ),
                                "expires_at_epoch": route_outcome_expires_at,
                            }
                            for attempt in attempts
                            if attempt.get("error") is None
                        ]
                    if route_outcome_rows:
                        session.execute(insert(RouteOutcomeRecord), route_outcome_rows)
            trace_rows = [
                {
                    "run_id": payload["run_id"],
                    "ordinal": ordinal,
                    "state": event["state"],
                    "detail": event["detail"],
                }
                for ordinal, event in enumerate(payload["trace"], start=1)
            ]
            if trace_rows:
                session.execute(insert(RunEventRecord), trace_rows)
            optimization = payload.get("context_optimization")
            if optimization:
                session.add(OptimizationPlanRecord(
                    run_id=payload["run_id"],
                    optimizer_id=optimization.get("optimizer_id", "builtin-legacy"),
                    optimizer_version=optimization.get("optimizer_version", "1.0"),
                    strategy=optimization["method"],
                    compression_level=optimization.get("compression_level", "balanced"),
                    information_risk=optimization.get("estimated_information_risk", 0),
                    skip_reason=optimization.get("skip_reason"),
                    plan_json=json.dumps({
                        "execution_plan_id": (payload.get("execution_plan") or {}).get("plan_id"),
                        "changed": optimization["changed"],
                        "cache_stable": optimization.get("cache_stable", True),
                    }),
                ))
                session.add(CompressionResultRecord(
                    run_id=payload["run_id"],
                    compression_id=optimization.get("compression_id"),
                    original_tokens=optimization["original_estimated_tokens"],
                    optimized_tokens=optimization["optimized_estimated_tokens"],
                    tokens_saved=optimization["estimated_tokens_saved"],
                    reduction_percent=optimization["estimated_reduction_percent"],
                    duration_ms=0,
                    reversible=optimization["reversible"],
                    metric_source=optimization["metric_source"],
                    retrieval_policy=optimization["retrieval_policy"],
                ))
            execution_plan = payload.get("execution_plan")
            if execution_plan:
                session.add(ExecutionPlanRecord(
                    run_id=payload["run_id"],
                    plan_id=execution_plan["plan_id"],
                    context_variant=execution_plan["context_variant"],
                    model_id=execution_plan["model_id"],
                    provider=execution_plan["provider"],
                    max_output_tokens=execution_plan["max_output_tokens"],
                    expected_cost_usd=execution_plan["expected_total_cost_usd"],
                    expected_success_probability=execution_plan["expected_success_probability"],
                    plan_json=json.dumps(execution_plan),
                ))
            for ordinal, action in enumerate(payload.get("recovery_actions", []), start=1):
                session.add(RecoveryActionRecord(
                    run_id=payload["run_id"],
                    ordinal=ordinal,
                    action=action["action"],
                    attribution=action["attribution"],
                    confidence=action["confidence"],
                    parent_attempt=action.get("parent_attempt"),
                    details_json=json.dumps(action),
                ))
            session.commit()

    def sync_models(self, models: list[dict[str, Any]]) -> None:
        with Session(self.engine) as session:
            for model in models:
                row = session.get(ModelSnapshotRecord, model["model_id"])
                if row is None:
                    row = ModelSnapshotRecord(
                        model_id=model["model_id"], provider=model["provider"], tier=model["tier"], healthy=model["healthy"], config_json="{}"
                    )
                    session.add(row)
                row.provider = model["provider"]
                row.tier = model["tier"]
                row.healthy = model["healthy"]
                row.config_json = json.dumps(model)
            session.commit()

    def save_benchmark(self, payload: dict[str, Any]) -> None:
        with Session(self.engine) as session:
            session.add(
                BenchmarkExecutionRecord(
                    id=payload["benchmark_id"],
                    dataset_id=payload["dataset_id"],
                    dataset_version=payload["dataset_version"],
                    fixture_count=payload["fixture_count"],
                    summary_json=json.dumps(payload["results"]),
                )
            )
            for item in payload["items"]:
                session.add(
                    BenchmarkItemRecord(
                        benchmark_id=payload["benchmark_id"],
                        strategy=item["strategy"],
                        fixture_id=item["fixture_id"],
                        task_type=item["task_type"],
                        passed=item["passed"],
                        quality_score=item["quality_score"],
                        estimated_cost_usd=item["estimated_cost_usd"],
                        tokens=item["tokens"],
                        latency_ms=item["latency_ms"],
                    )
                )
            session.commit()

    def list_runs(
        self, limit: int = 50, task_type: str | None = None, status: str | None = None,
        project_id: str | None = None,
    ) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            statement = select(RunRecord)
            if task_type:
                statement = statement.where(RunRecord.task_type == task_type)
            if status:
                statement = statement.where(RunRecord.status == status)
            if project_id:
                statement = statement.where(RunRecord.project_id == project_id)
            rows = session.scalars(statement.order_by(RunRecord.created_at.desc()).limit(limit)).all()
            results = []
            for row in rows:
                payload = json.loads(row.response_json)
                payload["created_at"] = row.created_at.isoformat()
                payload["prompt_preview"] = row.prompt_preview
                results.append(payload)
            return results

    def get_run(self, run_id: str, project_id: str | None = None) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(RunRecord, run_id)
            if row and project_id and row.project_id != project_id:
                return None
            return json.loads(row.response_json) if row else None

    def get_cached(self, key_hash: str, now_epoch: float) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(CacheRecord, key_hash)
            if row is None or row.expires_at_epoch <= now_epoch:
                if row is not None:
                    session.delete(row)
                    session.commit()
                return None
            row.hit_count += 1
            session.commit()
            return {"source_run_id": row.source_run_id, "response": json.loads(row.response_json)}

    def put_cached(
        self, key_hash: str, source_run_id: str, response: dict[str, Any], expires_at_epoch: float
    ) -> None:
        with Session(self.engine) as session:
            row = session.get(CacheRecord, key_hash)
            if row is None:
                row = CacheRecord(key_hash=key_hash, source_run_id=source_run_id, response_json="{}", expires_at_epoch=expires_at_epoch)
                session.add(row)
            row.source_run_id = source_run_id
            row.response_json = json.dumps(response)
            row.expires_at_epoch = expires_at_epoch
            session.commit()

    def semantic_cache_candidates(
        self, tenant_id: str, project_id: str, namespace_hash: str, now_epoch: float
    ) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            expired = session.scalars(select(SemanticCacheRecord).where(
                SemanticCacheRecord.tenant_id == tenant_id,
                SemanticCacheRecord.project_id == project_id,
                SemanticCacheRecord.namespace_hash == namespace_hash,
                SemanticCacheRecord.expires_at_epoch <= now_epoch,
            )).all()
            for row in expired:
                session.delete(row)
            rows = session.scalars(select(SemanticCacheRecord).where(
                SemanticCacheRecord.tenant_id == tenant_id,
                SemanticCacheRecord.project_id == project_id,
                SemanticCacheRecord.namespace_hash == namespace_hash,
                SemanticCacheRecord.invalidated_at_epoch.is_(None),
                SemanticCacheRecord.expires_at_epoch > now_epoch,
            )).all()
            session.commit()
            return [{
                "key_hash": row.key_hash,
                "signature": frozenset(json.loads(row.signature_json)),
                "source_run_id": row.source_run_id,
                "response": json.loads(row.response_json),
                "confidence": row.confidence,
            } for row in rows]

    def put_semantic_cache(
        self, *, key_hash: str, tenant_id: str, project_id: str,
        namespace_hash: str, signature: frozenset[str], source_run_id: str,
        response: dict[str, Any], confidence: float, created_at_epoch: float,
        expires_at_epoch: float, max_entries: int,
    ) -> None:
        with Session(self.engine) as session:
            row = session.get(SemanticCacheRecord, key_hash)
            if row is None:
                active = session.scalars(select(SemanticCacheRecord).where(
                    SemanticCacheRecord.tenant_id == tenant_id,
                    SemanticCacheRecord.project_id == project_id,
                    SemanticCacheRecord.invalidated_at_epoch.is_(None),
                ).order_by(SemanticCacheRecord.created_at_epoch)).all()
                for stale in active[:max(0, len(active) - max_entries + 1)]:
                    session.delete(stale)
                row = SemanticCacheRecord(
                    key_hash=key_hash, tenant_id=tenant_id, project_id=project_id,
                    namespace_hash=namespace_hash, signature_json="[]",
                    source_run_id=source_run_id, response_json="{}",
                    confidence=confidence, created_at_epoch=created_at_epoch,
                    expires_at_epoch=expires_at_epoch,
                )
                session.add(row)
            row.signature_json = json.dumps(sorted(signature))
            row.source_run_id = source_run_id
            row.response_json = json.dumps(response)
            row.confidence = confidence
            row.created_at_epoch = created_at_epoch
            row.expires_at_epoch = expires_at_epoch
            row.invalidated_at_epoch = None
            row.invalidation_reason = None
            session.commit()

    def record_semantic_cache_hit(self, key_hash: str) -> None:
        with Session(self.engine) as session:
            row = session.get(SemanticCacheRecord, key_hash)
            if row is not None:
                row.hit_count += 1
                session.commit()

    def invalidate_semantic_cache(
        self, tenant_id: str, project_id: str, reason: str, now_epoch: float
    ) -> int:
        with Session(self.engine) as session:
            rows = session.scalars(select(SemanticCacheRecord).where(
                SemanticCacheRecord.tenant_id == tenant_id,
                SemanticCacheRecord.project_id == project_id,
                SemanticCacheRecord.invalidated_at_epoch.is_(None),
            )).all()
            for row in rows:
                row.invalidated_at_epoch = now_epoch
                row.invalidation_reason = reason
            session.commit()
            return len(rows)

    def semantic_cache_stats(
        self, tenant_id: str, project_id: str, now_epoch: float
    ) -> dict[str, int]:
        with Session(self.engine) as session:
            rows = session.scalars(select(SemanticCacheRecord).where(
                SemanticCacheRecord.tenant_id == tenant_id,
                SemanticCacheRecord.project_id == project_id,
                SemanticCacheRecord.invalidated_at_epoch.is_(None),
                SemanticCacheRecord.expires_at_epoch > now_epoch,
            )).all()
            return {"active_entries": len(rows), "total_hits": sum(row.hit_count for row in rows)}

    def put_reference_object(self, payload: dict[str, Any]) -> None:
        with Session(self.engine) as session:
            session.add(ReferenceObjectRecord(**payload))
            session.commit()

    def get_reference_object(self, reference_id: str, tenant_id: str, project_id: str, *, include_deleted: bool = False) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            row = session.get(ReferenceObjectRecord, reference_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id or (row.deleted_at_epoch is not None and not include_deleted):
                return None
            return {column.name: getattr(row, column.name) for column in row.__table__.columns}

    def delete_reference_object(self, reference_id: str, tenant_id: str, project_id: str, now_epoch: float) -> bool:
        with Session(self.engine) as session:
            row = session.get(ReferenceObjectRecord, reference_id)
            if row is None or row.tenant_id != tenant_id or row.project_id != project_id:
                return False
            if row.deleted_at_epoch is None:
                row.deleted_at_epoch = now_epoch
                session.commit()
            return True

    def reference_objects_for_scope(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            rows = session.scalars(select(ReferenceObjectRecord).where(ReferenceObjectRecord.tenant_id == tenant_id, ReferenceObjectRecord.project_id == project_id, ReferenceObjectRecord.deleted_at_epoch.is_(None))).all()
            return [{column.name: getattr(row, column.name) for column in row.__table__.columns} for row in rows]

    def record_cache_event(
        self, run_id: str, key_hash: str, event: str, source_run_id: str | None = None
    ) -> None:
        with Session(self.engine) as session:
            session.add(CacheEventRecord(run_id=run_id, key_hash=key_hash, event=event, source_run_id=source_run_id))
            session.commit()

    def summary(self, project_id: str | None = None) -> dict[str, Any]:
        with Session(self.engine) as session:
            statement = select(RunRecord)
            if project_id:
                statement = statement.where(RunRecord.project_id == project_id)
            rows = session.scalars(statement).all()
            total = len(rows)
            completed = sum(row.status == "COMPLETED" for row in rows)
            failed = total - completed
            cost = sum(row.estimated_cost_usd for row in rows)
            quality = sum(row.quality_score for row in rows) / total if total else 0
            escalated = sum(row.attempt_count > 1 for row in rows)
            first_pass = sum(
                row.status == "COMPLETED" and row.attempt_count == 1 for row in rows
            )
            cache_hits = sum(row.cache_hit for row in rows)
            model_distribution: dict[str, int] = {}
            for row in rows:
                if row.selected_model:
                    model_distribution[row.selected_model] = model_distribution.get(row.selected_model, 0) + 1
            task_performance: dict[str, dict[str, float | int]] = {}
            for task_type in sorted({row.task_type for row in rows}):
                task_rows = [row for row in rows if row.task_type == task_type]
                task_completed = sum(row.status == "COMPLETED" for row in task_rows)
                task_performance[task_type] = {
                    "requests": len(task_rows),
                    "success_rate": round(task_completed / len(task_rows), 4),
                    "average_quality": round(sum(row.quality_score for row in task_rows) / len(task_rows), 4),
                    "estimated_cost_usd": round(sum(row.estimated_cost_usd for row in task_rows), 8),
                    "average_latency_ms": round(sum(row.latency_ms for row in task_rows) / len(task_rows), 2),
                }
            recent_runs = [
                {
                    "run_id": row.id,
                    "created_at": row.created_at.isoformat(),
                    "prompt_preview": row.prompt_preview,
                    "task_type": row.task_type,
                    "status": row.status,
                    "selected_model": row.selected_model,
                    "attempt_count": row.attempt_count,
                    "quality_score": row.quality_score,
                    "estimated_cost_usd": row.estimated_cost_usd,
                    "latency_ms": row.latency_ms,
                    "cache_hit": row.cache_hit,
                }
                for row in sorted(rows, key=lambda item: item.created_at, reverse=True)[:10]
            ]
            payloads = [json.loads(row.response_json) for row in rows]
            baseline_cost = sum(
                payload.get("baseline_comparison", {}).get("estimated_cost_usd", 0)
                for payload in payloads
                if payload.get("status") == "COMPLETED" and payload.get("baseline_comparison")
            )
            total_tokens = sum(row.total_input_tokens + row.total_output_tokens for row in rows)
            baseline_tokens = sum(
                payload.get("baseline_comparison", {}).get("baseline_tokens", 0)
                for payload in payloads
                if payload.get("status") == "COMPLETED" and payload.get("baseline_comparison")
            )
            return {
                "total_requests": total,
                "completed_requests": completed,
                "failed_requests": failed,
                "total_estimated_cost_usd": round(float(cost), 8),
                "baseline_estimated_cost_usd": round(float(baseline_cost), 8),
                "estimated_cost_savings_percent": round(
                    (baseline_cost - cost) / baseline_cost * 100, 2
                ) if baseline_cost else 0,
                "total_tokens": total_tokens,
                "baseline_tokens": baseline_tokens,
                "token_savings_percent": round(
                    (baseline_tokens - total_tokens) / baseline_tokens * 100, 2
                ) if baseline_tokens else 0,
                "average_quality": round(float(quality), 4),
                "average_latency_ms": round(sum(row.latency_ms for row in rows) / total, 2) if total else 0,
                "cost_per_successful_task_usd": round(cost / completed, 8) if completed else 0,
                "escalation_rate": round(escalated / total, 4) if total else 0,
                "first_attempt_success_rate": round(first_pass / total, 4) if total else 0,
                "cache_hit_rate": round(cache_hits / total, 4) if total else 0,
                "model_selection_distribution": model_distribution,
                "performance_by_task_type": task_performance,
                "recent_runs": recent_runs,
            }


def sqlite_url(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"
