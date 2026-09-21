from __future__ import annotations

import base64
import json
import os
from dataclasses import asdict, dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .keys import KeyProvider


ALGORITHM = "chacha20-poly1305"
ENVELOPE_VERSION = 1


class EnvelopeIntegrityError(ValueError):
    pass


@dataclass(frozen=True)
class EncryptionContext:
    tenant_id: str
    project_id: str
    object_id: str

    def aad(self, key_version: str) -> bytes:
        return json.dumps(
            {
                "envelope_version": ENVELOPE_VERSION,
                "key_version": key_version,
                "object_id": self.object_id,
                "project_id": self.project_id,
                "tenant_id": self.tenant_id,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")


@dataclass(frozen=True)
class EncryptionEnvelope:
    version: int
    algorithm: str
    key_version: str
    nonce_base64: str
    ciphertext_base64: str

    def to_bytes(self) -> bytes:
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode("utf-8")

    @classmethod
    def from_bytes(cls, value: bytes) -> "EncryptionEnvelope":
        try:
            payload = json.loads(value)
            envelope = cls(**payload)
            base64.b64decode(envelope.nonce_base64, validate=True)
            base64.b64decode(envelope.ciphertext_base64, validate=True)
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise EnvelopeIntegrityError("Encrypted object envelope is invalid.") from error
        if envelope.version != ENVELOPE_VERSION or envelope.algorithm != ALGORITHM:
            raise EnvelopeIntegrityError("Encrypted object envelope is unsupported.")
        return envelope


def encrypt_bytes(
    plaintext: bytes,
    context: EncryptionContext,
    keys: KeyProvider,
) -> EncryptionEnvelope:
    nonce = os.urandom(12)
    key_version = keys.current_version
    key = _derive_key(keys.key_for(key_version), context)
    ciphertext = ChaCha20Poly1305(key).encrypt(
        nonce, plaintext, context.aad(key_version)
    )
    return EncryptionEnvelope(
        version=ENVELOPE_VERSION,
        algorithm=ALGORITHM,
        key_version=key_version,
        nonce_base64=base64.b64encode(nonce).decode("ascii"),
        ciphertext_base64=base64.b64encode(ciphertext).decode("ascii"),
    )


def decrypt_bytes(
    envelope: EncryptionEnvelope,
    context: EncryptionContext,
    keys: KeyProvider,
) -> bytes:
    try:
        nonce = base64.b64decode(envelope.nonce_base64, validate=True)
        ciphertext = base64.b64decode(envelope.ciphertext_base64, validate=True)
        key = _derive_key(keys.key_for(envelope.key_version), context)
        return ChaCha20Poly1305(key).decrypt(
            nonce, ciphertext, context.aad(envelope.key_version)
        )
    except (InvalidTag, KeyError, ValueError) as error:
        raise EnvelopeIntegrityError("Encrypted object authentication failed.") from error


def _derive_key(master_key: bytes, context: EncryptionContext) -> bytes:
    scope = f"{context.tenant_id}\0{context.project_id}".encode("utf-8")
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"cora-reference-object-v1\0" + scope,
    ).derive(master_key)