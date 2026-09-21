from pathlib import Path

from sqlalchemy import text

from app.database import RunStore
from app.engine import CoraEngine, Generation, ProviderError, rank_models
from app.cache import PersistentSemanticCache
from app.intelligence import (
    CalibrationSample,
    HashedSemanticCache,
    HistoricalPassProbabilityModel,
    PriorPassProbabilityModel,
    expected_calibration_error,
)
from app.schemas import AgentRunRequest, ModelSpec, TaskType


def test_calibration_error_is_zero_for_perfect_predictions() -> None:
    samples = [CalibrationSample(1.0, True), CalibrationSample(0.0, False)]

    assert expected_calibration_error(samples) == 0


def test_semantic_cache_reuses_near_duplicate_after_reverification(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'semantic.db').as_posix()}")
    cache = HashedSemanticCache(similarity_threshold=0.95)
    cora = CoraEngine(store, semantic_cache=cache)
    words = " ".join(f"topic{index}" for index in range(50))
    first_request = AgentRunRequest(
        prompt=f"Classify this support ticket {words}",
        project_id="project-a",
        retention_mode="full",
    )
    second_request = AgentRunRequest(
        prompt=f"Classify this support ticket {words} please",
        project_id="project-a",
        retention_mode="full",
    )

    first = cora.run(first_request)
    second = cora.run(second_request)

    assert first.cache_hit is False
    assert second.cache_hit is True
    assert second.cache_type == "semantic"
    assert second.cache_source_run_id == first.run_id
    assert second.attempts == []


def test_semantic_cache_is_project_isolated(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'isolated.db').as_posix()}")
    cora = CoraEngine(store)
    prompt = "Classify this support ticket with many stable words alpha beta gamma delta epsilon zeta eta theta iota kappa lambda"

    first = cora.run(AgentRunRequest(prompt=prompt, project_id="project-a", retention_mode="full"))
    second = cora.run(AgentRunRequest(prompt=f"{prompt} please", project_id="project-b", retention_mode="full"))

    assert first.status == "COMPLETED"
    assert second.cache_hit is False
    assert second.attempts


def test_semantic_cache_persists_across_engine_recreation(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'persistent-semantic.db').as_posix()}")
    words = " ".join(f"stable{index}" for index in range(50))
    request = AgentRunRequest(
        prompt=f"Classify support ticket {words}",
        project_id="project-a",
        retention_mode="full",
    )
    first = CoraEngine(store).run(request)
    second = CoraEngine(store).run(
        request.model_copy(update={"prompt": f"Classify support ticket {words} please"})
    )

    assert first.cache_hit is False
    assert second.cache_hit is True
    assert second.cache_type == "semantic"
    assert second.cache_source_run_id == first.run_id


def test_semantic_cache_skips_short_prompts(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'short-semantic.db').as_posix()}")
    cache = PersistentSemanticCache(store, similarity_threshold=0.8, min_tokens=8)
    engine = CoraEngine(store, semantic_cache=cache)
    request = AgentRunRequest(
        prompt="Classify short request",
        project_id="project-a",
        retention_mode="full",
    )

    first = engine.run(request)
    second = engine.run(request.model_copy(update={"prompt": "Classify short request please"}))

    assert first.cache_hit is False
    assert second.cache_hit is False


def test_poisoned_semantic_candidate_fails_reverification(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'poisoned-semantic.db').as_posix()}")
    cache = PersistentSemanticCache(store, similarity_threshold=0.8)
    engine = CoraEngine(store, semantic_cache=cache)
    words = " ".join(f"stable{index}" for index in range(30))
    request = AgentRunRequest(
        prompt=f"Classify this ticket {words}",
        task_type=TaskType.CLASSIFICATION,
        constraints={"required_terms": ["account_access"]},
        project_id="project-a",
        retention_mode="full",
    )
    poisoned = engine.run(request, persist=False).model_dump(mode="json")
    poisoned["answer"] = {"unexpected": "poison"}
    cache.put(
        engine._semantic_cache_scope(request),
        engine._semantic_cache_text(request),
        "poison-source",
        poisoned,
        confidence=1.0,
    )

    result = engine.run(
        request.model_copy(update={"prompt": f"Classify this ticket {words} please"})
    )

    assert result.cache_hit is False
    assert result.attempts


def test_historical_pass_probability_uses_task_specific_outcomes() -> None:
    prior = PriorPassProbabilityModel({"low": {"small": 0.8}}, "test")
    successful = HistoricalPassProbabilityModel(prior, lambda *_: (24, 24))
    failing = HistoricalPassProbabilityModel(prior, lambda *_: (0, 24))

    assert successful.predict("low", "small", "classification", "low") > failing.predict(
        "low", "small", "classification", "low"
    )


class _SmallTierMissProvider:
    def health(self) -> bool:
        return True

    def generate(self, model, request, profile):
        answer = (
            {"label": "unsupported"}
            if model.tier == "small"
            else {"label": "account_access"}
        )
        return Generation(answer, 12, 6, model.average_latency_ms)


def test_repeated_exact_family_failure_skips_economically_dominated_tier(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'route-memory.db').as_posix()}"
    request = AgentRunRequest(
        prompt="Classify this support ticket: Reset password",
        project_id="project-a",
    )

    for _ in range(3):
        result = CoraEngine(
            RunStore(database_url), provider=_SmallTierMissProvider()
        ).run(request)
        assert [attempt.tier for attempt in result.attempts] == ["small", "medium"]

    remembered = CoraEngine(
        RunStore(database_url), provider=_SmallTierMissProvider()
    ).run(request)

    assert [attempt.tier for attempt in remembered.attempts] == ["medium"]
    assert remembered.estimated_cost_usd < result.estimated_cost_usd
    assert (
        remembered.total_input_tokens + remembered.total_output_tokens
        < result.total_input_tokens + result.total_output_tokens
    )
    assert any("route outcome memory" in event.detail.lower() for event in remembered.trace)
    with RunStore(database_url).engine.connect() as connection:
        rows = connection.execute(text(
            "SELECT signature_hash, behavior_version, failed_evaluators_json "
            "FROM route_outcomes"
        )).all()
    assert len(rows) == 7
    assert all(len(row.signature_hash) == 64 for row in rows)
    assert "Reset password" not in str(rows)


def test_route_outcome_memory_is_project_and_policy_scoped(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'route-memory-isolation.db').as_posix()}"
    learned_request = AgentRunRequest(
        prompt="Classify this support ticket: Reset password",
        project_id="project-a",
    )
    for _ in range(3):
        CoraEngine(RunStore(database_url), provider=_SmallTierMissProvider()).run(
            learned_request
        )

    other_project = CoraEngine(
        RunStore(database_url), provider=_SmallTierMissProvider()
    ).run(learned_request.model_copy(update={"project_id": "project-b"}))
    other_policy = CoraEngine(
        RunStore(database_url), provider=_SmallTierMissProvider()
    ).run(
        learned_request.model_copy(
            update={
                "constraints": learned_request.constraints.model_copy(
                    update={"quality_threshold": 0.81}
                )
            }
        )
    )
    other_tenant = CoraEngine(
        RunStore(database_url), provider=_SmallTierMissProvider()
    ).run(
        learned_request.model_copy(
            update={"tenant_id": "tenant-b", "project_id": "project-a"}
        )
    )

    assert other_project.attempts[0].tier == "small"
    assert other_policy.attempts[0].tier == "small"
    assert other_tenant.attempts[0].tier == "small"


class _TransientSmallTierProvider(_SmallTierMissProvider):
    def generate(self, model, request, profile):
        if model.tier == "small":
            raise ProviderError("transient small-tier timeout")
        return super().generate(model, request, profile)


def test_transient_provider_failures_do_not_poison_route_memory(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'route-memory-provider.db').as_posix()}"
    request = AgentRunRequest(
        prompt="Classify this support ticket: Reset password",
        project_id="project-a",
    )
    for _ in range(3):
        result = CoraEngine(
            RunStore(database_url), provider=_TransientSmallTierProvider()
        ).run(request)
        assert result.status == "COMPLETED"

    repeated = CoraEngine(
        RunStore(database_url), provider=_TransientSmallTierProvider()
    ).run(request)

    assert repeated.attempts[0].tier == "small"
    assert repeated.attempts[0].error == "transient small-tier timeout"


def test_rank_models_prices_the_complete_escalation_suffix() -> None:
    request = AgentRunRequest(prompt="Classify this", task_type=TaskType.CLASSIFICATION)
    from app.engine import profile_request

    task_profile = profile_request(request)
    models = [
        ModelSpec(
            model_id=f"test-{tier}", provider="mock", tier=tier,
            supported_task_types={TaskType.CLASSIFICATION}, context_window=10000,
            structured_output=True, tool_use=False,
            input_price_per_million=price, output_price_per_million=price,
            average_latency_ms=100,
        )
        for tier, price in (("small", 1), ("medium", 2), ("large", 3))
    ]

    class NeverPass:
        version = "test"

        def predict(self, *args, **kwargs):
            return 0.0

    assert rank_models(models, task_profile, NeverPass())[0].tier == "large"
