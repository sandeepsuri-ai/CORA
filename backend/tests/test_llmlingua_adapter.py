import asyncio
import builtins
import importlib
import sys
import time

from app.engine import profile_request
from app.optimization_models import ContentBundle
from app.plugins import ContextOptimizer, PluginImplementation, PluginKind, PluginRegistry, PluginStatus
from app.schemas import AgentRunRequest


def _module():
    return importlib.import_module("app.adapters.llmlingua")


def _profile(context: str, *, high_risk: bool = False):
    profile = profile_request(
        AgentRunRequest(prompt="Summarize the context", context=context)
    )
    return profile.model_copy(update={"risk_level": "high"}) if high_risk else profile


def _fallback_reason(result) -> str:
    return next(
        item.removeprefix("fallback_reason:")
        for item in result.invariants_checked
        if item.startswith("fallback_reason:")
    )


class _Compressor:
    def __init__(self, output: str, *, delay: float = 0) -> None:
        self.output = output
        self.delay = delay

    def compress_prompt(self, prompt: str, *, rate: float) -> dict[str, str]:
        assert prompt
        assert 0 < rate <= 1
        if self.delay:
            time.sleep(self.delay)
        return {"compressed_prompt": self.output}


def test_import_has_no_llmlingua_side_effect(monkeypatch) -> None:
    sys.modules.pop("app.adapters.llmlingua", None)
    real_import = builtins.__import__
    imported: list[str] = []

    def tracking_import(name, *args, **kwargs):
        if name == "llmlingua" or name.startswith("llmlingua."):
            imported.append(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", tracking_import)
    importlib.import_module("app.adapters.llmlingua")

    assert imported == []


def test_missing_package_registers_as_degraded_and_can_be_looked_up(monkeypatch) -> None:
    module = _module()
    monkeypatch.setattr(module, "find_spec", lambda name: None)

    registration = module.llmlingua_plugin_registration(
        module.LLMLinguaConfig(enabled=True)
    )
    registry = PluginRegistry()
    registry.register(registration)
    lookup = registry.lookup(PluginKind.CONTEXT_OPTIMIZER, "llmlingua")

    assert lookup.plugin is registration.plugin
    assert lookup.manifest.implementation is PluginImplementation.ADAPTER
    assert lookup.manifest.status is PluginStatus.DEGRADED
    assert lookup.readiness.ready is False
    assert lookup.readiness.optional_dependency == "llmlingua"


def test_disabled_adapter_is_structural_and_falls_back_without_factory() -> None:
    module = _module()
    factory_called = False

    def factory():
        nonlocal factory_called
        factory_called = True
        raise AssertionError("disabled adapter loaded its dependency")

    optimizer: ContextOptimizer = module.LLMLinguaOptimizer(
        compressor_factory=factory
    )
    content = ContentBundle.from_text("alpha beta gamma")
    plan = asyncio.run(optimizer.analyze(content, _profile(content.text)))
    result = asyncio.run(optimizer.compress(content, plan))

    assert callable(optimizer.analyze)
    assert callable(optimizer.compress)
    assert callable(optimizer.restore)
    assert plan.skip_reason == "adapter_disabled"
    assert result.optimized.model_dump() == content.model_dump()
    assert result.changed is False
    assert _fallback_reason(result) == "adapter_disabled"
    assert factory_called is False


def test_timeout_returns_original_content() -> None:
    module = _module()
    content = ContentBundle.from_text("alpha beta gamma. alpha beta gamma.")
    optimizer = module.LLMLinguaOptimizer(
        module.LLMLinguaConfig(enabled=True, timeout_seconds=0.01),
        compressor_factory=lambda: _Compressor("alpha beta gamma.", delay=0.05),
    )
    plan = asyncio.run(optimizer.analyze(content, _profile(content.text)))

    result = asyncio.run(optimizer.compress(content, plan))

    assert result.optimized.text == content.text
    assert result.changed is False
    assert _fallback_reason(result) == "timeout"


def test_oversized_input_is_bypassed_before_factory_use() -> None:
    module = _module()
    factory_called = False

    def factory():
        nonlocal factory_called
        factory_called = True
        return _Compressor("short")

    content = ContentBundle.from_text("x" * 11)
    optimizer = module.LLMLinguaOptimizer(
        module.LLMLinguaConfig(enabled=True, max_input_characters=10),
        compressor_factory=factory,
    )
    plan = asyncio.run(optimizer.analyze(content, _profile(content.text)))
    result = asyncio.run(optimizer.compress(content, plan))

    assert plan.skip_reason == "input_too_large"
    assert result.optimized.text == content.text
    assert _fallback_reason(result) == "input_too_large"
    assert factory_called is False


def test_injected_compressor_succeeds_with_local_measurements() -> None:
    module = _module()
    content = ContentBundle.from_text("Alpha beta gamma. Alpha beta gamma.")
    optimizer = module.LLMLinguaOptimizer(
        module.LLMLinguaConfig(enabled=True),
        compressor_factory=lambda: _Compressor("Alpha beta gamma."),
    )
    plan = asyncio.run(optimizer.analyze(content, _profile(content.text)))

    result = asyncio.run(optimizer.compress(content, plan))

    assert result.optimized.text == "Alpha beta gamma."
    assert result.changed is True
    assert result.tokens_saved > 0
    assert result.duration_ms >= 0
    assert result.token_metric_source == "measured_local"


def test_quality_regression_falls_back_to_original() -> None:
    module = _module()
    content = ContentBundle.from_text(
        "Alpha beta gamma delta epsilon zeta eta theta iota kappa."
    )
    optimizer = module.LLMLinguaOptimizer(
        module.LLMLinguaConfig(enabled=True),
        compressor_factory=lambda: _Compressor("Alpha."),
    )
    plan = asyncio.run(optimizer.analyze(content, _profile(content.text)))

    result = asyncio.run(optimizer.compress(content, plan))

    assert result.optimized.text == content.text
    assert result.changed is False
    assert _fallback_reason(result) == "quality_risk"


def test_exact_and_high_risk_inputs_are_bypassed() -> None:
    module = _module()
    optimizer = module.LLMLinguaOptimizer(
        module.LLMLinguaConfig(enabled=True),
        compressor_factory=lambda: _Compressor("unused"),
    )
    exact = ContentBundle.from_text("Return this exact quote verbatim.")
    high_risk = ContentBundle.from_text("Approve or reject this campaign.")

    exact_plan = asyncio.run(optimizer.analyze(exact, _profile(exact.text)))
    risk_plan = asyncio.run(
        optimizer.analyze(high_risk, _profile(high_risk.text, high_risk=True))
    )

    assert exact_plan.skip_reason == "exactness_bypass"
    assert risk_plan.skip_reason == "high_risk_bypass"


def test_manifest_and_result_include_mit_implementation_attribution() -> None:
    module = _module()
    registration = module.llmlingua_plugin_registration(
        module.LLMLinguaConfig(enabled=True),
        compressor_factory=lambda: _Compressor("Alpha beta gamma."),
    )
    content = ContentBundle.from_text("Alpha beta gamma. Alpha beta gamma.")
    plan = asyncio.run(registration.plugin.analyze(content, _profile(content.text)))
    result = asyncio.run(registration.plugin.compress(content, plan))

    assert "implementation:Microsoft/LLMLingua" in registration.manifest.capabilities
    assert "license:MIT" in registration.manifest.capabilities
    assert "implementation:Microsoft/LLMLingua" in result.invariants_checked
    assert "license:MIT" in result.invariants_checked