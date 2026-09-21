import pytest

from app.configuration import load_benchmark_dataset, load_models, load_routing_config
from app.engine import build_provider
from app.schemas import TaskType
from app.settings import Settings


def test_model_registry_has_three_configured_tiers() -> None:
    models = load_models()

    assert [model.tier for model in models] == ["small", "medium", "large"]
    assert all(model.historical_success_rate > 0 for model in models)
    assert all(model.input_price_per_million > 0 for model in models)


def test_benchmark_dataset_is_balanced_and_versioned() -> None:
    dataset = load_benchmark_dataset("cora-v1")

    assert len(dataset.fixtures) == 24
    assert sum(item.split == "development" for item in dataset.fixtures) == 8
    assert sum(item.split == "evaluation" for item in dataset.fixtures) == 16
    assert {item.task_type for item in dataset.fixtures} == {
        task for task in TaskType if task != TaskType.AUTO
    }
    assert all(len(item.verification_methods) >= 2 for item in dataset.fixtures)


def test_routing_priors_cover_every_complexity_and_tier() -> None:
    routing = load_routing_config()
    priors = routing["pass_priors"]

    assert set(priors) == {"low", "medium", "high"}
    assert all(set(by_tier) == {"small", "medium", "large"} for by_tier in priors.values())
    assert routing["optimization"] == {
        "minimum_input_tokens": 80,
        "dense_input_threshold": 0.85,
        "low_redundancy_threshold": 0.05,
        "information_risk": {
            "conservative": 0.02,
            "balanced": 0.08,
            "aggressive": 0.18,
            "reserved_marker": 0.10,
            "code_bypass": 0.02,
            "dense_bypass": 0.05,
        },
    }


def test_live_modes_require_authentication_and_bootstrap_key() -> None:
    settings = Settings(
        mode="azure",
        azure_endpoint="https://example.openai.azure.com",
        azure_api_key="test-key",
        azure_deployment_small="small",
        azure_deployment_medium="medium",
        azure_deployment_large="large",
    )

    with pytest.raises(RuntimeError, match="CORA_REQUIRE_API_KEY"):
        settings.validate_operating_posture()


def test_azure_mode_never_silently_falls_back_to_mock() -> None:
    with pytest.raises(RuntimeError, match="not fully configured"):
        build_provider(Settings(mode="azure"))


def test_live_operating_posture_accepts_authenticated_configuration() -> None:
    settings = Settings(
        mode="azure",
        require_api_key=True,
        bootstrap_api_key="cora_test_bootstrap_key_123456789",
        azure_endpoint="https://example.openai.azure.com",
        azure_api_key="test-key",
        azure_deployment_small="small",
        azure_deployment_medium="medium",
        azure_deployment_large="large",
    )

    settings.validate_operating_posture()


def test_vaeg_active_mode_is_unavailable_before_promotion() -> None:
    with pytest.raises(ValueError, match="promotion gates"):
        Settings(
            vaeg_mode="active",
            vaeg_promotion_artifact_sha256="a" * 64,
        )


def test_legacy_boolean_maps_to_candidate_for_compatibility() -> None:
    assert Settings().effective_vaeg_mode() == "legacy"
    assert Settings(vaeg_enabled=True).effective_vaeg_mode() == "candidate"
    assert Settings(vaeg_enabled=True, vaeg_mode="shadow").effective_vaeg_mode() == "shadow"
