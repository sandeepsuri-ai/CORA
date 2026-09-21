import json
from dataclasses import replace
from pathlib import Path

import pytest

import app.engine as engine_module
from app.database import RunStore
from app.engine import CoraEngine, Generation, ProviderError, estimated_cost, profile_request
from app.planning.protected_spans import SpanRiskAssessment
from app.planning.provenance import Estimate, EstimateProvenance
from app.recovery import attribute_failure, choose_recovery_action
from app.schemas import AgentRunRequest, VerificationResult
from app.settings import Settings


def failed(evaluator: str) -> VerificationResult:
    return VerificationResult(
        evaluator=evaluator, score=0, threshold=1, passed=False,
        deterministic=True, reason="failed",
    )


def test_optimized_grounding_failure_restores_original_first() -> None:
    attribution = attribute_failure([failed("grounding")], context_variant="optimized")
    action = choose_recovery_action(
        attribution, context_variant="optimized", parent_attempt=1,
        can_retry=True, high_risk=False,
    )

    assert attribution.category == "missing_context"
    assert action.action == "restore_original_context"
    assert action.to_context_variant == "original"


def test_vaeg_prefers_selective_restoration_when_enabled() -> None:
    attribution = attribute_failure([failed("grounding")], context_variant="optimized")
    action = choose_recovery_action(
        attribution,
        context_variant="optimized",
        parent_attempt=1,
        can_retry=True,
        high_risk=False,
        fallback_sequence=["restore_protected_spans", "restore_original_context"],
        prefer_selective_restoration=True,
    )

    assert action.action == "restore_protected_spans"
    assert action.to_context_variant == "selective_restored"


def test_truncation_increases_output_budget_once() -> None:
    attribution = attribute_failure([], context_variant="original", finish_reason="length")
    action = choose_recovery_action(
        attribution, context_variant="original", parent_attempt=1,
        can_retry=True, high_risk=False,
    )

    assert attribution.category == "output_budget"
    assert action.action == "increase_output_budget"


def test_high_risk_exhaustion_requires_review() -> None:
    attribution = attribute_failure([failed("business_rules")], context_variant="original")
    action = choose_recovery_action(
        attribution, context_variant="original", parent_attempt=3,
        can_retry=False, high_risk=True,
    )

    assert action.action == "human_review"


class _RestoreAwareProvider:
    def __init__(self) -> None:
        self.calls = 0

    def health(self) -> bool:
        return True

    def generate(self, model, request, profile):
        self.calls += 1
        answer = "unrelated response" if self.calls == 1 else "healthy centralindia status"
        return Generation(answer, profile.estimated_input_tokens, 4, model.average_latency_ms)


class _SelectiveRestoreAwareProvider:
    def __init__(self) -> None:
        self.contexts: list[str] = []

    def health(self) -> bool:
        return True

    def generate(self, model, request, profile):
        self.contexts.append(request.context or "")
        answer = (
            "healthy centralindia status"
            if "[CORA restored evidence]" in (request.context or "")
            else "unrelated response"
        )
        return Generation(answer, profile.estimated_input_tokens, 4, model.average_latency_ms)


def test_engine_retries_same_model_with_original_context(tmp_path: Path) -> None:
    context = json.dumps(
        [{"id": index, "status": "healthy", "region": "centralindia"} for index in range(100)],
        indent=2,
    )
    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'recovery.db').as_posix()}"),
        provider=_RestoreAwareProvider(),
    )

    response = engine.run(AgentRunRequest(
        prompt="Summarize this context in under 20 words",
        context=context,
        task_type="summarization",
        optimize_context=True,
        retention_mode="full",
        constraints={"quality_threshold": 0.75, "max_attempts": 3},
    ), persist=False)

    assert response.status == "COMPLETED"
    assert [(attempt.model_id, attempt.context_variant) for attempt in response.attempts] == [
        ("mock-small", "optimized"),
        ("mock-small", "original"),
    ]
    assert response.recovery_actions[0]["action"] == "restore_original_context"
    assert any(event.state == "RECOVERING" for event in response.trace)
    assert response.context_optimization is not None
    assert response.context_optimization.reversible is True


def test_vaeg_engine_retries_with_selected_protected_spans(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_assess = engine_module.assess_critical_information_loss

    def low_risk_with_one_omission(spans, original, transformed, **kwargs):
        assessed = real_assess(spans, original, transformed, **kwargs)
        assert spans
        return SpanRiskAssessment(
            estimate=Estimate(
                value=0.03,
                lower_bound=0.01,
                upper_bound=0.08,
                confidence=0.95,
                provenance=EstimateProvenance.DETERMINISTIC_FORMULA,
                model_version="test",
                sample_count=len(spans),
            ),
            protected_span_count=len(spans),
            omitted_span_ids=(spans[0].span_id,),
            preserved_span_ids=tuple(span.span_id for span in spans[1:]),
        )

    monkeypatch.setattr(
        engine_module,
        "assess_critical_information_loss",
        low_risk_with_one_omission,
    )
    provider = _SelectiveRestoreAwareProvider()
    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'vaeg-recovery.db').as_posix()}"),
        provider=provider,
        settings=Settings(vaeg_enabled=True),
    )
    context = json.dumps(
        [{"id": index, "status": "healthy", "region": "centralindia"} for index in range(100)],
        indent=2,
    )

    response = engine.run(AgentRunRequest(
        prompt="Summarize this context in under 20 words",
        context=context,
        task_type="summarization",
        optimize_context=True,
        retention_mode="full",
        constraints={
            "quality_threshold": 0.75,
            "max_attempts": 3,
            "max_critical_information_loss_risk": 0.1,
        },
    ), persist=False)

    assert response.status == "COMPLETED"
    assert [attempt.context_variant for attempt in response.attempts] == [
        "optimized",
        "selective_restored",
    ]
    assert response.recovery_actions[0]["action"] == "restore_protected_spans"
    assert response.recovery_actions[0]["restored_span_ids"]
    assert "[CORA restored evidence]" in provider.contexts[1]
    assert response.execution_plan is not None
    assert response.execution_plan["vaeg"]["critical_information"]["span_count"] > 0
    assert response.execution_plan["estimated_restoration_tokens"] > 0
    assert response.execution_plan["expected_restoration_cost_usd"] >= 0
    assert context not in json.dumps(response.execution_plan["vaeg"])


def test_vaeg_residual_risk_failure_uses_full_context_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0
    real_assess = engine_module.assess_critical_information_loss

    def risk_changes_after_selection(spans, original, transformed, **kwargs):
        nonlocal calls
        calls += 1
        assessed = real_assess(spans, original, transformed, **kwargs)
        if calls < 3:
            return SpanRiskAssessment(
                estimate=Estimate(
                    value=0.03,
                    lower_bound=0.01,
                    upper_bound=0.08,
                    confidence=0.95,
                    provenance=EstimateProvenance.DETERMINISTIC_FORMULA,
                    model_version="test",
                    sample_count=len(spans),
                ),
                protected_span_count=len(spans),
                omitted_span_ids=(spans[0].span_id,),
                preserved_span_ids=tuple(span.span_id for span in spans[1:]),
            )
        return replace(assessed, estimate=assessed.estimate.model_copy(update={
                "value": 0.4,
                "lower_bound": 0.3,
                "upper_bound": 0.5,
                "confidence": 0.95,
            }))

    monkeypatch.setattr(
        engine_module,
        "assess_critical_information_loss",
        risk_changes_after_selection,
    )
    provider = _RestoreAwareProvider()
    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'vaeg-risk-fallback.db').as_posix()}"),
        provider=provider,
        settings=Settings(vaeg_mode="candidate"),
    )
    context = json.dumps(
        [{"id": index, "status": "healthy", "region": "centralindia"} for index in range(100)],
        indent=2,
    )

    response = engine.run(AgentRunRequest(
        prompt="Summarize this context in under 20 words",
        context=context,
        task_type="summarization",
        optimize_context=True,
        retention_mode="full",
        constraints={
            "quality_threshold": 0.75,
            "max_attempts": 3,
            "max_critical_information_loss_risk": 0.1,
        },
    ), persist=False)

    assert response.status == "COMPLETED"
    assert [attempt.context_variant for attempt in response.attempts] == [
        "optimized",
        "original",
    ]
    assert response.recovery_actions[0]["action"] == "restore_original_context"
    assert "residual-risk" in response.recovery_actions[0]["reason"]


class _TruncatedOnceProvider:
    def __init__(self) -> None:
        self.output_caps = []

    def health(self) -> bool:
        return True

    def generate(self, model, request, profile):
        self.output_caps.append(request.constraints.max_output_tokens)
        if len(self.output_caps) == 1:
            return Generation("", profile.estimated_input_tokens, 10, 10, finish_reason="length")
        return Generation({"label": "account_access"}, profile.estimated_input_tokens, 8, 10)


def test_engine_increases_output_budget_once_after_truncation(tmp_path: Path) -> None:
    provider = _TruncatedOnceProvider()
    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'truncation.db').as_posix()}"),
        provider=provider,
    )

    response = engine.run(AgentRunRequest(
        prompt="Classify this support ticket: Reset password",
        constraints={"max_output_tokens": 10, "max_attempts": 2},
    ), persist=False)

    assert response.status == "COMPLETED"
    assert provider.output_caps == [10, 20]
    assert response.recovery_actions[0]["action"] == "increase_output_budget"
    assert response.attempts[1].parent_attempt == 1


def test_engine_honors_selected_plan_fallback_sequence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_builder = engine_module.build_execution_plans

    def next_tier_only(*args, **kwargs):
        plans = original_builder(*args, **kwargs)
        optimized = next(plan for plan in plans if plan.context_variant == "optimized")
        return [optimized.model_copy(update={"fallback_sequence": ["next_model_tier"]})]

    monkeypatch.setattr(engine_module, "build_execution_plans", next_tier_only)
    provider = _RestoreAwareProvider()
    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'planned-recovery.db').as_posix()}"),
        provider=provider,
    )
    context = json.dumps(
        [{"id": index, "status": "healthy", "region": "centralindia"} for index in range(100)],
        indent=2,
    )

    response = engine.run(AgentRunRequest(
        prompt="Summarize this context in under 20 words",
        context=context,
        task_type="summarization",
        optimize_context=True,
        retention_mode="full",
        constraints={"quality_threshold": 0.75, "max_attempts": 3},
    ), persist=False)

    assert response.execution_plan is not None
    assert response.execution_plan["fallback_sequence"] == ["next_model_tier"]
    assert [attempt.model_id for attempt in response.attempts] == ["mock-small", "mock-medium"]
    assert all(attempt.context_variant == "optimized" for attempt in response.attempts)
    assert response.recovery_actions[0]["action"] == "next_model_tier"


class _TransientThenExpensiveProvider:
    def __init__(self) -> None:
        self.calls = 0

    def health(self) -> bool:
        return True

    def generate(self, model, request, profile):
        self.calls += 1
        if self.calls == 1:
            raise ProviderError("temporary timeout", retryable=True)
        return Generation(
            {"label": "account_access"},
            profile.estimated_input_tokens,
            80,
            model.average_latency_ms,
        )


def test_provider_retry_reserves_remaining_global_cost_budget(tmp_path: Path) -> None:
    provider = _TransientThenExpensiveProvider()
    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'retry-budget.db').as_posix()}"),
        provider=provider,
    )
    request = AgentRunRequest(prompt="Classify this support ticket")
    profile = profile_request(request)
    model = engine.models[0]
    output_cap = max(64, profile.estimated_output_tokens * 2)
    predicted_call_cost = estimated_cost(model, profile.estimated_input_tokens, output_cap)
    failed_call_cost = estimated_cost(model, profile.estimated_input_tokens, 0)
    max_cost = predicted_call_cost + failed_call_cost / 2

    response = engine.run(request.model_copy(update={
        "constraints": request.constraints.model_copy(
            update={"max_cost_usd": max_cost, "max_attempts": 2}
        ),
    }), persist=False)

    assert provider.calls == 1
    assert response.status == "FAILED"
    assert response.estimated_cost_usd <= max_cost
    assert any("cost budget" in event.detail.lower() for event in response.trace)