import base64
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.database import RunStore
from app.engine import CoraEngine
from app.settings import get_settings
from app.storage import EncryptedReferenceStore, LocalFileObjectBackend, StaticKeyProvider


def key_text() -> str:
    return base64.b64encode(bytes(range(32))).decode("ascii")


def test_encrypted_reference_survives_engine_recreation(
    tmp_path: Path, monkeypatch,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'encrypted.db').as_posix()}"
    object_path = tmp_path / "objects"
    monkeypatch.setenv("CORA_REFERENCE_STORAGE_BACKEND", "encrypted_local")
    monkeypatch.setenv("CORA_ENCRYPTED_OBJECT_PATH", str(object_path))
    monkeypatch.setenv("CORA_ENCRYPTION_MASTER_KEY", key_text())
    get_settings.cache_clear()
    try:
        first = CoraEngine(RunStore(database_url))
        optimized = first.context_optimizer.optimize(
            "private owner@example.invalid context " * 20,
            reversible=True,
            retrieval_policy="full",
            tenant_id="tenant-a",
            project_id="project-a",
        )
        assert optimized.compression_id is not None
        assert first.context_optimizer.reference_store.encrypted_at_rest is True

        second = CoraEngine(RunStore(database_url))
        restored = second.context_optimizer.retrieve(
            optimized.compression_id,
            tenant_id="tenant-a",
            project_id="project-a",
        )

        assert restored == "private owner@example.invalid context " * 20
        assert second.context_optimizer.retrieve(
            optimized.compression_id,
            tenant_id="tenant-b",
            project_id="project-a",
        ) is None
        encrypted = next(object_path.rglob("*.enc")).read_bytes()
        assert b"owner@example.invalid" not in encrypted
    finally:
        get_settings.cache_clear()


def test_tamper_expiry_and_delete_are_fail_closed(tmp_path: Path) -> None:
    now = [100.0]
    store = RunStore(f"sqlite:///{(tmp_path / 'lifecycle.db').as_posix()}")
    backend = LocalFileObjectBackend(tmp_path / "objects")
    references = EncryptedReferenceStore(
        store,
        backend,
        StaticKeyProvider.from_base64(key_text(), "v1"),
        ttl_seconds=10,
        clock=lambda: now[0],
    )
    entry = references.put(
        "secret",
        tenant_id="tenant-a",
        project_id="project-a",
        run_id="run-a",
    )
    assert entry is not None
    encrypted_file = next((tmp_path / "objects").rglob("*.enc"))
    encrypted_file.write_bytes(b"tampered")
    assert references.get(
        entry.reference_id,
        tenant_id="tenant-a",
        project_id="project-a",
        run_id="run-a",
    ) is None

    expiring = references.put(
        "expires",
        tenant_id="tenant-a",
        project_id="project-a",
    )
    assert expiring is not None
    now[0] = 111.0
    assert references.get(
        expiring.reference_id,
        tenant_id="tenant-a",
        project_id="project-a",
    ) is None
    assert references.delete(
        expiring.reference_id,
        tenant_id="tenant-a",
        project_id="project-a",
    ) is True


def test_concurrent_delete_is_idempotent(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'delete.db').as_posix()}")
    references = EncryptedReferenceStore(
        store,
        LocalFileObjectBackend(tmp_path / "objects"),
        StaticKeyProvider.from_base64(key_text(), "v1"),
    )
    entry = references.put(
        "delete me",
        tenant_id="tenant-a",
        project_id="project-a",
    )
    assert entry is not None

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(
            lambda _: references.delete(
                entry.reference_id,
                tenant_id="tenant-a",
                project_id="project-a",
            ),
            range(4),
        ))

    assert results == [True, True, True, True]
    assert references.delete(
        entry.reference_id,
        tenant_id="tenant-b",
        project_id="project-a",
    ) is False
