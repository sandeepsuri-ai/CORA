from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Generic, Protocol, Sequence, TypeAlias, TypeVar, runtime_checkable

from ..optimization_models import (
    ContentBundle,
    ContentInspection,
    ContentReference,
    RestoredContent,
    RestoreRequest,
)
from ..optimizers.base import OptimizerProvider
from ..providers.base import Provider
from ..schemas import AgentRunRequest, TaskProfile, VerificationResult
from .manifest import PluginKind


ContextOptimizer: TypeAlias = OptimizerProvider
ModelProvider: TypeAlias = Provider

RequestT = TypeVar("RequestT")
ValueT = TypeVar("ValueT")
ContextT = TypeVar("ContextT")
CandidateT = TypeVar("CandidateT")
DecisionT = TypeVar("DecisionT")
InputT = TypeVar("InputT")
OutputT = TypeVar("OutputT")
EventT = TypeVar("EventT")
TrainingT = TypeVar("TrainingT")
EvaluationT = TypeVar("EvaluationT")
ProposalT = TypeVar("ProposalT")


class OperationStatus(StrEnum):
    COMPLETED = "completed"
    NOT_APPLICABLE = "not_applicable"
    REJECTED = "rejected"


@dataclass(frozen=True)
class ContextAnalysisResult:
    status: OperationStatus
    inspection: ContentInspection | None = None
    reason: str | None = None


@dataclass(frozen=True)
class GuardrailResult:
    status: OperationStatus
    allowed: bool
    reason: str


@dataclass(frozen=True)
class TelemetryExportResult:
    status: OperationStatus
    exported_count: int
    dropped_count: int
    reason: str | None = None


@dataclass(frozen=True)
class LearningResult(Generic[ValueT]):
    status: OperationStatus
    value: ValueT | None = None
    reason: str | None = None


@runtime_checkable
class ContextAnalyzer(Protocol):
    def analyze(
        self, content: ContentBundle, profile: TaskProfile
    ) -> ContextAnalysisResult: ...


@runtime_checkable
class ReversibleStore(Protocol[RequestT]):
    async def put(self, request: RequestT) -> ContentReference | None: ...

    async def get(self, request: RestoreRequest) -> RestoredContent: ...

    async def delete(self, request: RestoreRequest) -> bool: ...

    async def purge(self, *, tenant_id: str, project_id: str) -> int: ...


@runtime_checkable
class CacheProvider(Protocol[RequestT, ValueT]):
    async def get(self, request: RequestT) -> ValueT | None: ...

    async def put(self, request: RequestT, value: ValueT) -> None: ...

    async def invalidate(self, request: RequestT) -> int: ...


@runtime_checkable
class TaskProfiler(Protocol):
    def profile(self, request: AgentRunRequest) -> TaskProfile: ...


@runtime_checkable
class ModelRouter(Protocol[ContextT, CandidateT, DecisionT]):
    def rank(
        self, context: ContextT, candidates: Sequence[CandidateT]
    ) -> Sequence[DecisionT]: ...


@runtime_checkable
class ResponseVerifier(Protocol[RequestT]):
    def verify(self, request: RequestT) -> VerificationResult: ...


@runtime_checkable
class GuardrailProvider(Protocol[InputT, OutputT]):
    async def check_input(self, value: InputT) -> GuardrailResult: ...

    async def check_output(
        self, value: OutputT, *, structurally_valid: bool
    ) -> GuardrailResult: ...


@runtime_checkable
class TelemetryExporter(Protocol[EventT]):
    async def export(self, events: Sequence[EventT]) -> TelemetryExportResult: ...


@runtime_checkable
class RoutingPolicyLearner(Protocol[TrainingT, EvaluationT, ProposalT]):
    async def train(self, training_data: TrainingT) -> LearningResult[ProposalT]: ...

    async def evaluate(self, evaluation_data: EvaluationT) -> LearningResult[ProposalT]: ...

    async def propose(self) -> LearningResult[ProposalT]: ...


class NoOpContextAnalyzer:
    plugin_kind = PluginKind.CONTEXT_ANALYZER
    plugin_id = "noop-context-analyzer"

    def analyze(
        self, content: ContentBundle, profile: TaskProfile
    ) -> ContextAnalysisResult:
        return ContextAnalysisResult(
            status=OperationStatus.NOT_APPLICABLE,
            reason="Context analysis is disabled.",
        )


class NoOpGuardrailProvider(Generic[InputT, OutputT]):
    plugin_kind = PluginKind.GUARDRAIL_PROVIDER
    plugin_id = "noop-guardrail-provider"

    async def check_input(self, value: InputT) -> GuardrailResult:
        return GuardrailResult(
            status=OperationStatus.NOT_APPLICABLE,
            allowed=True,
            reason="Optional guardrails are disabled.",
        )

    async def check_output(
        self, value: OutputT, *, structurally_valid: bool
    ) -> GuardrailResult:
        if not structurally_valid:
            return GuardrailResult(
                status=OperationStatus.REJECTED,
                allowed=False,
                reason="The response is structurally invalid.",
            )
        return GuardrailResult(
            status=OperationStatus.NOT_APPLICABLE,
            allowed=True,
            reason="Optional guardrails are disabled.",
        )


class NoOpTelemetryExporter(Generic[EventT]):
    plugin_kind = PluginKind.TELEMETRY_EXPORTER
    plugin_id = "noop-telemetry-exporter"

    async def export(self, events: Sequence[EventT]) -> TelemetryExportResult:
        return TelemetryExportResult(
            status=OperationStatus.NOT_APPLICABLE,
            exported_count=0,
            dropped_count=len(events),
            reason="Telemetry export is disabled.",
        )


class NoOpRoutingPolicyLearner(Generic[TrainingT, EvaluationT, ProposalT]):
    plugin_kind = PluginKind.ROUTING_POLICY_LEARNER
    plugin_id = "noop-routing-policy-learner"

    async def train(self, training_data: TrainingT) -> LearningResult[ProposalT]:
        return self._disabled()

    async def evaluate(self, evaluation_data: EvaluationT) -> LearningResult[ProposalT]:
        return self._disabled()

    async def propose(self) -> LearningResult[ProposalT]:
        return self._disabled()

    @staticmethod
    def _disabled() -> LearningResult[ProposalT]:
        return LearningResult(
            status=OperationStatus.NOT_APPLICABLE,
            reason="Routing policy learning is disabled.",
        )