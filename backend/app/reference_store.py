from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol
from uuid import uuid4

from .optimization_models import (
    ContentBundle,
    ContentReference,
    ContentSegment,
    RestoredContent,
    RestoreRequest,
)

if TYPE_CHECKING:
    from .plugins.registry import PluginRegistration


_RUN_SCOPE_UNSET = object()


@dataclass(frozen=True)
class ReferenceEntry:
    reference_id: str
    segment_id: str
    content: str
    content_sha256: str
    tenant_id: str | None
    project_id: str | None
    run_id: str | None
    retention_mode: str
    expires_at_epoch: float
    encrypted_at_rest: bool = False


@dataclass(frozen=True)
class ReferencePutRequest:
    content: str
    segment_id: str
    tenant_id: str | None
    project_id: str | None
    run_id: str | None = None
    retention_mode: str = "full"
    purpose: str = "verification_or_recovery"


class ReferenceStore(Protocol):
    encrypted_at_rest: bool

    def put(self, content: str, *, tenant_id: str | None, project_id: str | None, run_id: str | None = None, retention_mode: str = "full", segment_id: str | None = None) -> ReferenceEntry | None: ...
    def get(self, reference_id: str, *, tenant_id: str | None, project_id: str | None, run_id: str | None | object = _RUN_SCOPE_UNSET) -> ReferenceEntry | None: ...
    def delete(self, reference_id: str, *, tenant_id: str | None, project_id: str | None, run_id: str | None | object = _RUN_SCOPE_UNSET) -> bool: ...
    def purge(self, *, tenant_id: str | None, project_id: str | None, run_id: str | None = None) -> int: ...
    def cleanup(self, *, tenant_id: str | None, project_id: str | None, run_id: str | None = None) -> int: ...


class LocalReferenceStore:
    encrypted_at_rest = False

    encrypted_at_rest = False

    def __init__(
        self,
        ttl_seconds: int = 3600,
        max_content_bytes: int = 2_000_000,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_content_bytes = max_content_bytes
        self._clock = clock or time.time
        self._entries: dict[str, ReferenceEntry] = {}

    def put(
        self,
        content: str,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None = None,
        retention_mode: str = "full",
        segment_id: str | None = None,
    ) -> ReferenceEntry | None:
        if retention_mode == "metadata_only":
            return None
        if retention_mode not in {"full", "pii_redacted"}:
            raise ValueError("Unsupported reference-store retention mode.")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_content_bytes:
            raise ValueError("Content exceeds the local reference-store byte limit.")
        self.cleanup(tenant_id=tenant_id, project_id=project_id)
        reference_id = str(uuid4())
        entry = ReferenceEntry(
            reference_id=reference_id,
            segment_id=segment_id or reference_id,
            content=content,
            content_sha256=hashlib.sha256(encoded).hexdigest(),
            tenant_id=tenant_id,
            project_id=project_id,
            run_id=run_id,
            retention_mode=retention_mode,
            expires_at_epoch=self._clock() + self.ttl_seconds,
        )
        self._entries[reference_id] = entry
        return entry

    def get(
        self,
        reference_id: str,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None | object = _RUN_SCOPE_UNSET,
    ) -> ReferenceEntry | None:
        entry = self._entries.get(reference_id)
        if entry is None:
            return None
        if entry.tenant_id != tenant_id or entry.project_id != project_id:
            return None
        if run_id is not _RUN_SCOPE_UNSET and entry.run_id != run_id:
            return None
        if entry.expires_at_epoch <= self._clock():
            del self._entries[reference_id]
            return None
        if not self._content_matches(entry):
            del self._entries[reference_id]
            return None
        return entry

    def purge_expired(self) -> int:
        now = self._clock()
        expired = [key for key, entry in self._entries.items() if entry.expires_at_epoch <= now]
        for key in expired:
            del self._entries[key]
        return len(expired)

    def delete(
        self,
        reference_id: str,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None | object = _RUN_SCOPE_UNSET,
    ) -> bool:
        entry = self.get(
            reference_id,
            tenant_id=tenant_id,
            project_id=project_id,
            run_id=run_id,
        )
        if entry is None:
            return False
        del self._entries[reference_id]
        return True

    def purge(
        self,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None = None,
    ) -> int:
        scoped = [
            key
            for key, entry in self._entries.items()
            if entry.tenant_id == tenant_id and entry.project_id == project_id
            and (run_id is None or entry.run_id == run_id)
        ]
        for key in scoped:
            del self._entries[key]
        return len(scoped)

    def cleanup(
        self,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None = None,
    ) -> int:
        now = self._clock()
        expired = [
            key
            for key, entry in self._entries.items()
            if entry.tenant_id == tenant_id
            and entry.project_id == project_id
            and (run_id is None or entry.run_id == run_id)
            and entry.expires_at_epoch <= now
        ]
        for key in expired:
            del self._entries[key]
        return len(expired)

    @staticmethod
    def _content_matches(entry: ReferenceEntry) -> bool:
        actual = hashlib.sha256(entry.content.encode("utf-8")).hexdigest()
        return hmac.compare_digest(actual, entry.content_sha256)


class LocalReferenceStorePlugin:
    plugin_kind = "reversible_store"
    plugin_id = "builtin-local-reference-store"
    plugin_version = "1.1.0"
    capabilities = (
        "hash_verification",
        "local",
        "scoped_delete",
        "scoped_restore",
        "selective_restore",
        "ttl",
    )

    def __init__(self, store: LocalReferenceStore | None = None) -> None:
        self.store = store or LocalReferenceStore()

    async def put(self, request: ReferencePutRequest) -> ContentReference | None:
        entry = self.store.put(
            request.content,
            tenant_id=request.tenant_id,
            project_id=request.project_id,
            run_id=request.run_id,
            retention_mode=request.retention_mode,
            segment_id=request.segment_id,
        )
        if entry is None:
            return None
        return ContentReference(
            reference_id=entry.reference_id,
            segment_id=request.segment_id,
            original_sha256=entry.content_sha256,
        )

    async def get(self, request: RestoreRequest) -> RestoredContent:
        restored_entries: list[ReferenceEntry] = []
        restored_ids: list[str] = []
        missing_ids: list[str] = []
        for reference_id in request.reference_ids:
            entry = self.store.get(
                reference_id,
                tenant_id=request.tenant_id,
                project_id=request.project_id,
                run_id=request.run_id,
            )
            if entry is None:
                missing_ids.append(reference_id)
                continue
            restored_entries.append(entry)
            restored_ids.append(reference_id)
        if not restored_entries:
            return RestoredContent(found=False, missing_reference_ids=missing_ids)
        content = ContentBundle(
            segments=[
                ContentSegment.from_text(entry.content, segment_id=entry.segment_id)
                for entry in restored_entries
            ],
            tenant_id=request.tenant_id,
            project_id=request.project_id,
            run_id=request.run_id,
        )
        return RestoredContent(
            found=True,
            content=content,
            restored_reference_ids=restored_ids,
            missing_reference_ids=missing_ids,
        )

    async def delete(self, request: RestoreRequest) -> bool:
        deleted = [
            self.store.delete(
                reference_id,
                tenant_id=request.tenant_id,
                project_id=request.project_id,
                run_id=request.run_id,
            )
            for reference_id in request.reference_ids
        ]
        return bool(deleted) and all(deleted)

    async def purge(self, *, tenant_id: str, project_id: str) -> int:
        return self.store.purge(tenant_id=tenant_id, project_id=project_id)


def builtin_reference_store_plugin_registration(
    store: LocalReferenceStore | None = None,
) -> PluginRegistration:
    from .plugins.manifest import PluginImplementation, PluginKind, PluginManifest
    from .plugins.registry import PluginRegistration

    plugin = LocalReferenceStorePlugin(store)
    return PluginRegistration(
        manifest=PluginManifest(
            plugin_id=plugin.plugin_id,
            kind=PluginKind.REVERSIBLE_STORE,
            version=plugin.plugin_version,
            implementation=PluginImplementation.BUILTIN,
            capabilities=plugin.capabilities,
            data_egress=False,
        ),
        plugin=plugin,
    )
