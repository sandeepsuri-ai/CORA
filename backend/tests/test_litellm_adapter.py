from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.adapters import litellm_provider
from app.adapters.litellm_provider import LiteLLMProvider, litellm_manifest
from app.plugins import PluginKind, PluginStatus
from app.providers import Generation, Provider, ProviderError
from app.schemas import AgentRunRequest, ModelSpec, TaskProfile, TaskType


def _model(
    *,
    deployment_name: str = "openai/selected-model",
    supports_reasoning_effort: bool = True,
) -> ModelSpec:
    return ModelSpec(
        model_id="cora-selected",
        provider="litellm",
        deployment_name=deployment_name,
        tier="medium",
        supported_task_types={TaskType.REWRITING},
        context_window=32_000,
        structured_output=True,
        tool_use=False,
        input_price_per_million=0.4,
        output_price_per_million=1.6,
        average_latency_ms=280,
        max_output_tokens=512,
        supports_reasoning_effort=supports_reasoning_effort,
    )


def _profile(*, output_format: str = "text") -> TaskProfile:
    return TaskProfile(
        task_type=TaskType.REWRITING,
        complexity="medium",
        risk_level="low",
        reasoning_requirement="medium",
        tool_requirement=False,
        grounding_requirement=True,
        expected_output_format=output_format,
        context_length=7,
        estimated_input_tokens=19,
        estimated_output_tokens=30,
        quality_threshold=0.8,
        max_cost_usd=1,
        max_latency_ms=5_000,
        reasons=[],
    )


def _response(
    content: Any = "done",
    *,
    usage: Any = None,
    finish_reason: str = "stop",
) -> dict[str, Any]:
    return {
        "choices": [
            {"message": {"content": content}, "finish_reason": finish_reason}
        ],
        "usage": usage
        if usage is not None
        else {"prompt_tokens": 23, "completion_tokens": 5},
    }


def test_is_structural_provider_and_manifest_declares_risk_controls() -> None:
    provider = LiteLLMProvider()
    contract_provider: Provider = provider
    manifest = litellm_manifest(enabled=True, dependency_available=True)

    assert callable(contract_provider.generate)
    assert callable(contract_provider.health)
    assert manifest.kind is PluginKind.MODEL_PROVIDER
    assert manifest.status is PluginStatus.READY
    assert manifest.data_egress is True
    assert "license:mit-oss-boundary-review-required" in manifest.capabilities
    assert "security:https-host-allowlist" in manifest.capabilities
    assert "policy:cora-owned-routing-and-fallback" in manifest.capabilities


def test_disabled_by_default_without_calling_completion() -> None:
    called = False

    def completion(**kwargs: Any) -> dict[str, Any]:
        nonlocal called
        called = True
        return _response()

    provider = LiteLLMProvider(
        completion=completion, allowed_providers=("openai",)
    )

    assert provider.health() is False
    assert provider.manifest.status is PluginStatus.DISABLED
    with pytest.raises(ProviderError) as caught:
        provider.generate(_model(), AgentRunRequest(prompt="Rewrite"), _profile())
    assert caught.value.retryable is False
    assert called is False


def test_missing_dependency_is_nonretryable_and_loaded_only_on_generate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imports: list[str] = []

    def missing(name: str) -> Any:
        imports.append(name)
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(litellm_provider.importlib, "import_module", missing)
    provider = LiteLLMProvider(enabled=True, allowed_providers=("openai",))
    assert imports == []

    with pytest.raises(ProviderError, match="unavailable") as caught:
        provider.generate(_model(), AgentRunRequest(prompt="Rewrite"), _profile())

    assert caught.value.retryable is False
    assert imports == ["litellm"]


def test_dispatches_exact_selected_model_once_and_normalizes_usage() -> None:
    calls: list[dict[str, Any]] = []

    def completion(**kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs)
        return _response(finish_reason="length")

    provider = LiteLLMProvider(
        enabled=True,
        completion=completion,
        allowed_providers=("openai",),
    )
    result = provider.generate(
        _model(deployment_name="openai/gpt-5-mini"),
        AgentRunRequest(prompt="Rewrite"),
        _profile(),
    )

    assert isinstance(result, Generation)
    assert len(calls) == 1
    assert calls[0]["model"] == "openai/gpt-5-mini"
    assert result.answer == "done"
    assert result.finish_reason == "length"
    assert result.input_tokens == 23
    assert result.output_tokens == 5
    assert result.token_source == "provider_reported"


def test_maps_request_fields_without_adding_routing_policy() -> None:
    captured: dict[str, Any] = {}

    def completion(**kwargs: Any) -> dict[str, Any]:
        captured.update(kwargs)
        return _response('{"result":"ok"}')

    provider = LiteLLMProvider(
        enabled=True,
        completion=completion,
        allowed_providers=("openai",),
        timeout_s=7.5,
    )
    request = AgentRunRequest(
        prompt="Rewrite",
        context="Evidence",
        constraints={
            "temperature": 0.0,
            "max_output_tokens": 123,
            "verbosity": "detailed",
            "reasoning_effort": "high",
            "output_format": "json",
        },
    )

    result = provider.generate(_model(), request, _profile(output_format="json"))

    assert captured == {
        "model": "openai/selected-model",
        "messages": [
            {"role": "user", "content": "Rewrite\n\nContext:\nEvidence"}
        ],
        "max_tokens": 123,
        "timeout": 7.5,
        "verbosity": "detailed",
        "temperature": 0.0,
        "reasoning_effort": "high",
        "response_format": {"type": "json_object"},
    }
    assert result.answer == {"result": "ok"}


@pytest.mark.parametrize(
    "deployment_name",
    ["anthropic/claude", "https://attacker.invalid/model"],
)
def test_rejects_unapproved_provider_or_model_url(deployment_name: str) -> None:
    provider = LiteLLMProvider(
        enabled=True,
        completion=lambda **kwargs: _response(),
        allowed_providers=("openai",),
    )

    with pytest.raises(ProviderError) as caught:
        provider.generate(
            _model(deployment_name=deployment_name),
            AgentRunRequest(prompt="Rewrite"),
            _profile(),
        )

    assert caught.value.retryable is False


@pytest.mark.parametrize(
    "api_base,allowed_hosts",
    [
        ("http://gateway.example/v1", ("gateway.example",)),
        ("https://127.0.0.1/v1", ("127.0.0.1",)),
        ("https://169.254.169.254/latest", ("169.254.169.254",)),
        ("https://unapproved.example/v1", ("gateway.example",)),
        ("https://user:secret@gateway.example/v1", ("gateway.example",)),
    ],
)
def test_rejects_unsafe_or_unapproved_api_base(
    api_base: str, allowed_hosts: tuple[str, ...]
) -> None:
    provider = LiteLLMProvider(
        enabled=True,
        completion=lambda **kwargs: _response(),
        allowed_providers=("openai",),
        api_base=api_base,
        allowed_hosts=allowed_hosts,
    )

    with pytest.raises(ProviderError) as caught:
        provider.generate(_model(), AgentRunRequest(prompt="Rewrite"), _profile())

    assert caught.value.retryable is False


def test_passes_only_allowlisted_static_api_base() -> None:
    captured: dict[str, Any] = {}

    def completion(**kwargs: Any) -> dict[str, Any]:
        captured.update(kwargs)
        return _response()

    provider = LiteLLMProvider(
        enabled=True,
        completion=completion,
        allowed_providers=("openai",),
        api_base="https://gateway.example/v1/",
        allowed_hosts=("gateway.example",),
    )

    provider.generate(_model(), AgentRunRequest(prompt="Rewrite"), _profile())

    assert captured["api_base"] == "https://gateway.example/v1"


def test_redacts_credentials_from_transport_errors() -> None:
    secret = "super-secret-value"

    def completion(**kwargs: Any) -> dict[str, Any]:
        raise ValueError(f"bad api_key={kwargs['api_key']}")

    provider = LiteLLMProvider(
        enabled=True,
        completion=completion,
        allowed_providers=("openai",),
        api_key=secret,
    )

    with pytest.raises(ProviderError) as caught:
        provider.generate(_model(), AgentRunRequest(prompt="Rewrite"), _profile())

    assert caught.value.retryable is False
    assert secret not in str(caught.value)


class SimpleNamespaceError(Exception):
    def __init__(self, status_code: int) -> None:
        super().__init__("provider error")
        self.status_code = status_code


@pytest.mark.parametrize(
    "error,retryable",
    [
        (TimeoutError("slow"), True),
        (ConnectionError("offline"), True),
        (SimpleNamespaceError(429), True),
        (SimpleNamespaceError(503), True),
        (SimpleNamespaceError(401), False),
        (ValueError("invalid request"), False),
    ],
)
def test_transport_error_retryability(error: Exception, retryable: bool) -> None:
    def completion(**kwargs: Any) -> dict[str, Any]:
        raise error

    provider = LiteLLMProvider(
        enabled=True,
        completion=completion,
        allowed_providers=("openai",),
    )

    with pytest.raises(ProviderError) as caught:
        provider.generate(_model(), AgentRunRequest(prompt="Rewrite"), _profile())

    assert caught.value.retryable is retryable


def test_normalizes_attribute_content_and_estimated_usage() -> None:
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=[
                        SimpleNamespace(text="first "),
                        {"text": {"value": "second"}},
                    ]
                ),
                finish_reason=None,
            )
        ],
        usage=SimpleNamespace(prompt_tokens=None, completion_tokens=None),
    )
    provider = LiteLLMProvider(
        enabled=True,
        completion=lambda **kwargs: response,
        allowed_providers=("openai",),
    )

    result = provider.generate(
        _model(), AgentRunRequest(prompt="Rewrite"), _profile()
    )

    assert result.answer == "first second"
    assert result.input_tokens == 19
    assert result.output_tokens > 0
    assert result.token_source == "estimated_fallback"
    assert result.finish_reason is None