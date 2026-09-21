import pytest

from app.engine import profile_request
from app.schemas import AgentRunRequest, TaskType


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        ("Classify this support ticket", TaskType.CLASSIFICATION),
        ("Extract the required fields as JSON", TaskType.EXTRACTION),
        ("Summarize this context", TaskType.SUMMARIZATION),
        ("Rewrite this customer update", TaskType.REWRITING),
        ("Calculate the total", TaskType.COMPLEX_REASONING),
        ("Classify the grammar in this sentence", TaskType.GRAMMAR_CLASSIFICATION),
        ("Evaluate this ad copy for ad quality", TaskType.AD_QUALITY),
        ("Review this ad policy claim", TaskType.POLICY_AD_REVIEW),
    ],
)
def test_profiler_detects_all_supported_task_types(prompt: str, expected: TaskType) -> None:
    profile = profile_request(AgentRunRequest(prompt=prompt))

    assert profile.task_type == expected
    assert profile.reasons


def test_user_task_type_overrides_rules_and_context_requires_grounding() -> None:
    profile = profile_request(
        AgentRunRequest(
            prompt="Rewrite this",
            context="Ground truth context",
            task_type=TaskType.SUMMARIZATION,
        )
    )

    assert profile.task_type == TaskType.SUMMARIZATION
    assert profile.grounding_requirement is True
    assert profile.complexity == "medium"


def test_combined_content_limit_is_enforced() -> None:
    with pytest.raises(ValueError, match="60,000"):
        AgentRunRequest(prompt="x" * 20_000, context="y" * 41_000)
