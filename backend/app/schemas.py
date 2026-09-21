from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class TaskType(StrEnum):
    AUTO = "auto"
    CLASSIFICATION = "classification"
    EXTRACTION = "extraction"
    SUMMARIZATION = "summarization"
    REWRITING = "rewriting"
    COMPLEX_REASONING = "complex_reasoning"
    GRAMMAR_CLASSIFICATION = "grammar_classification"
    AD_QUALITY = "ad_quality"
    POLICY_AD_REVIEW = "policy_ad_review"


class RunState(StrEnum):
    RECEIVED = "RECEIVED"
    PROFILED = "PROFILED"
    CONTENT_INSPECTED = "CONTENT_INSPECTED"
    OPTIMIZATION_PLANNED = "OPTIMIZATION_PLANNED"
    CONTEXT_OPTIMIZED = "CONTEXT_OPTIMIZED"
    MODELS_FILTERED = "MODELS_FILTERED"
    EXECUTION_PLANNED = "EXECUTION_PLANNED"
    MODEL_SELECTED = "MODEL_SELECTED"
    GENERATING = "GENERATING"
    VERIFYING = "VERIFYING"
    PASSED = "PASSED"
    ESCALATING = "ESCALATING"
    RECOVERING = "RECOVERING"
    COMPLETED = "COMPLETED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    FAILED = "FAILED"


class RunConstraints(BaseModel):
    quality_threshold: float = Field(default=0.80, ge=0, le=1)
    max_cost_usd: float = Field(default=0.05, gt=0, le=10)
    max_latency_ms: int = Field(default=10_000, gt=0, le=120_000)
    max_attempts: int = Field(default=3, ge=1, le=3)
    output_format: str = Field(default="text", pattern="^(text|json|markdown)$")
    requires_tools: bool = False
    allowed_tiers: list[str] = Field(default_factory=lambda: ["small", "medium", "large"])
    allowed_providers: list[str] = Field(default_factory=list)
    required_terms: list[str] = Field(default_factory=list, max_length=20)
    prohibited_terms: list[str] = Field(default_factory=list, max_length=20)
    verbosity: str = Field(default="balanced", pattern="^(terse|balanced|detailed)$")
    reasoning_effort: str = Field(default="medium", pattern="^(low|medium|high)$")
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)
    max_critical_information_loss_risk: float = Field(default=0.1, ge=0, le=1)
    response_schema: dict[str, Any] | None = None


class AgentRunRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=20_000)
    context: str | None = Field(default=None, max_length=50_000)
    task_type: TaskType = TaskType.AUTO
    constraints: RunConstraints = Field(default_factory=RunConstraints)
    expected_answer: Any | None = None
    fixture_id: str | None = None
    route_strategy: str = Field(default="cora", pattern="^(cora|small_only|medium_only|large_only|static)$")
    mode: str | None = Field(default=None, pattern="^(mock|azure|multi)$")
    tenant_id: str | None = None
    project_id: str | None = None
    retention_mode: str = Field(default="metadata_only", pattern="^(metadata_only|pii_redacted|full)$")
    compare_baseline: bool = True
    optimize_context: bool = False
    optimization_mode: str = Field(
        default="off",
        pattern="^(auto|off|conservative|balanced|aggressive)$",
    )
    exactness: bool = False
    required_evidence: list[str] = Field(default_factory=list, max_length=50)
    context_segments: list[dict[str, Any]] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def validate_combined_content_size(self) -> "AgentRunRequest":
        if len(self.prompt) + len(self.context or "") > 60_000:
            raise ValueError("Combined prompt and context must not exceed 60,000 characters.")
        return self


class ExperimentArm(BaseModel):
    name: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    route_strategy: Literal["cora", "small_only", "medium_only", "large_only", "static"]
    weight: int = Field(default=1, ge=1, le=10_000)
    control: bool = False


class ExperimentCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    arms: list[ExperimentArm] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def validate_arms(self) -> "ExperimentCreateRequest":
        names = [arm.name for arm in self.arms]
        if len(names) != len(set(names)):
            raise ValueError("Experiment arm names must be unique.")
        if sum(arm.control for arm in self.arms) != 1:
            raise ValueError("An experiment requires exactly one control arm.")
        return self


class ExperimentTransitionRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class ExperimentRunRequest(BaseModel):
    assignment_key: str = Field(min_length=1, max_length=200)
    request: AgentRunRequest


class TaskProfile(BaseModel):
    task_type: TaskType
    complexity: str
    risk_level: str
    reasoning_requirement: str
    tool_requirement: bool
    grounding_requirement: bool
    expected_output_format: str
    context_length: int
    estimated_input_tokens: int
    estimated_output_tokens: int
    quality_threshold: float
    max_cost_usd: float
    max_latency_ms: int
    allowed_tiers: list[str] = Field(default_factory=lambda: ["small", "medium", "large"])
    allowed_providers: list[str] = Field(default_factory=list)
    reasons: list[str]


class ModelSpec(BaseModel):
    model_id: str
    provider: str
    deployment_name: str | None = None
    tier: str
    supported_task_types: set[TaskType]
    context_window: int
    structured_output: bool
    tool_use: bool
    input_price_per_million: float
    output_price_per_million: float
    historical_success_rate: float = Field(default=0.8, ge=0, le=1)
    average_latency_ms: int
    max_output_tokens: int = 4096
    supports_reasoning_effort: bool = False
    supports_prompt_cache: bool = False
    healthy: bool = True


class VerificationResult(BaseModel):
    evaluator: str
    evaluator_version: str = "1.0"
    score: float
    threshold: float
    passed: bool
    deterministic: bool
    mandatory: bool = True
    reason: str


class AttemptResult(BaseModel):
    attempt: int
    model_id: str
    tier: str
    answer: Any
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    latency_ms: int
    verification: list[VerificationResult]
    passed: bool
    error: str | None = None
    retry: int = 0
    token_source: str = "estimated"
    cost_source: str = "estimated"
    finish_reason: str | None = None
    context_variant: str = "original"
    parent_attempt: int | None = None


class TraceEvent(BaseModel):
    state: RunState
    detail: str


class PluginDiagnostic(BaseModel):
    plugin_id: str
    kind: str
    implementation: Literal["mocked", "builtin", "adapter"]
    installed: bool
    available: bool
    enabled: bool
    status: Literal["ready", "disabled", "degraded"]
    health: bool
    version: str
    capabilities: list[str] = Field(default_factory=list)
    data_egress: bool
    last_error: str | None = None
    fallback_reason: str | None = None


class PluginDiagnosticsResponse(BaseModel):
    plugins: list[PluginDiagnostic]


class BaselineComparison(BaseModel):
    model_id: str
    estimated_cost_usd: float
    cora_cost_usd: float
    estimated_savings_usd: float
    estimated_savings_percent: float
    baseline_tokens: int
    cora_tokens: int
    token_savings_percent: float
    model_selection_savings_usd: float
    token_volume_savings_usd: float


class ContextOptimizationMetrics(BaseModel):
    compression_id: str | None
    content_type: str
    method: str
    original_chars: int
    optimized_chars: int
    original_estimated_tokens: int
    optimized_estimated_tokens: int
    estimated_tokens_saved: int
    estimated_reduction_percent: float
    changed: bool
    reversible: bool
    metric_source: str
    retrieval_policy: str
    cache_stable: bool
    volatile_matches: int
    optimizer_id: str = "builtin-legacy"
    optimizer_version: str = "1.0"
    compression_level: str = "balanced"
    estimated_information_risk: float = 0
    skip_reason: str | None = None


class ContextOptimizeRequest(BaseModel):
    content: str = Field(min_length=1, max_length=200_000)
    prompt: str = Field(default="Optimize this context safely.", min_length=1, max_length=20_000)
    task_type: TaskType = TaskType.AUTO
    optimization_mode: str = Field(
        default="auto",
        pattern="^(auto|off|conservative|balanced|aggressive)$",
    )
    exactness: bool = False


class ContextOptimizeResponse(ContextOptimizationMetrics):
    optimized_content: str


class ContextRestoreRequest(BaseModel):
    reference_ids: list[str] = Field(min_length=1, max_length=20)


class CacheInvalidationRequest(BaseModel):
    reason: str = Field(default="manual", min_length=1, max_length=64)


class ImageOptimizeRequest(BaseModel):
    content_base64: str = Field(min_length=1, max_length=20_000_000)
    quality: int = Field(default=82, ge=20, le=95)


class MemoryPutRequest(BaseModel):
    content: str = Field(min_length=1, max_length=200_000)
    agent: str = Field(default="unknown", min_length=1, max_length=100)
    tags: list[str] = Field(default_factory=list, max_length=20)


class OutputShapingMetrics(BaseModel):
    verbosity: str
    reasoning_effort: str
    method: str = "provider_instruction"
    measured_output_savings: bool = False
    max_output_tokens: int | None = None


class AgentRunResponse(BaseModel):
    run_id: str
    status: RunState
    answer: Any | None
    profile: TaskProfile
    attempts: list[AttemptResult]
    trace: list[TraceEvent]
    total_input_tokens: int
    total_output_tokens: int
    estimated_cost_usd: float
    latency_ms: int
    quality_score: float
    baseline_comparison: BaselineComparison | None
    routing_explanation: str
    cache_hit: bool = False
    cache_type: str | None = None
    cache_source_run_id: str | None = None
    tenant_id: str | None = None
    project_id: str | None = None
    demo_data: bool = True
    vaeg_mode: str = "legacy"
    context_optimization: ContextOptimizationMetrics | None = None
    output_shaping: OutputShapingMetrics | None = None
    execution_plan: dict[str, Any] | None = None
    recovery_actions: list[dict[str, Any]] = Field(default_factory=list)
    cost_breakdown: dict[str, float] = Field(default_factory=dict)
    metric_sources: dict[str, str] = Field(default_factory=dict)


class EvaluateRequest(BaseModel):
    task_type: TaskType
    candidate: Any
    expected_answer: Any | None = None
    threshold: float = Field(default=0.8, ge=0, le=1)
    original_evidence: str | None = Field(default=None, max_length=200_000)
    required_evidence: list[str] = Field(default_factory=list, max_length=50)
    response_schema: dict[str, Any] | None = None


class DashboardSummary(BaseModel):
    total_requests: int
    completed_requests: int
    failed_requests: int
    total_estimated_cost_usd: float
    baseline_estimated_cost_usd: float
    estimated_cost_savings_percent: float
    total_tokens: int
    baseline_tokens: int
    token_savings_percent: float
    average_quality: float
    average_latency_ms: float
    cost_per_successful_task_usd: float
    escalation_rate: float
    first_attempt_success_rate: float
    cache_hit_rate: float
    model_selection_distribution: dict[str, int]
    performance_by_task_type: dict[str, dict[str, float | int]]
    recent_runs: list[dict[str, Any]]


class BenchmarkRequest(BaseModel):
    dataset_id: str = "cora-v1"
    split: Literal["development", "evaluation", "all"] = "evaluation"
    strategies: list[str] = Field(
        default_factory=lambda: ["large_only", "small_only", "static", "cora"]
    )


class LiveBenchmarkRequest(BaseModel):
    dataset_id: str = "cora-v1"
    repeats: int = Field(default=3, ge=1, le=5)
    split: Literal["development", "evaluation", "all"] = "evaluation"


class BenchmarkFixture(BaseModel):
    id: str
    split: str = Field(pattern="^(development|evaluation)$")
    prompt: str
    context: str | None = None
    task_type: TaskType
    expected_answer: Any | None = None
    rubric: dict[str, float] | None = None
    quality_threshold: float = Field(ge=0, le=1)
    risk_level: str = Field(pattern="^(low|medium|high)$")
    eligible_tiers: list[str]
    verification_methods: list[str]
    expected_route: list[str]
    mock_failure_output_tokens: int = Field(default=0, ge=0)
    workload: str = "general"
    compression_expectation: str = Field(
        default="neutral",
        pattern="^(beneficial|neutral|bypass|risk)$",
    )

    @property
    def difficulty(self) -> str:
        if self.risk_level == "high":
            return "hard"
        return {1: "easy", 2: "medium"}.get(len(self.expected_route), "hard")


class BenchmarkDataset(BaseModel):
    dataset_id: str
    version: str
    frozen_at: str
    methodology: str
    description: str
    fixtures: list[BenchmarkFixture]

