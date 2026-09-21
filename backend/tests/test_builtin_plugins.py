import asyncio

from app.engine import MODELS, profile_request
from app.intelligence import (
    HistoricalPassProbabilityModel,
    PassProbabilityCandidate,
    PassProbabilityRouterAdapter,
    PassProbabilityRoutingContext,
    PriorPassProbabilityModel,
)
from app.optimization_models import RestoreRequest
from app.optimizers import NoOpOptimizer, builtin_optimizer_plugin_registrations
from app.optimizers import builtin_plugin_registrations
from app.plugins import (
    ModelRouter,
    PluginImplementation,
    PluginKind,
    PluginRegistry,
    ResponseVerifier,
    ReversibleStore,
)
from app.reference_store import (
    LocalReferenceStore,
    LocalReferenceStorePlugin,
    ReferencePutRequest,
)
from app.schemas import AgentRunRequest, TaskType
from app.verification import (
    BuiltinResponseVerifier,
    VerificationPluginRequest,
    verification_passed,
    verify,
)


def test_optimizer_plugins_register_with_deterministic_metadata() -> None:
    first = builtin_optimizer_plugin_registrations()
    second = builtin_optimizer_plugin_registrations()

    assert [item.manifest for item in first] == [item.manifest for item in second]
    assert [item.manifest.plugin_id for item in first] == sorted(
        item.manifest.plugin_id for item in first
    )
    assert {item.manifest.plugin_id for item in first} == {
        "builtin-code",
        "builtin-conversation",
        "builtin-json",
        "builtin-log",
        "builtin-noop",
        "builtin-rag",
        "builtin-text",
        "builtin-tool-output",
    }
    assert all(item.manifest.kind is PluginKind.CONTEXT_OPTIMIZER for item in first)
    assert all(
        item.manifest.implementation is PluginImplementation.BUILTIN
        and item.manifest.data_egress is False
        and item.manifest.capabilities
        for item in first
    )
    PluginRegistry.with_defaults(first)


def test_optimizer_direct_identity_and_version_remain_compatible() -> None:
    optimizer = NoOpOptimizer()

    assert optimizer.optimizer_id == "builtin-noop"
    assert optimizer.plugin_kind == "context_optimizer"
    assert optimizer.plugin_version == "1.0.0"
    assert optimizer.version == "1.0"


def test_all_builtin_registrations_are_structural_and_deterministic() -> None:
    first = builtin_plugin_registrations()
    second = builtin_plugin_registrations()

    assert [item.manifest for item in first] == [item.manifest for item in second]
    assert [
        (item.manifest.kind.value, item.manifest.plugin_id) for item in first
    ] == sorted(
        (item.manifest.kind.value, item.manifest.plugin_id) for item in first
    )
    assert {item.manifest.kind for item in first} == {
        PluginKind.CONTEXT_OPTIMIZER,
        PluginKind.MODEL_ROUTER,
        PluginKind.RESPONSE_VERIFIER,
        PluginKind.REVERSIBLE_STORE,
    }
    assert all(
        item.manifest.implementation is PluginImplementation.BUILTIN
        and item.manifest.data_egress is False
        and item.manifest.capabilities
        for item in first
    )
    registry = PluginRegistry.with_defaults(first)
    assert isinstance(
        registry.lookup(
            PluginKind.RESPONSE_VERIFIER, "builtin-response-verifier"
        ).plugin,
        ResponseVerifier,
    )
    assert isinstance(
        registry.lookup(
            PluginKind.REVERSIBLE_STORE, "builtin-local-reference-store"
        ).plugin,
        ReversibleStore,
    )
    assert isinstance(
        registry.lookup(
            PluginKind.MODEL_ROUTER, "builtin-prior-pass-probability"
        ).plugin,
        ModelRouter,
    )


def test_response_verifier_preserves_mandatory_failures_and_direct_api() -> None:
    request = AgentRunRequest(
        prompt="Calculate 6 times 7",
        task_type=TaskType.COMPLEX_REASONING,
        expected_answer=42,
    )
    profile = profile_request(request)
    direct = verify(43, request, profile, MODELS[0])
    wrapped = BuiltinResponseVerifier().verify(
        VerificationPluginRequest(43, request, profile, MODELS[0])
    )

    assert verification_passed(direct) is False
    assert any(item.mandatory and not item.passed for item in direct)
    assert wrapped.mandatory is True
    assert wrapped.passed is False


def test_reference_store_plugin_preserves_scope_and_safe_missing_behavior() -> None:
    store = LocalReferenceStore()
    plugin = LocalReferenceStorePlugin(store)
    reference = asyncio.run(
        plugin.put(
            ReferencePutRequest(
                content="original",
                segment_id="context-0",
                tenant_id="tenant-a",
                project_id="project-a",
                run_id="run-a",
            )
        )
    )

    assert reference is not None
    restored = asyncio.run(
        plugin.get(
            RestoreRequest(
                reference_ids=[reference.reference_id],
                tenant_id="tenant-a",
                project_id="project-a",
                run_id="run-a",
            )
        )
    )
    assert restored.found is True
    assert restored.content is not None
    assert restored.content.text == "original"
    for tenant_id, project_id, run_id in (
        ("tenant-b", "project-a", "run-a"),
        ("tenant-a", "project-b", "run-a"),
        ("tenant-a", "project-a", "run-b"),
    ):
        denied = asyncio.run(
            plugin.get(
                RestoreRequest(
                    reference_ids=[reference.reference_id],
                    tenant_id=tenant_id,
                    project_id=project_id,
                    run_id=run_id,
                )
            )
        )
        assert denied.found is False
        assert denied.missing_reference_ids == [reference.reference_id]

    skipped = asyncio.run(
        plugin.put(
            ReferencePutRequest(
                content="secret",
                segment_id="context-1",
                tenant_id="tenant-a",
                project_id="project-a",
                retention_mode="metadata_only",
            )
        )
    )
    assert skipped is None
    assert store.get(
        reference.reference_id,
        tenant_id="tenant-a",
        project_id="project-a",
    ) is not None


def test_pass_probability_adapter_returns_features_without_execution_policy() -> None:
    model = PriorPassProbabilityModel(
        {"low": {"small": 0.8, "large": 0.95}}, "test"
    )
    adapter = PassProbabilityRouterAdapter(model, "test-pass-probability")
    context = PassProbabilityRoutingContext("low", "classification", "low")
    candidates = (
        PassProbabilityCandidate("small", 0.7),
        PassProbabilityCandidate("large", 0.9),
    )

    decisions = adapter.rank(context, candidates)

    assert [decision.candidate for decision in decisions] == list(candidates)
    assert decisions[0].pass_probability == model.predict(
        "low", "small", "classification", "low", 0.8, 0.7
    )
    assert not hasattr(adapter, "generate")
    assert not hasattr(adapter, "execute")


def test_historical_pass_probability_can_register_without_owning_policy() -> None:
    prior = PriorPassProbabilityModel(
        {"low": {"small": 0.8}}, "test"
    )
    historical = HistoricalPassProbabilityModel(prior, lambda *_: (0, 0))

    registrations = builtin_plugin_registrations(
        historical_pass_model=historical
    )

    router_ids = [
        item.manifest.plugin_id
        for item in registrations
        if item.manifest.kind is PluginKind.MODEL_ROUTER
    ]
    assert router_ids == [
        "builtin-historical-pass-probability",
        "builtin-prior-pass-probability",
    ]