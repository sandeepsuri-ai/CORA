from pathlib import Path

import pytest

from app import engine
from app.database import RunStore
from app.engine import (
    AzureOpenAIProvider,
    CoraEngine,
    Generation,
    OpenAICompatibleProvider,
    ProviderRegistry,
    ProviderError,
)
from app.schemas import AgentRunRequest, ModelSpec, TaskProfile, TaskType
from app.settings import Settings


def azure_settings() -> Settings:
    return Settings(
        mode="azure",
        azure_endpoint="https://example.openai.azure.com",
        azure_api_key="secret",
        azure_deployment_small="small",
        azure_deployment_medium="medium",
        azure_deployment_large="large",
    )


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeClient:
    def __init__(self, payload: dict) -> None:
        self._payload = payload
        self.request_json: dict | None = None

    def __enter__(self) -> "_FakeClient":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def post(self, *args: object, **kwargs: object) -> _FakeResponse:
        self.request_json = kwargs.get("json") if isinstance(kwargs.get("json"), dict) else None
        return _FakeResponse(self._payload)


def profile_for(task_type: TaskType) -> TaskProfile:
    return TaskProfile(
        task_type=task_type,
        complexity="low",
        risk_level="low",
        reasoning_requirement="low",
        tool_requirement=False,
        grounding_requirement=False,
        expected_output_format="json",
        context_length=0,
        estimated_input_tokens=10,
        estimated_output_tokens=20,
        quality_threshold=0.9,
        max_cost_usd=1,
        max_latency_ms=10_000,
        reasons=[],
    )


def test_azure_provider_parses_content_and_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "choices": [{"message": {"content": '{"label": "billing"}'}}],
        "usage": {"prompt_tokens": 11, "completion_tokens": 7},
    }
    client = _FakeClient(payload)
    monkeypatch.setattr(engine.httpx, "Client", lambda *a, **k: client)
    provider = AzureOpenAIProvider(azure_settings())
    model = ModelSpec(
        model_id="mock-small",
        provider="azure",
        tier="small",
        supported_task_types={TaskType.CLASSIFICATION},
        context_window=8000,
        structured_output=True,
        tool_use=False,
        input_price_per_million=0.15,
        output_price_per_million=0.6,
        average_latency_ms=120,
    )

    result = provider.generate(
        model,
        AgentRunRequest(prompt="Classify: refund", constraints={"temperature": 0.6}),
        profile_for(TaskType.CLASSIFICATION),
    )

    assert isinstance(result, Generation)
    assert result.answer == {"label": "billing"}
    assert result.input_tokens == 11
    assert result.output_tokens == 7
    assert client.request_json is not None
    assert client.request_json["temperature"] == 0.6


def test_unconfigured_azure_raises_provider_error() -> None:
    provider = AzureOpenAIProvider(Settings(mode="azure"))
    model = ModelSpec(
        model_id="mock-small",
        provider="azure",
        tier="small",
        supported_task_types={TaskType.CLASSIFICATION},
        context_window=8000,
        structured_output=True,
        tool_use=False,
        input_price_per_million=0.15,
        output_price_per_million=0.6,
        average_latency_ms=120,
    )

    with pytest.raises(ProviderError):
        provider.generate(model, AgentRunRequest(prompt="Classify: refund"), profile_for(TaskType.CLASSIFICATION))


class _FlakyProvider:
    def health(self) -> bool:
        return True

    def generate(self, model, request, profile):
        if model.tier == "small":
            raise ProviderError("simulated small-tier outage")
        return Generation({"label": "billing"}, 12, 6, model.average_latency_ms)


def test_provider_failure_escalates_to_next_tier(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'p.db').as_posix()}")
    cora = CoraEngine(store, provider=_FlakyProvider())

    response = cora.run(AgentRunRequest(prompt="Classify this support ticket: Reset password"))

    assert response.status == "COMPLETED"
    assert [attempt.model_id for attempt in response.attempts] == [
        "mock-small",
        "mock-small",
        "mock-medium",
    ]
    assert response.attempts[0].error == "simulated small-tier outage"
    assert response.attempts[0].input_tokens > 0
    assert response.attempts[0].estimated_cost_usd > 0
    assert response.attempts[0].token_source == "estimated_failure_reservation"
    assert response.estimated_cost_usd == pytest.approx(
        sum(attempt.estimated_cost_usd for attempt in response.attempts)
    )
    assert any(event.state == "ESCALATING" for event in response.trace)


class _FailOnceProvider:
    def __init__(self) -> None:
        self.calls = 0

    def health(self) -> bool:
        return True

    def generate(self, model, request, profile):
        self.calls += 1
        if self.calls == 1:
            raise ProviderError("transient timeout")
        return Generation({"label": "account_access", "confidence": 0.96}, 12, 6, model.average_latency_ms)


def test_transient_failure_retries_same_tier(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'retry.db').as_posix()}")
    cora = CoraEngine(store, provider=_FailOnceProvider())

    response = cora.run(AgentRunRequest(prompt="Classify this support ticket: Reset password"))

    assert response.status == "COMPLETED"
    assert [attempt.model_id for attempt in response.attempts] == ["mock-small", "mock-small"]
    assert response.attempts[0].retry == 0
    assert response.attempts[1].retry == 1
    assert response.attempts[1].parent_attempt == 1
    assert response.recovery_actions[0]["action"] == "retry_provider"
    assert response.recovery_actions[0]["attribution"] == "provider"
    assert response.attempts[1].passed is True


class _PermanentProvider:
    def health(self) -> bool:
        return False

    def generate(self, model, request, profile):
        raise ProviderError("invalid credentials", retryable=False)


def test_non_retryable_failures_escalate_without_same_tier_retry(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'permanent.db').as_posix()}")
    cora = CoraEngine(store, provider=_PermanentProvider())

    response = cora.run(AgentRunRequest(prompt="Classify this support ticket"))

    assert response.status == "FAILED"
    assert [attempt.model_id for attempt in response.attempts] == [
        "mock-small",
        "mock-medium",
        "mock-large",
    ]
    assert all(attempt.retry == 0 for attempt in response.attempts)


def test_cumulative_latency_budget_stops_escalation(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'latency.db').as_posix()}")
    cora = CoraEngine(store)

    response = cora.run(
        AgentRunRequest(
            prompt="Calculate the answer",
            expected_answer=42,
            constraints={"quality_threshold": 1.0, "max_latency_ms": 200},
        )
    )

    assert response.status == "FAILED"
    assert [attempt.model_id for attempt in response.attempts] == ["mock-small"]
    assert any("latency budget" in event.detail for event in response.trace)


def test_provider_registry_dispatches_by_model_provider() -> None:
    mock = _FailOnceProvider()
    registry = ProviderRegistry({"custom": mock})
    model = ModelSpec(
        model_id="custom-small",
        provider="custom",
        deployment_name="small",
        tier="small",
        supported_task_types={TaskType.CLASSIFICATION},
        context_window=8000,
        structured_output=True,
        tool_use=False,
        input_price_per_million=0.1,
        output_price_per_million=0.2,
        average_latency_ms=100,
    )
    with pytest.raises(ProviderError):
        registry.generate(model, AgentRunRequest(prompt="Classify this"), profile_for(TaskType.CLASSIFICATION))


def test_openai_compatible_provider_parses_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "choices": [{"message": {"content": '{"label":"billing"}'}}],
        "usage": {"prompt_tokens": 17, "completion_tokens": 4},
    }
    request_json: dict = {}

    def post(*args: object, **kwargs: object) -> _FakeResponse:
        request_json.update(kwargs["json"])
        return _FakeResponse(payload)

    monkeypatch.setattr(engine.httpx, "post", post)
    provider = OpenAICompatibleProvider(
        Settings(mode="multi", openai_api_key="secret", openai_base_url="https://example.test/v1")
    )
    model = ModelSpec(
        model_id="openai-small",
        provider="openai",
        deployment_name="small-model",
        tier="small",
        supported_task_types={TaskType.CLASSIFICATION},
        context_window=8000,
        structured_output=True,
        tool_use=False,
        input_price_per_million=0.1,
        output_price_per_million=0.2,
        average_latency_ms=100,
    )

    result = provider.generate(
        model,
        AgentRunRequest(prompt="Classify this", constraints={"temperature": 1.2}),
        profile_for(TaskType.CLASSIFICATION),
    )

    assert result.answer == {"label": "billing"}
    assert result.input_tokens == 17
    assert result.output_tokens == 4
    assert request_json["temperature"] == 1.2
