import pytest

from app import verification
from app.engine import MODELS, profile_request
from app.schemas import AgentRunRequest, TaskType
from app.verification import verification_passed, verify


@pytest.mark.parametrize(
    ("task_type", "answer", "expected_evaluators"),
    [
        (TaskType.CLASSIFICATION, {"label": "billing"}, {"json_schema", "allowed_labels"}),
        (TaskType.EXTRACTION, {"customer": "A", "issue": "B", "due_date": "2026-01-01"}, {"json_schema", "required_fields"}),
        (TaskType.GRAMMAR_CLASSIFICATION, {"label": "correct"}, {"json_schema", "allowed_labels"}),
        (TaskType.POLICY_AD_REVIEW, {"decision": "reject", "policy_reasons": ["claim"], "evidence": ["text"]}, {"json_schema", "required_fields", "business_rules"}),
    ],
)
def test_structured_verifiers_apply_by_task(task_type: TaskType, answer: object, expected_evaluators: set[str]) -> None:
    request = AgentRunRequest(prompt="Evaluate", task_type=task_type)
    results = verify(answer, request, profile_request(request), MODELS[-1])

    assert expected_evaluators.issubset({result.evaluator for result in results})
    assert verification_passed(results)


def test_grounding_and_length_compliance_are_enforced() -> None:
    request = AgentRunRequest(
        prompt="Summarize in at most 5 words",
        context="Service migration completed without customer outage",
        task_type=TaskType.SUMMARIZATION,
    )
    results = verify(
        "Service migration completed without outage",
        request,
        profile_request(request),
        MODELS[-1],
    )

    assert verification_passed(results)
    assert {result.evaluator for result in results} >= {"length_compliance", "grounding", "rubric"}


def test_exact_match_and_safe_unit_test_reject_wrong_reasoning() -> None:
    request = AgentRunRequest(
        prompt="Calculate 6 times 7",
        task_type=TaskType.COMPLEX_REASONING,
        expected_answer=42,
    )
    results = verify(43, request, profile_request(request), MODELS[0])

    assert not verification_passed(results)
    assert {result.evaluator for result in results} >= {
        "exact_match",
        "safe_unit_test",
        "numeric_consistency",
    }


def test_numeric_consistency_rejects_non_finite_reasoning_output() -> None:
    request = AgentRunRequest(
        prompt="Calculate a finite result",
        task_type=TaskType.COMPLEX_REASONING,
    )

    results = verify(float("inf"), request, profile_request(request), MODELS[-1])

    numeric = next(result for result in results if result.evaluator == "numeric_consistency")
    assert numeric.passed is False
    assert not verification_passed(results)


def test_empty_output_always_fails() -> None:
    request = AgentRunRequest(prompt="Rewrite this", task_type=TaskType.REWRITING)
    results = verify("", request, profile_request(request), MODELS[-1])

    assert not verification_passed(results)


def test_evaluator_configuration_controls_the_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    request = AgentRunRequest(
        prompt="Summarize in at most 5 words",
        context="Service migration completed without customer outage",
        task_type=TaskType.SUMMARIZATION,
    )
    configured = {
        **verification.EVALUATOR_CONFIG,
        "task_evaluators": {
            **verification.EVALUATOR_CONFIG["task_evaluators"],
            "summarization": ["non_empty", "length_compliance", "rubric"],
        },
    }
    monkeypatch.setattr(verification, "EVALUATOR_CONFIG", configured)

    results = verify(
        "Service migration completed without outage",
        request,
        profile_request(request),
        MODELS[-1],
    )

    assert "grounding" not in {result.evaluator for result in results}


def test_live_generative_rubric_fails_closed_without_independent_judge() -> None:
    request = AgentRunRequest(prompt="Rewrite this update", task_type=TaskType.REWRITING)

    results = verify(
        "A professional update.", request, profile_request(request), MODELS[-1],
        simulation_mode=False,
    )

    rubric = next(result for result in results if result.evaluator == "rubric")
    assert rubric.passed is False
    assert rubric.score == 0
    assert "failed closed" in rubric.reason


def test_requested_json_schema_validates_types() -> None:
    request = AgentRunRequest(
        prompt="Classify this ticket",
        task_type=TaskType.CLASSIFICATION,
        constraints={
            "response_schema": {
                "type": "object",
                "properties": {"label": {"type": "string"}},
                "required": ["label"],
            }
        },
    )

    results = verify(
        {"label": 42}, request, profile_request(request), MODELS[-1]
    )

    schema = next(result for result in results if result.evaluator == "json_schema")
    assert schema.passed is False
    assert "not of type 'string'" in schema.reason


def test_citations_must_exist_in_original_evidence_and_answer() -> None:
    request = AgentRunRequest(
        prompt="Summarize the incident",
        context="compressed representation",
        task_type=TaskType.SUMMARIZATION,
        required_evidence=["INC-42"],
        constraints={"quality_threshold": 0.75},
    )

    results = verify(
        "Incident INC-42 was resolved.",
        request,
        profile_request(request),
        MODELS[0],
        original_evidence="Original incident INC-42 was resolved after rollback.",
    )

    citation = next(result for result in results if result.evaluator == "citation_support")
    assert citation.passed is True
