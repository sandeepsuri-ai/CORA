from __future__ import annotations

import sys
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from app.plugin_runtime import PluginRuntimeDependencies, build_plugin_runtime
from app.plugins import PluginStatus
from app.settings import Settings


OPTIONAL_MODULES = {"llmlingua", "litellm", "trulens", "semantic_router"}


def test_defaults_are_disabled_deterministic_and_import_no_optional_modules() -> None:
    before = OPTIONAL_MODULES & sys.modules.keys()

    first = build_plugin_runtime(Settings())
    second = build_plugin_runtime(Settings())

    assert OPTIONAL_MODULES & sys.modules.keys() == before
    assert [item.manifest for item in first.registrations] == [
        item.manifest for item in second.registrations
    ]
    assert len(first.registrations) == 5
    assert all(item.status is PluginStatus.DISABLED for item in first.readiness)
    assert all(not item.enabled and not item.ready for item in first.readiness)


def test_enabled_injected_hooks_are_ready_without_optional_packages() -> None:
    def compressor_factory() -> Any:
        return object()

    def completion(**kwargs: Any) -> dict[str, Any]:
        return {"choices": [{"message": {"content": "ok"}}]}

    def evaluator(value: Any) -> Any:
        return value

    route_layer = object()
    transport = httpx.MockTransport(lambda request: httpx.Response(204))
    settings = Settings(
        llmlingua_enabled=True,
        litellm_enabled=True,
        litellm_allowed_providers="openai,azure",
        trulens_enabled=True,
        semantic_router_enabled=True,
        otlp_enabled=True,
        otlp_endpoint="https://collector.example.test/v1/logs",
        otlp_allowed_hosts="collector.example.test",
    )

    runtime = build_plugin_runtime(
        settings,
        dependencies=PluginRuntimeDependencies(
            llmlingua_compressor_factory=compressor_factory,
            litellm_completion=completion,
            trulens_evaluator=evaluator,
            semantic_route_layer=route_layer,
            otlp_transport=transport,
        ),
        availability_check=lambda module_name: False,
    )

    assert all(item.status is PluginStatus.READY for item in runtime.readiness)
    assert all(item.ready for item in runtime.readiness)
    assert runtime.llmlingua.config.enabled is True
    assert runtime.litellm.health() is True
    assert runtime.trulens.enabled is True
    assert runtime.semantic_router.enabled is True
    assert runtime.otlp.enabled is True
    assert runtime.semantic_router._route_layer is route_layer


def test_enabled_missing_optional_dependencies_degrade_without_importing() -> None:
    settings = Settings(
        llmlingua_enabled=True,
        litellm_enabled=True,
        litellm_allowed_providers="openai",
        trulens_enabled=True,
        semantic_router_enabled=True,
    )

    runtime = build_plugin_runtime(
        settings,
        availability_check=lambda module_name: False,
    )

    by_id = {item.plugin_id: item for item in runtime.readiness}
    assert by_id["llmlingua"].status is PluginStatus.DEGRADED
    assert by_id["litellm"].status is PluginStatus.DEGRADED
    assert by_id["trulens-response-verifier"].status is PluginStatus.DEGRADED
    assert by_id["semantic-router-task-profiler"].status is PluginStatus.DEGRADED
    assert all(not item.ready for item in by_id.values())


@pytest.mark.parametrize(
    "values",
    [
        {"litellm_enabled": True},
        {
            "litellm_enabled": True,
            "litellm_allowed_providers": "openai",
            "litellm_api_base": "http://gateway.example/v1",
            "litellm_allowed_hosts": "gateway.example",
        },
        {
            "litellm_enabled": True,
            "litellm_allowed_providers": "openai",
            "litellm_api_base": "https://127.0.0.1/v1",
            "litellm_allowed_hosts": "127.0.0.1",
        },
        {"otlp_enabled": True},
        {
            "otlp_enabled": True,
            "otlp_endpoint": "https://collector.example/v1/logs",
            "otlp_allowed_hosts": "other.example",
        },
        {
            "otlp_enabled": True,
            "otlp_endpoint": "https://collector.example/v1/logs",
            "otlp_allowed_hosts": "collector.example",
            "otlp_queue_capacity": 10,
            "otlp_batch_size": 11,
        },
    ],
)
def test_unsafe_egress_settings_are_rejected(values: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Settings(**values)