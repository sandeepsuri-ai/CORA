from __future__ import annotations

from typing import Any, Literal, NotRequired, TypedDict


TaskType = Literal[
    "auto",
    "classification",
    "extraction",
    "summarization",
    "rewriting",
    "complex_reasoning",
    "grammar_classification",
    "ad_quality",
    "policy_ad_review",
]


class RunConstraints(TypedDict, total=False):
    quality_threshold: float
    max_cost_usd: float
    max_latency_ms: int
    max_attempts: int
    output_format: Literal["text", "json", "markdown"]
    requires_tools: bool
    allowed_tiers: list[str]
    allowed_providers: list[str]
    required_terms: list[str]
    prohibited_terms: list[str]
    verbosity: Literal["terse", "balanced", "detailed"]
    reasoning_effort: Literal["low", "medium", "high"]
    temperature: float | None
    max_output_tokens: int | None
    max_critical_information_loss_risk: float
    response_schema: dict[str, Any] | None


class AgentRunRequest(TypedDict):
    prompt: str
    context: NotRequired[str | None]
    task_type: NotRequired[TaskType]
    constraints: NotRequired[RunConstraints]
    expected_answer: NotRequired[Any]
    route_strategy: NotRequired[str]
    mode: NotRequired[Literal["mock", "azure", "multi"]]
    retention_mode: NotRequired[Literal["metadata_only", "pii_redacted", "full"]]
    optimize_context: NotRequired[bool]
    optimization_mode: NotRequired[str]
    exactness: NotRequired[bool]
    required_evidence: NotRequired[list[str]]
    context_segments: NotRequired[list[dict[str, Any]]]


class AgentRunResponse(TypedDict, total=False):
    run_id: str
    status: str
    answer: Any
    attempts: list[dict[str, Any]]
    trace: list[dict[str, Any]]
    total_input_tokens: int
    total_output_tokens: int
    estimated_cost_usd: float
    latency_ms: int
    quality_score: float
    cache_hit: bool
    demo_data: bool
    vaeg_mode: Literal["legacy", "shadow", "candidate", "active"]
    context_optimization: dict[str, Any] | None
    execution_plan: dict[str, Any] | None
    metric_sources: dict[str, Any]


class ContextOptimizeRequest(TypedDict):
    content: str
    prompt: NotRequired[str]
    task_type: NotRequired[TaskType]
    optimization_mode: NotRequired[str]
    exactness: NotRequired[bool]


class ContextOptimizeResponse(TypedDict, total=False):
    compression_id: str | None
    optimized_content: str
    content_type: str
    method: str
    original_estimated_tokens: int
    optimized_estimated_tokens: int
    estimated_tokens_saved: int
    estimated_reduction_percent: float
    changed: bool
    reversible: bool
    metric_source: str
    retrieval_policy: str
    optimizer_id: str
    skip_reason: str | None


class RestoredContext(TypedDict):
    reference_id: str
    content: str


class ContextRestoreResponse(TypedDict):
    restored: list[RestoredContext]
    missing_reference_ids: list[str]


class EvaluateRequest(TypedDict):
    task_type: TaskType
    candidate: Any
    expected_answer: NotRequired[Any]
    threshold: NotRequired[float]
    original_evidence: NotRequired[str | None]
    required_evidence: NotRequired[list[str]]
    response_schema: NotRequired[dict[str, Any] | None]


class ChatCompletionRequest(TypedDict):
    messages: list[dict[str, Any]]
    model: NotRequired[str]
    stream: NotRequired[bool]
    max_tokens: NotRequired[int]
    temperature: NotRequired[float]
    response_format: NotRequired[dict[str, Any]]
    tools: NotRequired[list[dict[str, Any]]]
    tool_choice: NotRequired[str | dict[str, Any] | None]
    cora_quality_threshold: NotRequired[float]
    cora_max_cost_usd: NotRequired[float]
    cora_max_latency_ms: NotRequired[int]
    cora_shadow_mode: NotRequired[bool]
    cora_optimize_context: NotRequired[bool]


JsonObject = dict[str, Any]