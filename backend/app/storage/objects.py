from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Protocol


class ObjectBackend(Protocol):
    def put(self, tenant_id: str, project_id: str, object_id: str, value: bytes) -> str: ...
    def get(self, tenant_id: str, project_id: str, object_id: str) -> bytes | None: ...
    def delete(self, tenant_id: str, project_id: str, object_id: str) -> bool: ...


class MemoryObjectBackend:
    def __init__(self) -> None:
        self._objects: dict[tuple[str, str, str], bytes] = {}

    def put(self, tenant_id: str, project_id: str, object_id: str, value: bytes) -> str:
        self._objects[(tenant_id, project_id, object_id)] = bytes(value)
        return f"memory://{_scope_hash(tenant_id)}/{_scope_hash(project_id)}/{object_id}"

    def get(self, tenant_id: str, project_id: str, object_id: str) -> bytes | None:
        return self._objects.get((tenant_id, project_id, object_id))

    def delete(self, tenant_id: str, project_id: str, object_id: str) -> bool:
        self._objects.pop((tenant_id, project_id, object_id), None)
        return True


class LocalFileObjectBackend:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, tenant_id: str, project_id: str, object_id: str, value: bytes) -> str:
        path = self._path(tenant_id, project_id, object_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_bytes(value)
        os.replace(temporary, path)
        return f"file-object://{_scope_hash(tenant_id)}/{_scope_hash(project_id)}/{object_id}"

    def get(self, tenant_id: str, project_id: str, object_id: str) -> bytes | None:
        path = self._path(tenant_id, project_id, object_id)
        return path.read_bytes() if path.is_file() else None

    def delete(self, tenant_id: str, project_id: str, object_id: str) -> bool:
        self._path(tenant_id, project_id, object_id).unlink(missing_ok=True)
        return True

    def _path(self, tenant_id: str, project_id: str, object_id: str) -> Path:
        if not object_id or any(character not in "0123456789abcdef-" for character in object_id.lower()):
            raise ValueError("Object IDs must be lowercase hexadecimal UUID values.")
        return self.root / _scope_hash(tenant_id) / _scope_hash(project_id) / f"{object_id}.enc"


def _scope_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()