from __future__ import annotations

from dataclasses import replace
from typing import Any

from fastapi.testclient import TestClient

from app.adapters.trulens_verifier import TruLensEvaluation
from app.database import RunStore
from app.engine import CoraEngine
from app.plugin_runtime import PluginRuntimeDependencies, build_plugin_runtime
from app.plugins import OperationStatus, PluginStatus, TelemetryExportResult
from app.schemas import AgentRunRequest, RunState
from app.settings import Settings
from app.telemetry import TelemetryEvent


def test_engine_accepts_injected_plugin_runtime(tmp_path) -> None:
    settings = Settings()
    runtime = build_plugin_runtime(settings, availability_check=lambda _: False)

    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'plugins.db').as_posix()}"),
        settings=settings,
        plugin_runtime=runtime,
    )

    assert engine.plugin_runtime is runtime
    assert all(item.status is PluginStatus.DISABLED for item in runtime.readiness)


def test_plugins_api_is_deterministic_safe_and_distinguishes_implementations(
    tmp_path, monkeypatch,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'module-app.db').as_posix()}"
    monkeypatch.setenv("CORA_DATABASE_URL", database_url)
    from app.main import create_app

    client = TestClient(
        create_app(f"sqlite:///{(tmp_path / 'plugin-api.db').as_posix()}")
    )

    first = client.get("/api/v1/plugins")
    second = client.get("/api/v1/plugins")

    assert first.status_code == 200
    assert first.json() == second.json()
    plugins = first.json()["plugins"]
    assert plugins == sorted(plugins, key=lambda item: (item["kind"], item["plugin_id"]))
    assert {"mocked", "builtin", "adapter"} <= {
        item["implementation"] for item in plugins
    }
    assert all(
        {
            "installed",
            "available",
            "enabled",
            "status",
            "health",
            "version",
            "capabilities",
            "data_egress",
            "last_error",
            "fallback_reason",
        }
        <= item.keys()
        for item in plugins
    )
    assert "api_key" not in first.text.casefold()
    assert "endpoint" not in first.text.casefold()


def _engine(tmp_path, settings: Settings, dependencies=None) -> CoraEngine:
    runtime = build_plugin_runtime(
        settings,
        dependencies=dependencies,
        availability_check=lambda _: False,
    )
    return CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'engine.db').as_posix()}"),
        settings=settings,
        plugin_runtime=runtime,
    )


def _trace(response) -> str:
    return "\n".join(event.detail for event in response.trace)


class _Compressor:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    def compress_prompt(self, prompt: str, *, rate: float) -> str:
        self.calls += 1
        if self.fail:
            raise RuntimeError("compressor unavailable")
        return "alpha beta gamma delta epsilon"


def test_llmlingua_candidate_runs_before_builtin_with_quality_gates(tmp_path) -> None:
    compressor = _Compressor()
    settings = Settings(llmlingua_enabled=True)
    engine = _engine(
        tmp_path,
        settings,
        PluginRuntimeDependencies(llmlingua_compressor_factory=lambda: compressor),
    )
    context = " ".join(["alpha beta gamma delta epsilon"] * 120)

    response = engine.run(
        AgentRunRequest(
            prompt="Summarize the context",
            context=context,
            optimize_context=True,
            optimization_mode="balanced",
            compare_baseline=False,
        ),
        persist=False,
    )

    assert response.status is RunState.COMPLETED
    assert response.context_optimization is not None
    assert response.context_optimization.optimizer_id == "llmlingua"
    assert response.context_optimization.changed is True
    assert compressor.calls == 1
    assert "adapter=llmlingua version=1.0.0 action=invoked result=accepted_by_quality_gates" in _trace(response)


def test_llmlingua_failure_falls_back_to_builtin_or_original(tmp_path) -> None:
    compressor = _Compressor(fail=True)
    engine = _engine(
        tmp_path,
        Settings(llmlingua_enabled=True),
        PluginRuntimeDependencies(llmlingua_compressor_factory=lambda: compressor),
    )
    context = " ".join(["alpha beta gamma delta epsilon"] * 120)

    response = engine.run(
        AgentRunRequest(
            prompt="Summarize the context",
            context=context,
            optimize_context=True,
            optimization_mode="balanced",
            compare_baseline=False,
        ),
        persist=False,
    )

    assert response.status is RunState.COMPLETED
    assert response.context_optimization is not None
    assert response.context_optimization.optimizer_id != "llmlingua"
    assert "adapter=llmlingua version=1.0.0 action=fallback reason=compressor_error; next=builtin" in _trace(response)


def test_litellm_transports_the_cora_selected_model_only(tmp_path) -> None:
    calls: list[dict[str, Any]] = []

    def completion(**payload: Any) -> dict[str, Any]:
        calls.append(payload)
        return {
            "choices": [{"message": {"content": '{"label":"account_access"}'}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 4},
        }

    engine = _engine(
        tmp_path,
        Settings(litellm_enabled=True, litellm_allowed_providers="mock"),
        PluginRuntimeDependencies(litellm_completion=completion),
    )

    response = engine.run(
        AgentRunRequest(
            prompt="Classify this account access ticket",
            compare_baseline=False,
        ),
        persist=False,
    )

    assert response.status is RunState.COMPLETED
    assert len(calls) == 1
    assert calls[0]["model"] == response.attempts[0].model_id
    assert "action=invoked selected_model=" in _trace(response)
    assert "routing_authority=cora" in _trace(response)


def test_litellm_failure_remains_under_cora_fallback_control(tmp_path) -> None:
    def completion(**_: Any) -> Any:
        raise TimeoutError("upstream timeout")

    engine = _engine(
        tmp_path,
        Settings(litellm_enabled=True, litellm_allowed_providers="mock"),
        PluginRuntimeDependencies(litellm_completion=completion),
    )

    response = engine.run(
        AgentRunRequest(
            prompt="Classify this account access ticket",
            compare_baseline=False,
        ),
        persist=False,
    )

    assert response.status is RunState.FAILED
    assert response.attempts
    assert all(attempt.error for attempt in response.attempts)
    assert "adapter=litellm version=0.1.0 action=fallback reason=transport_error:ProviderError" in _trace(response)
    assert "fallback_authority=cora" in _trace(response)


def test_trulens_runs_after_deterministic_gates_and_stays_advisory(tmp_path) -> None:
    calls = []

    def evaluator(value: Any) -> TruLensEvaluation:
        calls.append(value)
        return TruLensEvaluation(score=0.1, explanation="Advisory score only.")

    engine = _engine(
        tmp_path,
        Settings(trulens_enabled=True),
        PluginRuntimeDependencies(trulens_evaluator=evaluator),
    )

    response = engine.run(
        AgentRunRequest(
            prompt="Classify this account access ticket",
            compare_baseline=False,
        ),
        persist=False,
    )

    advisory = response.attempts[0].verification[-1]
    assert response.status is RunState.COMPLETED
    assert len(calls) == 1
    assert advisory.evaluator == "trulens-response-verifier"
    assert advisory.mandatory is False
    assert advisory.passed is False
    assert "authoritative=false implementation=injected" in _trace(response)


def test_trulens_cannot_approve_or_run_after_deterministic_failure(tmp_path) -> None:
    calls = []

    def evaluator(value: Any) -> TruLensEvaluation:
        calls.append(value)
        return TruLensEvaluation(score=1.0, explanation="Would approve.")

    engine = _engine(
        tmp_path,
        Settings(trulens_enabled=True),
        PluginRuntimeDependencies(trulens_evaluator=evaluator),
    )

    response = engine.run(
        AgentRunRequest(
            prompt="Classify this account access ticket",
            constraints={"required_terms": ["never-produced"]},
            compare_baseline=False,
        ),
        persist=False,
    )

    assert response.status is RunState.FAILED
    assert calls == []
    assert "action=bypassed reason=mandatory_deterministic_gate_failed" in _trace(response)


class _TelemetryExporter:
    enabled = True

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.events: list[TelemetryEvent] = []

    async def export(self, events) -> TelemetryExportResult:
        if self.fail:
            raise RuntimeError("collector outage")
        self.events.extend(events)
        return TelemetryExportResult(
            status=OperationStatus.COMPLETED,
            exported_count=len(events),
            dropped_count=0,
        )


def _otlp_engine(tmp_path, exporter: _TelemetryExporter) -> CoraEngine:
    settings = Settings(
        otlp_enabled=True,
        otlp_endpoint="https://collector.example.test/v1/logs",
        otlp_allowed_hosts="collector.example.test",
    )
    runtime = build_plugin_runtime(settings, availability_check=lambda _: False)
    runtime = replace(runtime, otlp=exporter)
    return CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'otlp.db').as_posix()}"),
        settings=settings,
        plugin_runtime=runtime,
    )


def test_otlp_receives_normalized_redacted_terminal_event(tmp_path) -> None:
    exporter = _TelemetryExporter()
    engine = _otlp_engine(tmp_path, exporter)

    response = engine.run(
        AgentRunRequest(
            prompt="Classify secret=topsecret sk-abcdefgh account ticket",
            compare_baseline=False,
        ),
        persist=False,
    )

    assert response.status is RunState.COMPLETED
    assert len(exporter.events) == 1
    event = exporter.events[0]
    assert isinstance(event, TelemetryEvent)
    assert event.name == "cora.run.completed"
    assert "prompt" not in event.attributes
    assert "context" not in event.attributes
    assert "answer" not in event.attributes
    assert "topsecret" not in str(event)
    assert "adapter=otlp-http-telemetry-exporter version=1.0.0 action=invoked" in _trace(response)


def test_otlp_exporter_outage_never_fails_request(tmp_path) -> None:
    engine = _otlp_engine(tmp_path, _TelemetryExporter(fail=True))

    response = engine.run(
        AgentRunRequest(
            prompt="Classify this account access ticket",
            compare_baseline=False,
        ),
        persist=False,
    )

    assert response.status is RunState.COMPLETED
    assert "action=fallback reason=export_error:RuntimeError" in _trace(response)


def test_semantic_router_adds_advisory_features_without_selecting_model(tmp_path) -> None:
    calls = []

    def route_layer(text: str) -> dict[str, Any]:
        calls.append(text)
        return {"name": "billing-intent", "similarity_score": 0.93}

    settings = Settings(semantic_router_enabled=True)
    baseline_engine = _engine(tmp_path, Settings())
    engine = _engine(
        tmp_path,
        settings,
        PluginRuntimeDependencies(semantic_route_layer=route_layer),
    )
    request = AgentRunRequest(
        prompt="Classify this account access ticket",
        compare_baseline=False,
    )

    baseline = baseline_engine.run(request, persist=False)
    response = engine.run(request, persist=False)

    assert len(calls) == 1
    assert response.attempts[0].model_id == baseline.attempts[0].model_id
    assert "advisory_features={\"semantic_route\":\"billing-intent\"" in _trace(response)
    assert "routing_authority=cora" in _trace(response)


def test_semantic_router_failure_falls_back_to_builtin_profile(tmp_path) -> None:
    def route_layer(_: str) -> Any:
        raise RuntimeError("route failure")

    engine = _engine(
        tmp_path,
        Settings(semantic_router_enabled=True),
        PluginRuntimeDependencies(semantic_route_layer=route_layer),
    )

    response = engine.run(
        AgentRunRequest(
            prompt="Classify this account access ticket",
            compare_baseline=False,
        ),
        persist=False,
    )

    assert response.status is RunState.COMPLETED
    assert "action=fallback reason=no_confident_advisory_profile" in _trace(response)


def test_enabled_missing_adapters_fall_back_without_optional_imports(tmp_path) -> None:
    settings = Settings(
        llmlingua_enabled=True,
        litellm_enabled=True,
        litellm_allowed_providers="mock",
        trulens_enabled=True,
        semantic_router_enabled=True,
    )
    engine = _engine(tmp_path, settings)

    response = engine.run(
        AgentRunRequest(
            prompt="Classify this account access ticket",
            compare_baseline=False,
        ),
        persist=False,
    )

    trace = _trace(response)
    assert response.status is RunState.COMPLETED
    assert "adapter=litellm version=0.1.0 action=fallback" in trace
    assert "adapter=trulens-response-verifier version=1.0.0 action=bypassed" in trace
    assert "adapter=semantic-router-task-profiler version=1.0.0 action=fallback" in trace