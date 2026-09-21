from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable
from uuid import uuid4

from ..database import RunStore
from ..reference_store import ReferenceEntry, _RUN_SCOPE_UNSET
from .envelope import (
    ALGORITHM,
    EncryptionContext,
    EncryptionEnvelope,
    EnvelopeIntegrityError,
    decrypt_bytes,
    encrypt_bytes,
)
from .keys import KeyProvider
from .objects import ObjectBackend


class EncryptedReferenceStore:
    encrypted_at_rest = True

    def __init__(
        self,
        store: RunStore,
        backend: ObjectBackend,
        keys: KeyProvider,
        *,
        ttl_seconds: int = 3600,
        max_content_bytes: int = 2_000_000,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.store = store
        self.backend = backend
        self.keys = keys
        self.ttl_seconds = ttl_seconds
        self.max_content_bytes = max_content_bytes
        self.clock = clock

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
        if not tenant_id or not project_id:
            raise ValueError("Encrypted references require tenant and project scope.")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_content_bytes:
            raise ValueError("Content exceeds the encrypted reference-store byte limit.")
        reference_id = str(uuid4())
        context = EncryptionContext(tenant_id, project_id, reference_id)
        envelope = encrypt_bytes(encoded, context, self.keys)
        encrypted = envelope.to_bytes()
        object_uri = self.backend.put(tenant_id, project_id, reference_id, encrypted)
        expires_at = self.clock() + self.ttl_seconds
        try:
            self.store.put_reference_object({
                "id": reference_id,
                "tenant_id": tenant_id,
                "project_id": project_id,
                "run_id": run_id,
                "segment_id": segment_id or reference_id,
                "object_uri": object_uri,
                "algorithm": ALGORITHM,
                "key_version": envelope.key_version,
                "ciphertext_sha256": hashlib.sha256(encrypted).hexdigest(),
                "retention_mode": retention_mode,
                "expires_at_epoch": expires_at,
            })
        except Exception:
            self.backend.delete(tenant_id, project_id, reference_id)
            raise
        return ReferenceEntry(
            reference_id,
            segment_id or reference_id,
            content,
            hashlib.sha256(encoded).hexdigest(),
            tenant_id,
            project_id,
            run_id,
            retention_mode,
            expires_at,
            encrypted_at_rest=True,
        )

    def get(
        self,
        reference_id: str,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None | object = _RUN_SCOPE_UNSET,
    ) -> ReferenceEntry | None:
        if not tenant_id or not project_id:
            return None
        metadata = self.store.get_reference_object(reference_id, tenant_id, project_id)
        if metadata is None or (
            run_id is not _RUN_SCOPE_UNSET and metadata["run_id"] != run_id
        ):
            return None
        if metadata["expires_at_epoch"] <= self.clock():
            self.delete(reference_id, tenant_id=tenant_id, project_id=project_id)
            return None
        encrypted = self.backend.get(tenant_id, project_id, reference_id)
        if encrypted is None or not hmac.compare_digest(
            hashlib.sha256(encrypted).hexdigest(), metadata["ciphertext_sha256"]
        ):
            self.delete(reference_id, tenant_id=tenant_id, project_id=project_id)
            return None
        try:
            plaintext = decrypt_bytes(
                EncryptionEnvelope.from_bytes(encrypted),
                EncryptionContext(tenant_id, project_id, reference_id),
                self.keys,
            ).decode("utf-8")
        except (EnvelopeIntegrityError, UnicodeDecodeError):
            self.delete(reference_id, tenant_id=tenant_id, project_id=project_id)
            return None
        return ReferenceEntry(
            reference_id,
            metadata["segment_id"],
            plaintext,
            hashlib.sha256(plaintext.encode()).hexdigest(),
            tenant_id,
            project_id,
            metadata["run_id"],
            metadata["retention_mode"],
            metadata["expires_at_epoch"],
            encrypted_at_rest=True,
        )

    def delete(
        self,
        reference_id: str,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None | object = _RUN_SCOPE_UNSET,
    ) -> bool:
        if not tenant_id or not project_id:
            return False
        metadata = self.store.get_reference_object(
            reference_id, tenant_id, project_id, include_deleted=True
        )
        if metadata is None or (
            run_id is not _RUN_SCOPE_UNSET and metadata["run_id"] != run_id
        ):
            return False
        self.backend.delete(tenant_id, project_id, reference_id)
        return self.store.delete_reference_object(
            reference_id, tenant_id, project_id, self.clock()
        )

    def purge(
        self,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None = None,
    ) -> int:
        if not tenant_id or not project_id:
            return 0
        rows = self.store.reference_objects_for_scope(tenant_id, project_id)
        return sum(
            self.delete(row["id"], tenant_id=tenant_id, project_id=project_id)
            for row in rows
            if run_id is None or row["run_id"] == run_id
        )

    def cleanup(
        self,
        *,
        tenant_id: str | None,
        project_id: str | None,
        run_id: str | None = None,
    ) -> int:
        if not tenant_id or not project_id:
            return 0
        rows = self.store.reference_objects_for_scope(tenant_id, project_id)
        return sum(
            self.delete(row["id"], tenant_id=tenant_id, project_id=project_id)
            for row in rows
            if row["expires_at_epoch"] <= self.clock()
            and (run_id is None or row["run_id"] == run_id)
        )

    def purge_expired(self) -> int:
        return 0
