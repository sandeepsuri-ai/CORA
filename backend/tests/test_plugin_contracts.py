import asyncio

import pytest
from pydantic import ValidationError

from app.optimizers import NoOpOptimizer
from app.plugins import (
    ContextAnalyzer,
    ContextOptimizer,
    GuardrailProvider,
    NoOpContextAnalyzer,
    NoOpGuardrailProvider,
    NoOpRoutingPolicyLearner,
    NoOpTelemetryExporter,
    OperationStatus,
    PluginImplementation,
    PluginKind,
    PluginManifest,
    PluginRegistration,
    PluginRegistry,
    PluginStatus,
    RoutingPolicyLearner,
    TelemetryExporter,
)


def _manifest(
    plugin_id: str,
    kind: PluginKind,
    *,
    implementation: PluginImplementation = PluginImplementation.BUILTIN,
) -> PluginManifest:
    return PluginManifest(
        plugin_id=plugin_id,
        kind=kind,
        version="1.2.3",
        implementation=implementation,
        capabilities=("zeta", "alpha"),
    )


def test_existing_optimizer_contract_is_reused() -> None:
    optimizer: ContextOptimizer = NoOpOptimizer()

    assert optimizer.optimizer_id == "builtin-noop"


def test_protocols_are_runtime_structural() -> None:
    assert isinstance(NoOpContextAnalyzer(), ContextAnalyzer)
    assert isinstance(NoOpGuardrailProvider(), GuardrailProvider)
    assert isinstance(NoOpTelemetryExporter(), TelemetryExporter)
    assert isinstance(NoOpRoutingPolicyLearner(), RoutingPolicyLearner)


def test_manifest_is_immutable_normalized_and_validated() -> None:
    manifest = _manifest("builtin-analyzer", PluginKind.CONTEXT_ANALYZER)

    assert manifest.capabilities == ("alpha", "zeta")
    with pytest.raises(ValidationError):
        manifest.plugin_id = "changed"
    with pytest.raises(ValidationError):
        _manifest(" ", PluginKind.CONTEXT_ANALYZER)
    with pytest.raises(ValidationError):
        PluginManifest(
            plugin_id="bad-version",
            kind=PluginKind.CONTEXT_ANALYZER,
            version="1.0",
            implementation=PluginImplementation.BUILTIN,
        )
    with pytest.raises(ValidationError):
        PluginManifest(
            plugin_id="inconsistent",
            kind=PluginKind.CONTEXT_ANALYZER,
            version="1.0.0",
            implementation=PluginImplementation.ADAPTER,
            available=False,
        )


def test_default_noops_register_and_report_disabled_behavior() -> None:
    registry = PluginRegistry.with_defaults()
    analyzer = registry.lookup(PluginKind.CONTEXT_ANALYZER, "noop-context-analyzer")
    guardrail = registry.lookup(
        PluginKind.GUARDRAIL_PROVIDER, "noop-guardrail-provider"
    )
    telemetry = registry.lookup(
        PluginKind.TELEMETRY_EXPORTER, "noop-telemetry-exporter"
    )
    learner = registry.lookup(
        PluginKind.ROUTING_POLICY_LEARNER, "noop-routing-policy-learner"
    )

    assert analyzer.manifest.status is PluginStatus.DISABLED
    assert analyzer.readiness.ready is False
    analysis = analyzer.plugin.analyze(None, None)
    assert analysis.status is OperationStatus.NOT_APPLICABLE
    invalid_output = asyncio.run(
        guardrail.plugin.check_output({}, structurally_valid=False)
    )
    assert invalid_output.status is OperationStatus.REJECTED
    assert invalid_output.allowed is False
    valid_output = asyncio.run(
        guardrail.plugin.check_output({}, structurally_valid=True)
    )
    assert valid_output.status is OperationStatus.NOT_APPLICABLE
    assert valid_output.allowed is True
    export = asyncio.run(telemetry.plugin.export([{"event": "redacted"}]))
    assert export.exported_count == 0
    assert export.dropped_count == 1
    proposal = asyncio.run(learner.plugin.propose())
    assert proposal.status is OperationStatus.NOT_APPLICABLE
    assert proposal.value is None


def test_builtin_registration_and_duplicate_rejection() -> None:
    registration = PluginRegistration(
        _manifest("builtin-optimizer", PluginKind.CONTEXT_OPTIMIZER),
        NoOpOptimizer(),
    )
    registry = PluginRegistry.with_defaults([registration])

    assert registry.lookup(
        PluginKind.CONTEXT_OPTIMIZER, "builtin-optimizer"
    ).plugin is registration.plugin
    with pytest.raises(ValueError, match="already registered"):
        registry.register(registration)


def test_kind_mismatch_and_invalid_plugin_are_rejected() -> None:
    registry = PluginRegistry()

    with pytest.raises(ValueError, match="declares kind"):
        registry.register(
            PluginRegistration(
                _manifest("noop-context-analyzer", PluginKind.TELEMETRY_EXPORTER),
                NoOpContextAnalyzer(),
            )
        )
    with pytest.raises(TypeError, match="missing callable methods: rank"):
        registry.register(
            PluginRegistration(
                _manifest("invalid-router", PluginKind.MODEL_ROUTER), object()
            )
        )


def test_registry_outputs_are_deterministic_and_inspectable() -> None:
    first = PluginRegistration(
        _manifest("z-provider", PluginKind.MODEL_PROVIDER),
        _ModelProvider(),
    )
    second = PluginRegistration(
        _manifest("a-analyzer", PluginKind.CONTEXT_ANALYZER),
        _Analyzer(),
    )
    registry = PluginRegistry()
    registry.register_many([first, second])

    assert [(item.kind.value, item.plugin_id) for item in registry.manifests()] == [
        ("context_analyzer", "a-analyzer"),
        ("model_provider", "z-provider"),
    ]
    assert [item.plugin_id for item in registry.readiness()] == [
        "a-analyzer",
        "z-provider",
    ]
    assert registry.manifests()[0].model_dump(mode="json")["implementation"] == "builtin"


def test_missing_optional_plugin_degrades_without_importing() -> None:
    registry = PluginRegistry.with_defaults()

    missing = registry.lookup(
        PluginKind.RESPONSE_VERIFIER,
        "trulens",
        optional_dependency="trulens-eval",
    )

    assert missing.plugin is None
    assert missing.manifest.available is False
    assert missing.manifest.status is PluginStatus.DEGRADED
    assert missing.readiness.ready is False
    assert missing.readiness.optional_dependency == "trulens-eval"
    assert "not available" in missing.readiness.reason


class _Analyzer:
    def analyze(self, content: object, profile: object) -> object:
        return object()


class _ModelProvider:
    def generate(self, model: object, request: object, profile: object) -> object:
        return object()

    def health(self) -> bool:
        return True