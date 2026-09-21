from app.configuration import load_benchmark_dataset
from app.engine import MODELS, MockProvider, profile_request, rank_models
from app.schemas import AgentRunRequest, TaskType


def development_fixture(task_type: TaskType):
    return next(
        fixture
        for fixture in load_benchmark_dataset().fixtures
        if fixture.split == "development" and fixture.task_type == task_type
    )


def test_development_rewrite_transforms_content_without_route_metadata() -> None:
    fixture = development_fixture(TaskType.REWRITING)

    answer = MockProvider._rewrite_text(fixture.prompt)

    assert "login issue" in answer.lower()
    assert "operate normally" in answer.lower()
    assert "mock-" not in answer.lower()
    assert "rewrite" not in answer.lower()


def test_development_summary_is_grounded_and_within_limit() -> None:
    fixture = development_fixture(TaskType.SUMMARIZATION)

    answer = MockProvider._summarize_text(fixture.context or "", fixture.prompt)

    assert len(answer.split()) <= 30
    assert "migration" in answer.lower()
    assert "outage" in answer.lower()
    assert "monitor" in answer.lower()


def test_development_ad_review_is_content_aware() -> None:
    fixture = development_fixture(TaskType.AD_QUALITY)

    answer = MockProvider._evaluate_ad(fixture.prompt, MODELS[0])

    assert answer["ad_quality_score"] > 0
    assert answer["issues"]
    assert "call to action" in answer["recommendation"].lower()


def test_medium_profile_uses_medium_prior_band() -> None:
    request = AgentRunRequest(
        prompt="Rewrite this update",
        task_type=TaskType.REWRITING,
        constraints={"quality_threshold": 0.85},
    )
    profile = profile_request(request)

    class RecordingProbabilityModel:
        version = "test"

        def __init__(self) -> None:
            self.complexities: list[str] = []

        def predict(self, complexity, *args, **kwargs):
            self.complexities.append(complexity)
            return 0.8

    model = RecordingProbabilityModel()
    rank_models(MODELS, profile, model)

    assert profile.complexity == "medium"
    assert set(model.complexities) == {"medium"}