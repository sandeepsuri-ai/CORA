from __future__ import annotations

import base64
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


class KeyProvider(Protocol):
    @property
    def current_version(self) -> str: ...

    def key_for(self, version: str) -> bytes: ...


@dataclass(frozen=True)
class StaticKeyProvider:
    keys: Mapping[str, bytes]
    current_version: str

    def __post_init__(self) -> None:
        if self.current_version not in self.keys:
            raise ValueError("Current encryption key version is unavailable.")
        if any(len(key) != 32 for key in self.keys.values()):
            raise ValueError("Encryption master keys must contain exactly 32 bytes.")

    def key_for(self, version: str) -> bytes:
        try:
            return self.keys[version]
        except KeyError as error:
            raise KeyError(f"Encryption key version '{version}' is unavailable.") from error

    @classmethod
    def from_base64(cls, encoded: str, version: str) -> "StaticKeyProvider":
        try:
            key = base64.b64decode(encoded, validate=True)
        except ValueError as error:
            raise ValueError("Encryption master key must be valid base64.") from error
        return cls({version: key}, version)