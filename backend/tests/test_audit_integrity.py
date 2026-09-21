from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.database import AuditEventRecord, RunStore


def _store(tmp_path: Path, name: str) -> RunStore:
    return RunStore(f"sqlite:///{(tmp_path / name).as_posix()}")


def test_audit_chain_verifies_canonical_events_and_reports_legacy_rows(tmp_path: Path) -> None:
    store = _store(tmp_path, "valid.db")
    with Session(store.engine) as session:
        session.add(
            AuditEventRecord(
                id="legacy",
                tenant_id="demo-tenant",
                project_id="demo-project",
                actor="legacy",
                event_type="legacy.event",
                status="ok",
                details_json="{}",
                chain_version="legacy-unverified",
            )
        )
        session.commit()
    store.audit("demo-tenant", "demo-project", "tester", "first", "ok", {"b": 2, "a": 1})
    store.audit("demo-tenant", "demo-project", "tester", "second", "ok", {})

    result = store.verify_audit_chain("demo-tenant", "demo-project")

    assert result["valid"] is True
    assert result["verified_events"] == 2
    assert result["legacy_unverified_events"] == 1
    assert result["latest_sequence"] == 2


def test_audit_chain_detects_direct_tamper_delete_and_reorder(tmp_path: Path) -> None:
    tampered = _store(tmp_path, "tamper.db")
    event_id = tampered.audit("demo-tenant", "demo-project", "tester", "event", "ok", {})
    with Session(tampered.engine) as session:
        session.execute(
            update(AuditEventRecord).where(AuditEventRecord.id == event_id).values(status="changed")
        )
        session.commit()
    assert tampered.verify_audit_chain("demo-tenant", "demo-project")["valid"] is False

    deleted = _store(tmp_path, "delete.db")
    deleted.audit("demo-tenant", "demo-project", "tester", "first", "ok", {})
    tail_id = deleted.audit("demo-tenant", "demo-project", "tester", "tail", "ok", {})
    with Session(deleted.engine) as session:
        session.execute(delete(AuditEventRecord).where(AuditEventRecord.id == tail_id))
        session.commit()
    assert deleted.verify_audit_chain("demo-tenant", "demo-project")["valid"] is False

    reordered = _store(tmp_path, "reorder.db")
    first_id = reordered.audit("demo-tenant", "demo-project", "tester", "first", "ok", {})
    reordered.audit("demo-tenant", "demo-project", "tester", "second", "ok", {})
    with Session(reordered.engine) as session:
        session.execute(
            update(AuditEventRecord).where(AuditEventRecord.id == first_id).values(sequence=99)
        )
        session.commit()
    assert reordered.verify_audit_chain("demo-tenant", "demo-project")["valid"] is False


def test_audit_chain_serializes_concurrent_appends(tmp_path: Path) -> None:
    store = _store(tmp_path, "concurrent.db")

    with ThreadPoolExecutor(max_workers=8) as pool:
        event_ids = list(
            pool.map(
                lambda index: store.audit(
                    "demo-tenant",
                    "demo-project",
                    f"actor-{index}",
                    "concurrent.event",
                    "ok",
                    {"index": index},
                ),
                range(64),
            )
        )

    verification = store.verify_audit_chain("demo-tenant", "demo-project")
    assert len(set(event_ids)) == 64
    assert verification["valid"] is True
    assert verification["verified_events"] == 64
    assert verification["latest_sequence"] == 64