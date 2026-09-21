import asyncio
from dataclasses import replace

import pytest

from app.optimization_models import RestoreRequest
from app.plugins.contracts import ReversibleStore
from app.reference_store import (
    LocalReferenceStore,
    LocalReferenceStorePlugin,
    ReferencePutRequest,
)


class FakeClock:
    def __init__(self, now: float = 1_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def put_reference(
    plugin: LocalReferenceStorePlugin,
    *,
    content: str = "original",
    segment_id: str = "segment-0",
    tenant_id: str = "tenant-a",
    project_id: str = "project-a",
    run_id: str | None = "run-a",
    retention_mode: str = "full",
):
    return asyncio.run(
        plugin.put(
            ReferencePutRequest(
                content=content,
                segment_id=segment_id,
                tenant_id=tenant_id,
                project_id=project_id,
                run_id=run_id,
                retention_mode=retention_mode,
            )
        )
    )


def restore(
    plugin: LocalReferenceStorePlugin,
    reference_ids: list[str],
    *,
    tenant_id: str = "tenant-a",
    project_id: str = "project-a",
    run_id: str | None = "run-a",
):
    return asyncio.run(
        plugin.get(
            RestoreRequest(
                reference_ids=reference_ids,
                tenant_id=tenant_id,
                project_id=project_id,
                run_id=run_id,
            )
        )
    )


def test_selective_restore_preserves_requested_order_and_segment_identity() -> None:
    plugin = LocalReferenceStorePlugin()
    first = put_reference(plugin, content="alpha", segment_id="segment-alpha")
    second = put_reference(plugin, content="beta", segment_id="segment-beta")
    third = put_reference(plugin, content="gamma", segment_id="segment-gamma")

    assert first is not None and second is not None and third is not None
    restored = restore(plugin, [third.reference_id, first.reference_id])

    assert restored.found is True
    assert restored.content is not None
    assert restored.restored_reference_ids == [third.reference_id, first.reference_id]
    assert restored.missing_reference_ids == []
    assert [segment.segment_id for segment in restored.content.segments] == [
        "segment-gamma",
        "segment-alpha",
    ]
    assert [segment.content for segment in restored.content.segments] == ["gamma", "alpha"]


@pytest.mark.parametrize(
    ("tenant_id", "project_id", "run_id"),
    [
        ("tenant-b", "project-a", "run-a"),
        ("tenant-a", "project-b", "run-a"),
        ("tenant-a", "project-a", "run-b"),
        ("tenant-a", "project-a", None),
    ],
)
def test_restore_denies_cross_scope_without_leaking_existence(
    tenant_id: str,
    project_id: str,
    run_id: str | None,
) -> None:
    plugin = LocalReferenceStorePlugin()
    reference = put_reference(plugin)

    assert reference is not None
    denied = restore(
        plugin,
        [reference.reference_id],
        tenant_id=tenant_id,
        project_id=project_id,
        run_id=run_id,
    )
    missing = restore(plugin, ["not-present"])

    assert denied.model_dump() == missing.model_dump(exclude={"missing_reference_ids"}) | {
        "missing_reference_ids": [reference.reference_id]
    }
    assert restore(plugin, [reference.reference_id]).found is True


def test_legacy_direct_get_can_omit_run_scope_without_weakening_plugin_scope() -> None:
    store = LocalReferenceStore()
    plugin = LocalReferenceStorePlugin(store)
    reference = put_reference(plugin)

    assert reference is not None
    assert store.get(
        reference.reference_id,
        tenant_id="tenant-a",
        project_id="project-a",
    ) is not None
    assert restore(plugin, [reference.reference_id], run_id=None).found is False


def test_expired_reference_returns_safe_missing_response() -> None:
    clock = FakeClock()
    plugin = LocalReferenceStorePlugin(LocalReferenceStore(ttl_seconds=10, clock=clock))
    reference = put_reference(plugin)

    assert reference is not None
    clock.advance(10)
    expired = restore(plugin, [reference.reference_id])

    assert expired.found is False
    assert expired.content is None
    assert expired.missing_reference_ids == [reference.reference_id]


def test_scoped_cleanup_and_purge_do_not_cross_authorization_boundaries() -> None:
    clock = FakeClock()
    store = LocalReferenceStore(ttl_seconds=5, clock=clock)
    plugin = LocalReferenceStorePlugin(store)
    tenant_a = put_reference(plugin)
    tenant_b = put_reference(plugin, tenant_id="tenant-b", project_id="project-b", run_id="run-b")

    assert tenant_a is not None and tenant_b is not None
    clock.advance(5)
    assert store.cleanup(tenant_id="tenant-a", project_id="project-a") == 1
    assert tenant_a.reference_id not in store._entries
    assert tenant_b.reference_id in store._entries
    assert store.purge(tenant_id="tenant-b", project_id="project-b", run_id="run-a") == 0
    assert store.purge(tenant_id="tenant-b", project_id="project-b", run_id="run-b") == 1


def test_delete_is_scoped_and_deleted_reference_is_indistinguishable_from_missing() -> None:
    plugin = LocalReferenceStorePlugin()
    reference = put_reference(plugin)

    assert reference is not None
    unauthorized = asyncio.run(
        plugin.delete(
            RestoreRequest(
                reference_ids=[reference.reference_id],
                tenant_id="tenant-a",
                project_id="project-a",
                run_id="run-b",
            )
        )
    )
    assert unauthorized is False
    assert restore(plugin, [reference.reference_id]).found is True

    authorized = asyncio.run(
        plugin.delete(
            RestoreRequest(
                reference_ids=[reference.reference_id],
                tenant_id="tenant-a",
                project_id="project-a",
                run_id="run-a",
            )
        )
    )
    assert authorized is True
    deleted = restore(plugin, [reference.reference_id])
    assert deleted.found is False
    assert deleted.missing_reference_ids == [reference.reference_id]


def test_tampered_content_fails_hash_verification_and_is_removed() -> None:
    store = LocalReferenceStore()
    plugin = LocalReferenceStorePlugin(store)
    reference = put_reference(plugin, content="trusted")

    assert reference is not None
    entry = store._entries[reference.reference_id]
    store._entries[reference.reference_id] = replace(entry, content="tampered")

    tampered = restore(plugin, [reference.reference_id])
    assert tampered.found is False
    assert tampered.content is None
    assert tampered.missing_reference_ids == [reference.reference_id]
    assert reference.reference_id not in store._entries


def test_metadata_only_and_invalid_retention_never_store_content() -> None:
    store = LocalReferenceStore()
    plugin = LocalReferenceStorePlugin(store)

    skipped = put_reference(plugin, content="secret", retention_mode="metadata_only")
    assert skipped is None
    assert store._entries == {}

    with pytest.raises(ValueError, match="retention mode"):
        put_reference(plugin, content="secret", retention_mode="unknown")
    assert store._entries == {}


def test_plugin_remains_structurally_conformant() -> None:
    assert isinstance(LocalReferenceStorePlugin(), ReversibleStore)