from pathlib import Path
import time

from sqlalchemy import text

from app.database import RunStore
from app.engine import CoraEngine
from app.schemas import AgentRunRequest, TaskType


def test_second_identical_request_uses_verified_exact_cache(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'cache.db').as_posix()}")
    cora = CoraEngine(store)
    request = AgentRunRequest(
        prompt="Classify this support ticket: Reset password",
        retention_mode="full",
    )

    first = cora.run(request)
    second = cora.run(request)

    assert first.cache_hit is False
    assert first.attempts
    assert second.cache_hit is True
    assert second.cache_source_run_id == first.run_id
    assert second.attempts == []
    assert second.estimated_cost_usd == 0
    assert second.answer == first.answer
    assert store.summary()["cache_hit_rate"] == 0.5


def test_high_risk_requests_bypass_cache(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'risk.db').as_posix()}")
    cora = CoraEngine(store)
    request = AgentRunRequest(
        prompt="Review this ad policy claim: Guaranteed results in seven days",
        task_type=TaskType.POLICY_AD_REVIEW,
    )

    first = cora.run(request)
    second = cora.run(request)

    assert first.cache_hit is False
    assert second.cache_hit is False
    assert second.attempts


def test_pii_redacted_cache_never_stores_unredacted_content(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'redacted.db').as_posix()}")
    cora = CoraEngine(store)
    request = AgentRunRequest(
        prompt="Rewrite contact audit-marker@example.invalid",
        retention_mode="pii_redacted",
    )

    first = cora.run(request)
    second = cora.run(request)

    assert first.cache_hit is False
    assert second.cache_hit is True
    assert "audit-marker@example.invalid" not in str(second.answer)
    assert "[redacted-email]" in str(second.answer)
    with store.engine.connect() as connection:
        exact = connection.execute(text("SELECT response_json FROM cache_entries")).scalars().all()
        semantic = connection.execute(text("SELECT response_json, signature_json FROM semantic_cache_entries")).all()
    assert "audit-marker@example.invalid" not in str(exact)
    assert "audit-marker@example.invalid" not in str(semantic)


def test_poisoned_exact_cache_falls_through_without_savings(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'poisoned-exact.db').as_posix()}")
    engine = CoraEngine(store)
    request = AgentRunRequest(
        prompt="Classify this support ticket",
        task_type=TaskType.CLASSIFICATION,
        constraints={"required_terms": ["account_access"]},
        retention_mode="full",
    )
    poisoned = engine.run(request, persist=False).model_dump(mode="json")
    poisoned["answer"] = {"unexpected": "poison"}
    key = engine._cache_key(request)
    store.put_cached(key, "poison-source", poisoned, time.time() + 60)

    result = engine.run(request)

    assert result.cache_hit is False
    assert result.attempts
    assert result.estimated_cost_usd > 0


def test_cache_behavior_version_changes_with_models_and_constraints(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'cache-version.db').as_posix()}")
    engine = CoraEngine(store)
    request = AgentRunRequest(prompt="Classify this", retention_mode="full")
    original = engine._cache_behavior_version(request)
    changed_request = request.model_copy(
        update={"constraints": request.constraints.model_copy(update={"quality_threshold": 0.9})}
    )
    changed_model = engine.models[0].model_copy(update={"healthy": False})
    engine.models = [changed_model, *engine.models[1:]]

    assert engine._cache_behavior_version(changed_request) != original
    assert engine._cache_behavior_version(request) != original


def test_exact_cache_key_separates_retention_modes(tmp_path: Path) -> None:
    engine = CoraEngine(RunStore(f"sqlite:///{(tmp_path / 'retention-key.db').as_posix()}"))
    full = AgentRunRequest(
        prompt="Rewrite contact owner@example.invalid",
        retention_mode="full",
    )
    redacted = full.model_copy(update={"retention_mode": "pii_redacted"})

    assert engine._cache_key(full) != engine._cache_key(redacted)
