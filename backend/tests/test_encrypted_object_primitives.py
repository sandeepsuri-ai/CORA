import base64
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from app.storage import (
    EncryptionContext,
    EnvelopeIntegrityError,
    LocalFileObjectBackend,
    StaticKeyProvider,
    decrypt_bytes,
    encrypt_bytes,
)


def key_provider(version: str = "v1") -> StaticKeyProvider:
    return StaticKeyProvider({version: bytes(range(32))}, version)


def test_envelope_round_trip_binds_scope_and_detects_tampering() -> None:
    context = EncryptionContext("tenant-a", "project-a", str(uuid4()))
    envelope = encrypt_bytes(b"private context", context, key_provider())

    assert decrypt_bytes(envelope, context, key_provider()) == b"private context"
    assert b"private context" not in envelope.to_bytes()
    with pytest.raises(EnvelopeIntegrityError):
        decrypt_bytes(envelope, replace(context, project_id="project-b"), key_provider())
    with pytest.raises(EnvelopeIntegrityError):
        decrypt_bytes(
            replace(envelope, ciphertext_base64=base64.b64encode(b"tampered").decode()),
            context,
            key_provider(),
        )


def test_key_rotation_reads_old_envelopes() -> None:
    context = EncryptionContext("tenant-a", "project-a", str(uuid4()))
    old = key_provider("v1")
    envelope = encrypt_bytes(b"retained", context, old)
    rotated = StaticKeyProvider({"v1": bytes(range(32)), "v2": bytes(reversed(range(32)))}, "v2")

    assert decrypt_bytes(envelope, context, rotated) == b"retained"
    assert encrypt_bytes(b"new", context, rotated).key_version == "v2"


def test_local_object_backend_hashes_scope_and_deletes_idempotently(tmp_path: Path) -> None:
    backend = LocalFileObjectBackend(tmp_path / "objects")
    object_id = str(uuid4())
    uri = backend.put("tenant/name", "../project", object_id, b"ciphertext")

    assert "tenant/name" not in uri
    assert "../project" not in uri
    assert backend.get("tenant/name", "../project", object_id) == b"ciphertext"
    assert backend.get("other", "../project", object_id) is None
    assert backend.delete("tenant/name", "../project", object_id) is True
    assert backend.delete("tenant/name", "../project", object_id) is True


def test_base64_key_provider_fails_closed() -> None:
    encoded = base64.b64encode(bytes(range(32))).decode()
    assert StaticKeyProvider.from_base64(encoded, "v1").key_for("v1") == bytes(range(32))
    with pytest.raises(ValueError):
        StaticKeyProvider.from_base64("not-base64", "v1")
    with pytest.raises(ValueError):
        StaticKeyProvider.from_base64(base64.b64encode(b"short").decode(), "v1")