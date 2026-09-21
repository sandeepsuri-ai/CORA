from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.database import (
    AuditEventRecord,
    CacheRecord,
    ProjectComplianceRecord,
    ReferenceObjectRecord,
    ReplayRecord,
    RouteOutcomeRecord,
    RunInputRecord,
    RunRecord,
    RunStore,
    UsageMeterRecord,
)
from app.retention_lifecycle import RetentionLifecycle
from app.storage.objects import LocalFileObjectBackend


NOW = datetime(2026, 9, 18, tzinfo=timezone.utc)


def _seed_expired_content(store: RunStore, backend: LocalFileObjectBackend) -> tuple[str, str]:
    run_id = "expired-run"
    reference_id = str(uuid4())
    object_uri = backend.put("demo-tenant", "demo-project", reference_id, b"encrypted-content")
    with Session(store.engine) as session:
        compliance = session.get(ProjectComplianceRecord, "demo-project")
        assert compliance is not None
        compliance.auto_delete_days = 30
        session.add(
            RunRecord(
                id=run_id,
                tenant_id="demo-tenant",
                project_id="demo-project",
                created_at=NOW - timedelta(days=31),
                status="COMPLETED",
                task_type="classification",
                prompt_preview="retained prompt",
                attempt_count=1,
                total_input_tokens=1,
                total_output_tokens=1,
                estimated_cost_usd=0.1,
                latency_ms=1,
                quality_score=1,
                response_json='{"answer":"retained"}',
            )
        )
        session.add(RunInputRecord(run_id=run_id, project_id="demo-project", retention_mode="full", request_json='{"prompt":"retained"}'))
        session.add(CacheRecord(key_hash="cache-key", source_run_id=run_id, response_json='{"answer":"retained"}', expires_at_epoch=NOW.timestamp() + 1000))
        session.add(ReferenceObjectRecord(id=reference_id, tenant_id="demo-tenant", project_id="demo-project", run_id=run_id, segment_id="segment", object_uri=object_uri, algorithm="test", key_version="v1", ciphertext_sha256="0" * 64, retention_mode="full", expires_at_epoch=NOW.timestamp() + 1000))
        session.add(ReplayRecord(id="replay", tenant_id="demo-tenant", project_id="demo-project", original_run_id=run_id, replay_run_id=None, mode="exact", cost_delta_usd=0, quality_delta=0, details_json='{"prompt":"retained"}', created_at=NOW))
        session.add(UsageMeterRecord(tenant_id="demo-tenant", project_id="demo-project", run_id=run_id, created_at=NOW - timedelta(days=31), tokens=2, estimated_cost_usd="0.10000000", baseline_cost_usd="0.20000000", successful=True))
        session.add(RouteOutcomeRecord(id="route-outcome", tenant_id="demo-tenant", project_id="demo-project", signature_hash="a" * 64, behavior_version="b" * 64, run_id=run_id, attempt_ordinal=1, model_id="mock-small", tier="small", passed=False, deterministic_failure=True, failed_evaluators_json='["allowed_labels"]', context_variant="original", estimated_cost_usd="0.10000000", expires_at_epoch=NOW.timestamp() - 1, created_at=NOW - timedelta(days=31)))
        session.commit()
    return run_id, reference_id


def test_retention_dry_run_apply_and_repeat_are_scoped_and_idempotent(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'retention.db').as_posix()}")
    backend = LocalFileObjectBackend(tmp_path / "objects")
    run_id, reference_id = _seed_expired_content(store, backend)
    lifecycle = RetentionLifecycle(store, backend, clock=lambda: NOW)

    preview = lifecycle.run("demo-tenant", "demo-project")
    assert preview["status"] == "dry_run"
    assert preview["counts"]["runs"] == 1
    assert backend.get("demo-tenant", "demo-project", reference_id) is not None
    assert store.get_run(run_id) is not None

    applied = lifecycle.run("demo-tenant", "demo-project", apply=True)
    repeated = lifecycle.run("demo-tenant", "demo-project", apply=True)

    assert applied["counts"]["reference_objects"] == 1
    assert applied["counts"]["route_outcomes"] == 1
    assert repeated["counts"] == {name: 0 for name in repeated["counts"]}
    assert backend.get("demo-tenant", "demo-project", reference_id) is None
    assert store.get_run(run_id) is None
    with Session(store.engine) as session:
        assert session.get(RunInputRecord, run_id) is None
        assert session.get(CacheRecord, "cache-key") is None
        assert session.get(ReplayRecord, "replay") is None
        assert session.get(RouteOutcomeRecord, "route-outcome") is None
        assert session.query(UsageMeterRecord).filter_by(run_id=run_id).one()
        assert session.query(AuditEventRecord).filter_by(event_type="retention.cleanup").count() == 2
    assert store.verify_audit_chain("demo-tenant", "demo-project")["valid"] is True


def test_retention_apply_respects_legal_hold(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'hold.db').as_posix()}")
    backend = LocalFileObjectBackend(tmp_path / "held-objects")
    run_id, reference_id = _seed_expired_content(store, backend)
    with Session(store.engine) as session:
        compliance = session.get(ProjectComplianceRecord, "demo-project")
        assert compliance is not None
        compliance.legal_hold = True
        session.commit()

    result = RetentionLifecycle(store, backend, clock=lambda: NOW).run(
        "demo-tenant", "demo-project", apply=True
    )

    assert result["status"] == "legal_hold"
    assert store.get_run(run_id) is not None
    assert backend.get("demo-tenant", "demo-project", reference_id) is not None
    assert store.list_audit_events("demo-tenant", "demo-project")[0]["status"] == "legal_hold"