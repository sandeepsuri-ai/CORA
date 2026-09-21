from app.providers import Generation, ProviderError, ProviderRegistry
from app.schemas import AgentRunRequest, ModelSpec, TaskProfile, TaskType


class _Provider:
    def __init__(self, *, healthy: bool = True) -> None:
        self.healthy = healthy

    def health(self) -> bool:
        return self.healthy

    def generate(
        self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile
    ) -> Generation:
        return Generation("ok", 1, 1, 1)


def _model(provider: str) -> ModelSpec:
    return ModelSpec(
        model_id=f"{provider}-small",
        provider=provider,
        tier="small",
        supported_task_types={TaskType.REWRITING},
        context_window=8_000,
        structured_output=False,
        tool_use=False,
        input_price_per_million=0.1,
        output_price_per_million=0.2,
        average_latency_ms=100,
    )


def _profile() -> TaskProfile:
    return TaskProfile(
        task_type=TaskType.REWRITING,
        complexity="low",
        risk_level="low",
        reasoning_requirement="low",
        tool_requirement=False,
        grounding_requirement=False,
        expected_output_format="text",
        context_length=0,
        estimated_input_tokens=1,
        estimated_output_tokens=1,
        quality_threshold=0.8,
        max_cost_usd=1,
        max_latency_ms=1_000,
        reasons=[],
    )


def test_registry_dispatches_by_provider() -> None:
    registry = ProviderRegistry({"custom": _Provider()})

    result = registry.generate(
        _model("custom"), AgentRunRequest(prompt="Rewrite this"), _profile()
    )

    assert result.answer == "ok"


def test_registry_missing_provider_is_not_retryable() -> None:
    registry = ProviderRegistry({})

    try:
        registry.generate(
            _model("missing"), AgentRunRequest(prompt="Rewrite this"), _profile()
        )
    except ProviderError as error:
        assert error.retryable is False
    else:
        raise AssertionError("Expected an unregistered provider error.")


def test_registry_health_aggregates_providers() -> None:
    assert ProviderRegistry({"down": _Provider(healthy=False)}).health() is False
    assert ProviderRegistry(
        {"down": _Provider(healthy=False), "up": _Provider()}
    ).health() is True