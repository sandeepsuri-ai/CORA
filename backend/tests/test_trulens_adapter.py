import time

from app.adapters.trulens_verifier import (
    TruLensEvaluation,
    TruLensVerificationRequest,
    TruLensVerifierAdapter,
    trulens_verifier_manifest,
)
from app.plugins import (
    OperationStatus,
    PluginImplementation,
    PluginKind,
    PluginStatus,
    ResponseVerifier,
)
from app.schemas import VerificationResult


def _mandatory_result(*, passed: bool = True) -> VerificationResult:
    return VerificationResult(
        evaluator="builtin_response_verifier",
        evaluator_version="1.0.0",
        score=1.0 if passed else 0.0,
        threshold=1.0,
        passed=passed,
        deterministic=True,
        mandatory=True,
        reason="Mandatory gates passed." if passed else "Mandatory gate failed.",
    )


def _request(
    *,
    mandatory_result: VerificationResult | object | None = None,
    risk_level: str = "low",
) -> TruLensVerificationRequest:
    return TruLensVerificationRequest(
        mandatory_result=(
            _mandatory_result() if mandatory_result is None else mandatory_result
        ),
        prompt="Summarize the incident.",
        response="The service recovered.",
        context="The service recovered after a restart.",
        risk_level=risk_level,
    )


class _Evaluator:
    def __init__(self, evaluation: TruLensEvaluation) -> None:
        self.evaluation = evaluation
        self.calls = 0

    def evaluate(self, value: object) -> TruLensEvaluation:
        self.calls += 1
        return self.evaluation


def test_mandatory_failure_cannot_be_overridden_by_high_trulens_score() -> None:
    evaluator = _Evaluator(TruLensEvaluation(0.99, "Excellent response."))
    adapter = TruLensVerifierAdapter(enabled=True, evaluator=evaluator)

    result = adapter.verify(_request(mandatory_result=_mandatory_result(passed=False)))

    assert result.status is OperationStatus.REJECTED
    assert result.passed is False
    assert result.mandatory is True
    assert result.authoritative is False
    assert evaluator.calls == 0


def test_advanced_evaluation_runs_only_after_deterministic_pass() -> None:
    evaluator = _Evaluator(TruLensEvaluation(0.91, "Grounded and complete."))
    adapter = TruLensVerifierAdapter(enabled=True, evaluator=evaluator, threshold=0.9)

    result = adapter.verify(_request())

    assert result.status is OperationStatus.COMPLETED
    assert result.passed is True
    assert result.mandatory is False
    assert result.score == 0.91
    assert result.reason == "Grounded and complete."
    assert evaluator.calls == 1


def test_timeout_fails_closed_for_high_risk_request() -> None:
    def slow_evaluator(value: object) -> TruLensEvaluation:
        time.sleep(0.2)
        return TruLensEvaluation(1.0, "Late approval.")

    adapter = TruLensVerifierAdapter(
        enabled=True,
        evaluator=slow_evaluator,
        timeout_seconds=0.01,
        estimated_cost_usd=0.004,
    )

    result = adapter.verify(_request(risk_level="high"))

    assert result.status is OperationStatus.REJECTED
    assert result.passed is False
    assert result.mandatory is True
    assert result.estimated_cost_usd == 0.004
    assert "timed out" in result.reason


def test_evaluator_exception_is_non_authoritative_and_not_applicable() -> None:
    def failing_evaluator(value: object) -> TruLensEvaluation:
        raise RuntimeError("provider details must not leak")

    result = TruLensVerifierAdapter(
        enabled=True,
        evaluator=failing_evaluator,
    ).verify(_request(risk_level="medium"))

    assert result.status is OperationStatus.NOT_APPLICABLE
    assert result.passed is False
    assert result.mandatory is False
    assert result.authoritative is False
    assert result.reason == "TruLens evaluation failed: RuntimeError."


def test_disabled_and_missing_dependency_do_not_approve(monkeypatch) -> None:
    def unexpected_import(name: str) -> object:
        raise AssertionError(f"disabled adapter imported {name}")

    monkeypatch.setattr(
        "app.adapters.trulens_verifier.importlib.import_module", unexpected_import
    )
    disabled = TruLensVerifierAdapter().verify(_request())
    assert disabled.status is OperationStatus.NOT_APPLICABLE
    assert disabled.passed is False
    assert disabled.evaluator_implementation == "disabled"

    def missing_import(name: str) -> object:
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(
        "app.adapters.trulens_verifier.importlib.import_module", missing_import
    )
    missing = TruLensVerifierAdapter(enabled=True).verify(_request())
    assert missing.status is OperationStatus.NOT_APPLICABLE
    assert missing.passed is False
    assert missing.evaluator_implementation == "missing_dependency"


def test_cost_latency_and_provenance_are_reported() -> None:
    result = TruLensVerifierAdapter(
        enabled=True,
        evaluator=lambda value: TruLensEvaluation(
            0.95,
            "Supported by the supplied context.",
            estimated_cost_usd=0.0012,
        ),
        estimated_cost_usd=0.009,
    ).verify(_request())

    assert result.estimated_cost_usd == 0.0012
    assert result.latency_ms >= 0
    assert result.cost_source == "estimated"
    assert result.latency_source == "measured_wall_clock"
    assert result.evaluator_source == "trulens"
    assert result.evaluator_implementation == "injected"
    assert result.authoritative is False


def test_structural_protocol_invalid_gate_and_manifest() -> None:
    evaluator = _Evaluator(TruLensEvaluation(1.0, "Would pass."))
    adapter = TruLensVerifierAdapter(enabled=True, evaluator=evaluator)

    assert isinstance(adapter, ResponseVerifier)
    invalid = adapter.verify(_request(mandatory_result={"passed": True}))
    assert invalid.status is OperationStatus.REJECTED
    assert invalid.passed is False
    assert invalid.mandatory is True
    assert evaluator.calls == 0

    disabled = trulens_verifier_manifest()
    missing = trulens_verifier_manifest(enabled=True, dependency_available=False)
    assert disabled.kind is PluginKind.RESPONSE_VERIFIER
    assert disabled.implementation is PluginImplementation.ADAPTER
    assert disabled.status is PluginStatus.DISABLED
    assert disabled.enabled is False
    assert disabled.data_egress is True
    assert disabled.optional_dependency == "trulens"
    assert "license:MIT" in disabled.capabilities
    assert missing.status is PluginStatus.DEGRADED
    assert missing.available is False