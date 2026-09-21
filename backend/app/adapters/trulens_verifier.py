from __future__ import annotations

import importlib
import math
import queue
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import Field

from ..plugins import (
    OperationStatus,
    PluginImplementation,
    PluginKind,
    PluginManifest,
    PluginStatus,
)
from ..schemas import VerificationResult


TRULENS_PACKAGE = "trulens"


@dataclass(frozen=True)
class TruLensEvaluationInput:
    prompt: str
    response: Any
    context: str | None = None
    metadata: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class TruLensEvaluation:
    score: float
    explanation: str
    estimated_cost_usd: float | None = None


@dataclass(frozen=True)
class TruLensVerificationRequest:
    mandatory_result: VerificationResult | object
    prompt: str
    response: Any
    context: str | None = None
    risk_level: Literal["low", "medium", "high"] = "low"
    metadata: Mapping[str, Any] | None = None


class TruLensEvaluator(Protocol):
    def evaluate(self, value: TruLensEvaluationInput) -> TruLensEvaluation: ...


class TruLensVerifierResult(VerificationResult):
    status: OperationStatus
    authoritative: bool = False
    estimated_cost_usd: float = Field(default=0.0, ge=0)
    latency_ms: int = Field(default=0, ge=0)
    evaluator_source: str
    evaluator_implementation: str
    cost_source: str = "estimated"
    latency_source: str = "measured_wall_clock"


EvaluatorCallable = Callable[[TruLensEvaluationInput], TruLensEvaluation]
EvaluatorFactory = Callable[[object], TruLensEvaluator | EvaluatorCallable]


class TruLensVerifierAdapter:
    plugin_kind = PluginKind.RESPONSE_VERIFIER
    plugin_id = "trulens-response-verifier"
    plugin_version = "1.0.0"
    capabilities = (
        "advanced_score",
        "explanation",
        "license:MIT",
        "mandatory_gate_preservation",
    )

    def __init__(
        self,
        *,
        enabled: bool = False,
        evaluator: TruLensEvaluator | EvaluatorCallable | None = None,
        evaluator_factory: EvaluatorFactory | None = None,
        threshold: float = 0.8,
        timeout_seconds: float = 5.0,
        estimated_cost_usd: float = 0.0,
    ) -> None:
        if not 0 <= threshold <= 1:
            raise ValueError("threshold must be between 0 and 1")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if estimated_cost_usd < 0:
            raise ValueError("estimated_cost_usd must not be negative")
        self.enabled = enabled
        self._evaluator = evaluator
        self._evaluator_factory = evaluator_factory
        self.threshold = threshold
        self.timeout_seconds = timeout_seconds
        self.estimated_cost_usd = estimated_cost_usd

    def verify(self, request: TruLensVerificationRequest) -> TruLensVerifierResult:
        gate_error = _mandatory_gate_error(request.mandatory_result)
        if gate_error is not None:
            return self._result(
                status=OperationStatus.REJECTED,
                passed=False,
                mandatory=True,
                score=0.0,
                reason=gate_error,
                implementation="cora-mandatory-gate",
            )

        mandatory_result = request.mandatory_result
        assert isinstance(mandatory_result, VerificationResult)
        if not mandatory_result.passed:
            return self._result(
                status=OperationStatus.REJECTED,
                passed=False,
                mandatory=True,
                score=mandatory_result.score,
                reason=(
                    "CORA mandatory verification failed; TruLens evaluation was not run. "
                    f"{mandatory_result.reason}"
                ),
                implementation="cora-mandatory-gate",
            )

        if not self.enabled:
            return self._unavailable(
                request,
                "Optional TruLens verification is disabled.",
                implementation="disabled",
                incurred_cost=False,
            )

        try:
            evaluator, implementation = self._resolve_evaluator()
        except (ImportError, ModuleNotFoundError) as error:
            return self._unavailable(
                request,
                f"Optional dependency '{TRULENS_PACKAGE}' is unavailable: {type(error).__name__}.",
                implementation="missing_dependency",
                incurred_cost=False,
            )
        except Exception as error:
            return self._unavailable(
                request,
                f"TruLens evaluator setup failed: {type(error).__name__}.",
                implementation="setup_failure",
                incurred_cost=False,
            )

        evaluation_input = TruLensEvaluationInput(
            prompt=request.prompt,
            response=request.response,
            context=request.context,
            metadata=request.metadata,
        )
        started = time.perf_counter()
        completed, value = _run_with_timeout(
            lambda: _invoke_evaluator(evaluator, evaluation_input),
            self.timeout_seconds,
        )
        latency_ms = max(0, round((time.perf_counter() - started) * 1000))
        if not completed:
            return self._unavailable(
                request,
                "TruLens evaluation timed out.",
                implementation=implementation,
                latency_ms=latency_ms,
                incurred_cost=True,
            )
        if isinstance(value, BaseException):
            return self._unavailable(
                request,
                f"TruLens evaluation failed: {type(value).__name__}.",
                implementation=implementation,
                latency_ms=latency_ms,
                incurred_cost=True,
            )

        try:
            evaluation = _normalize_evaluation(value)
        except (TypeError, ValueError) as error:
            return self._unavailable(
                request,
                f"TruLens returned an invalid evaluation: {error}",
                implementation=implementation,
                latency_ms=latency_ms,
                incurred_cost=True,
            )

        passed = evaluation.score >= self.threshold
        return self._result(
            status=OperationStatus.COMPLETED,
            passed=passed,
            mandatory=False,
            score=evaluation.score,
            reason=evaluation.explanation,
            implementation=implementation,
            latency_ms=latency_ms,
            estimated_cost_usd=(
                self.estimated_cost_usd
                if evaluation.estimated_cost_usd is None
                else evaluation.estimated_cost_usd
            ),
        )

    def _resolve_evaluator(
        self,
    ) -> tuple[TruLensEvaluator | EvaluatorCallable, str]:
        if self._evaluator is not None:
            return self._evaluator, "injected"
        module = importlib.import_module(TRULENS_PACKAGE)
        if self._evaluator_factory is None:
            raise RuntimeError("No TruLens evaluator factory is configured")
        return self._evaluator_factory(module), "trulens"

    def _unavailable(
        self,
        request: TruLensVerificationRequest,
        reason: str,
        *,
        implementation: str,
        latency_ms: int = 0,
        incurred_cost: bool,
    ) -> TruLensVerifierResult:
        fail_closed = request.risk_level == "high"
        return self._result(
            status=(OperationStatus.REJECTED if fail_closed else OperationStatus.NOT_APPLICABLE),
            passed=False,
            mandatory=fail_closed,
            score=0.0,
            reason=reason,
            implementation=implementation,
            latency_ms=latency_ms,
            estimated_cost_usd=self.estimated_cost_usd if incurred_cost else 0.0,
        )

    def _result(
        self,
        *,
        status: OperationStatus,
        passed: bool,
        mandatory: bool,
        score: float,
        reason: str,
        implementation: str,
        latency_ms: int = 0,
        estimated_cost_usd: float = 0.0,
    ) -> TruLensVerifierResult:
        return TruLensVerifierResult(
            evaluator=self.plugin_id,
            evaluator_version=self.plugin_version,
            score=round(score, 4),
            threshold=self.threshold,
            passed=passed,
            deterministic=False,
            mandatory=mandatory,
            reason=reason,
            status=status,
            authoritative=False,
            estimated_cost_usd=estimated_cost_usd,
            latency_ms=latency_ms,
            evaluator_source="trulens",
            evaluator_implementation=implementation,
        )


def trulens_verifier_manifest(
    *,
    enabled: bool = False,
    dependency_available: bool = True,
) -> PluginManifest:
    if not enabled:
        status = PluginStatus.DISABLED
        reason = "Optional TruLens verification is disabled by default."
    elif not dependency_available:
        status = PluginStatus.DEGRADED
        reason = f"Optional dependency '{TRULENS_PACKAGE}' is unavailable."
    else:
        status = PluginStatus.READY
        reason = None
    return PluginManifest(
        plugin_id=TruLensVerifierAdapter.plugin_id,
        kind=PluginKind.RESPONSE_VERIFIER,
        version=TruLensVerifierAdapter.plugin_version,
        implementation=PluginImplementation.ADAPTER,
        enabled=enabled,
        available=dependency_available,
        capabilities=TruLensVerifierAdapter.capabilities,
        data_egress=True,
        optional_dependency=TRULENS_PACKAGE,
        status=status,
        reason=reason,
    )


def _mandatory_gate_error(result: object) -> str | None:
    if not isinstance(result, VerificationResult):
        return "CORA mandatory verification result is structurally invalid."
    if not result.mandatory:
        return "CORA verification input is not a mandatory gate result."
    if not result.deterministic:
        return "CORA mandatory verification input is not deterministic."
    if not math.isfinite(result.score) or not math.isfinite(result.threshold):
        return "CORA mandatory verification result contains a non-finite score."
    return None


def _invoke_evaluator(
    evaluator: TruLensEvaluator | EvaluatorCallable,
    value: TruLensEvaluationInput,
) -> object:
    evaluate = getattr(evaluator, "evaluate", None)
    if callable(evaluate):
        return evaluate(value)
    if callable(evaluator):
        return evaluator(value)
    raise TypeError("configured evaluator is not callable")


def _normalize_evaluation(value: object) -> TruLensEvaluation:
    if isinstance(value, TruLensEvaluation):
        evaluation = value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        evaluation = TruLensEvaluation(
            score=float(value),
            explanation="TruLens returned an advanced evaluation score.",
        )
    else:
        raise TypeError("expected TruLensEvaluation or numeric score")
    if not math.isfinite(evaluation.score) or not 0 <= evaluation.score <= 1:
        raise ValueError("score must be finite and between 0 and 1")
    if not evaluation.explanation.strip():
        raise ValueError("explanation must not be empty")
    if evaluation.estimated_cost_usd is not None and (
        not math.isfinite(evaluation.estimated_cost_usd)
        or evaluation.estimated_cost_usd < 0
    ):
        raise ValueError("estimated cost must be finite and non-negative")
    return evaluation


def _run_with_timeout(
    operation: Callable[[], object], timeout_seconds: float
) -> tuple[bool, object | None]:
    outcome: queue.Queue[object] = queue.Queue(maxsize=1)

    def run() -> None:
        try:
            outcome.put(operation())
        except BaseException as error:
            outcome.put(error)

    worker = threading.Thread(target=run, daemon=True, name="cora-trulens-evaluator")
    worker.start()
    worker.join(timeout_seconds)
    if worker.is_alive():
        return False, None
    return True, outcome.get_nowait()