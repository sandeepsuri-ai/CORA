from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SemanticCacheScope:
    tenant_id: str
    project_id: str
    behavior_version: str

    @property
    def namespace_hash(self) -> str:
        value = f"{self.tenant_id}\0{self.project_id}\0{self.behavior_version}"
        return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SemanticCacheHit:
    key_hash: str
    source_run_id: str
    response: dict[str, Any]
    similarity: float
    confidence: float

    def __iter__(self):
        yield {
            "source_run_id": self.source_run_id,
            "response": self.response,
        }
        yield self.similarity