from __future__ import annotations

import importlib
import importlib.util
import ipaddress
import json
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

from ..plugins.manifest import (
    PluginImplementation,
    PluginKind,
    PluginManifest,
    PluginStatus,
)
from ..providers.base import Generation, ProviderError
from ..schemas import AgentRunRequest, ModelSpec, TaskProfile
from ..tokenization import estimate_tokens


CompletionCallable = Callable[..., Any]

_CAPABILITIES = (
    "cost_provenance:model_spec_estimated",
    "data_egress:configured_upstream",
    "license:mit-oss-boundary-review-required",
    "policy:cora-owned-routing-and-fallback",
    "security:https-host-allowlist",
    "security:provider-allowlist",
    "token_provenance:provider_reported_or_estimated",
    "transport:litellm-completion",
)


def litellm_manifest(
    *, enabled: bool = False, dependency_available: bool | None = None
) -> PluginManifest:
    available = (
        _dependency_available()
        if dependency_available is None
        else dependency_available
    )
    if not enabled:
        status = PluginStatus.DISABLED
        reason = "LiteLLM transport is disabled by default."
    elif not available:
        status = PluginStatus.DEGRADED
        reason = "Optional dependency 'litellm' is not available."
    else:
        status = PluginStatus.READY
        reason = None
    return PluginManifest(
        plugin_id=LiteLLMProvider.plugin_id,
        kind=PluginKind.MODEL_PROVIDER,
        version="0.1.0",
        implementation=PluginImplementation.ADAPTER,
        enabled=enabled,
        available=available,
        capabilities=_CAPABILITIES,
        data_egress=True,
        optional_dependency="litellm",
        status=status,
        reason=reason,
    )


class LiteLLMProvider:
    """Optional LiteLLM transport for a model already selected by CORA."""

    plugin_id = "litellm"
    plugin_kind = PluginKind.MODEL_PROVIDER

    def __init__(
        self,
        *,
        enabled: bool = False,
        completion: CompletionCallable | None = None,
        allowed_providers: Sequence[str] = (),
        api_base: str | None = None,
        allowed_hosts: Sequence[str] = (),
        api_key: str | None = None,
        timeout_s: float = 30.0,
    ) -> None:
        self._enabled = enabled
        self._completion = completion
        self._allowed_providers = frozenset(
            provider.strip().lower()
            for provider in allowed_providers
            if provider.strip()
        )
        self._api_base = api_base.rstrip("/") if api_base else None
        self._allowed_hosts = frozenset(
            host.strip().lower().rstrip(".")
            for host in allowed_hosts
            if host.strip()
        )
        self._api_key = api_key
        self._timeout_s = timeout_s
        self._configuration_error = self._validate_configuration()

    @property
    def manifest(self) -> PluginManifest:
        return litellm_manifest(
            enabled=self._enabled,
            dependency_available=(
                self._completion is not None or _dependency_available()
            ),
        )

    def health(self) -> bool:
        return (
            self._enabled
            and self._configuration_error is None
            and bool(self._allowed_providers)
            and (self._completion is not None or _dependency_available())
        )

    def generate(
        self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile
    ) -> Generation:
        self._require_ready()
        selected_model, target_provider = self._selected_target(model)
        if target_provider not in self._allowed_providers:
            raise ProviderError(
                "The selected model provider is not allowlisted for LiteLLM.",
                retryable=False,
            )

        payload = self._payload(selected_model, model, request, profile)
        completion = self._resolve_completion()
        started = time.perf_counter()
        try:
            response = completion(**payload)
        except Exception as error:
            retryable = _is_retryable(error)
            message = (
                "LiteLLM transport timed out."
                if _is_timeout(error)
                else "LiteLLM transport failed transiently."
                if retryable
                else "LiteLLM transport rejected the request."
            )
            raise ProviderError(message, retryable=retryable) from error

        latency_ms = max(1, round((time.perf_counter() - started) * 1000))
        return _normalize_response(response, request, profile, latency_ms)

    def _require_ready(self) -> None:
        if not self._enabled:
            raise ProviderError(
                "LiteLLM transport is disabled.", retryable=False
            )
        if self._configuration_error:
            raise ProviderError(self._configuration_error, retryable=False)
        if not self._allowed_providers:
            raise ProviderError(
                "LiteLLM requires an explicit provider allowlist.",
                retryable=False,
            )

    def _selected_target(self, model: ModelSpec) -> tuple[str, str]:
        selected_model = (model.deployment_name or model.model_id).strip()
        if not selected_model or "://" in selected_model:
            raise ProviderError(
                "The selected LiteLLM model is invalid.", retryable=False
            )
        if "/" in selected_model:
            target_provider = selected_model.split("/", 1)[0].lower()
        else:
            target_provider = model.provider.lower()
        if not target_provider or target_provider == self.plugin_id:
            raise ProviderError(
                "The selected LiteLLM model must identify its upstream provider.",
                retryable=False,
            )
        return selected_model, target_provider

    def _payload(
        self,
        selected_model: str,
        model: ModelSpec,
        request: AgentRunRequest,
        profile: TaskProfile,
    ) -> dict[str, Any]:
        user_content = request.prompt
        if request.context:
            user_content = f"{user_content}\n\nContext:\n{request.context}"
        output_limit = min(
            model.max_output_tokens,
            request.constraints.max_output_tokens
            or max(64, profile.estimated_output_tokens * 2),
        )
        payload: dict[str, Any] = {
            "model": selected_model,
            "messages": [{"role": "user", "content": user_content}],
            "max_tokens": output_limit,
            "timeout": self._timeout_s,
            "verbosity": request.constraints.verbosity,
        }
        if request.constraints.temperature is not None:
            payload["temperature"] = request.constraints.temperature
        if model.supports_reasoning_effort:
            payload["reasoning_effort"] = request.constraints.reasoning_effort
        if profile.expected_output_format == "json":
            payload["response_format"] = {"type": "json_object"}
        if self._api_base:
            payload["api_base"] = self._api_base
        if self._api_key:
            payload["api_key"] = self._api_key
        return payload

    def _resolve_completion(self) -> CompletionCallable:
        if self._completion is not None:
            return self._completion
        try:
            module = importlib.import_module("litellm")
        except (ImportError, ModuleNotFoundError) as error:
            raise ProviderError(
                "Optional dependency 'litellm' is unavailable.",
                retryable=False,
            ) from error
        completion = getattr(module, "completion", None)
        if not callable(completion):
            raise ProviderError(
                "Optional dependency 'litellm' has no completion callable.",
                retryable=False,
            )
        self._completion = completion
        return completion

    def _validate_configuration(self) -> str | None:
        if self._timeout_s <= 0:
            return "LiteLLM timeout must be greater than zero."
        if not self._api_base:
            return None
        parsed = urlsplit(self._api_base)
        hostname = (parsed.hostname or "").lower().rstrip(".")
        if (
            parsed.scheme != "https"
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            return "LiteLLM API base must be an HTTPS origin without credentials, query, or fragment."
        if hostname not in self._allowed_hosts:
            return "LiteLLM API base host is not allowlisted."
        if _is_non_public_host(hostname):
            return "LiteLLM API base host is not permitted."
        return None


def _dependency_available() -> bool:
    try:
        return importlib.util.find_spec("litellm") is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def _is_non_public_host(hostname: str) -> bool:
    if hostname == "localhost" or hostname.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return False
    return not address.is_global


def _value(value: Any, key: str, default: Any = None) -> Any:
    if isinstance(value, Mapping):
        return value.get(key, default)
    return getattr(value, key, default)


def _normalize_content(content: Any) -> Any:
    if not isinstance(content, list):
        return content
    parts: list[str] = []
    for part in content:
        if isinstance(part, str):
            parts.append(part)
            continue
        text = _value(part, "text")
        if isinstance(text, str):
            parts.append(text)
            continue
        value = _value(text, "value")
        if isinstance(value, str):
            parts.append(value)
    return "".join(parts)


def _normalize_response(
    response: Any,
    request: AgentRunRequest,
    profile: TaskProfile,
    latency_ms: int,
) -> Generation:
    choices = _value(response, "choices")
    if not isinstance(choices, Sequence) or isinstance(choices, (str, bytes)) or not choices:
        raise ProviderError("LiteLLM returned a malformed response.", retryable=True)
    choice = choices[0]
    message = _value(choice, "message")
    content = _normalize_content(_value(message, "content"))
    if content is None:
        raise ProviderError("LiteLLM returned a malformed response.", retryable=True)

    answer = content
    if profile.expected_output_format == "json" and isinstance(content, str):
        try:
            answer = json.loads(content)
        except json.JSONDecodeError:
            answer = content

    usage = _value(response, "usage", {})
    input_tokens = _nonnegative_int(_value(usage, "prompt_tokens"))
    output_tokens = _nonnegative_int(_value(usage, "completion_tokens"))
    if input_tokens is None or output_tokens is None:
        input_tokens = profile.estimated_input_tokens
        serialized = content if isinstance(content, str) else json.dumps(content)
        output_tokens = estimate_tokens(serialized)
        token_source = "estimated_fallback"
    else:
        token_source = "provider_reported"

    finish_reason = _value(choice, "finish_reason", "stop")
    return Generation(
        answer=answer,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
        token_source=token_source,
        finish_reason=str(finish_reason) if finish_reason is not None else None,
    )


def _nonnegative_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        normalized = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return normalized if normalized >= 0 else None


def _status_code(error: Exception) -> int | None:
    status = getattr(error, "status_code", None)
    if status is None:
        status = getattr(getattr(error, "response", None), "status_code", None)
    return _nonnegative_int(status)


def _is_timeout(error: Exception) -> bool:
    return isinstance(error, TimeoutError) or "timeout" in type(error).__name__.lower()


def _is_retryable(error: Exception) -> bool:
    if _is_timeout(error) or isinstance(error, ConnectionError):
        return True
    status = _status_code(error)
    return status in {408, 409, 429} or bool(status and status >= 500)


__all__ = ["LiteLLMProvider", "litellm_manifest"]