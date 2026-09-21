from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from typing import Any

from ..database import RunStore
from .models import SemanticCacheHit, SemanticCacheScope


class PersistentSemanticCache:
    _IGNORABLE_TOKENS = {"kindly", "please", "thanks"}

    def __init__(
        self,
        store: RunStore,
        *,
        similarity_threshold: float = 0.95,
        ttl_seconds: int = 3600,
        max_entries_per_project: int = 1_000,
        min_tokens: int = 1,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if not 0 <= similarity_threshold <= 1:
            raise ValueError("similarity_threshold must be between 0 and 1.")
        if ttl_seconds < 1 or max_entries_per_project < 1 or min_tokens < 1:
            raise ValueError("Semantic cache TTL, capacity, and minimum tokens must be positive.")
        self.store = store
        self.similarity_threshold = similarity_threshold
        self.ttl_seconds = ttl_seconds
        self.max_entries_per_project = max_entries_per_project
        self.min_tokens = min_tokens
        self.clock = clock

    @staticmethod
    def signature(text: str) -> frozenset[str]:
        tokens = {
            token.lower()
            for token in text.split()
            if token.strip() and token.lower() not in PersistentSemanticCache._IGNORABLE_TOKENS
        }
        return frozenset(
            hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]
            for token in tokens
        )

    @staticmethod
    def similarity(left: frozenset[str], right: frozenset[str]) -> float:
        union = left | right
        return len(left & right) / len(union) if union else 1.0

    def lookup(
        self,
        scope: SemanticCacheScope,
        text: str,
        *,
        minimum_confidence: float,
    ) -> SemanticCacheHit | None:
        signature = self.signature(text)
        if len(signature) < self.min_tokens:
            return None
        best: SemanticCacheHit | None = None
        for candidate in self.store.semantic_cache_candidates(
            scope.tenant_id,
            scope.project_id,
            scope.namespace_hash,
            self.clock(),
        ):
            confidence = float(candidate["confidence"])
            if confidence < minimum_confidence:
                continue
            similarity = self.similarity(signature, candidate["signature"])
            if similarity < self.similarity_threshold or signature != candidate["signature"]:
                continue
            if best is None or similarity > best.similarity:
                best = SemanticCacheHit(
                    key_hash=candidate["key_hash"],
                    source_run_id=candidate["source_run_id"],
                    response=candidate["response"],
                    similarity=similarity,
                    confidence=confidence,
                )
        return best

    def put(
        self,
        scope: SemanticCacheScope,
        text: str,
        source_run_id: str,
        response: dict[str, Any],
        *,
        confidence: float,
    ) -> None:
        signature = self.signature(text)
        if len(signature) < self.min_tokens:
            return
        key_payload = f"{scope.namespace_hash}\0{'|'.join(sorted(signature))}"
        key_hash = hashlib.sha256(key_payload.encode("utf-8")).hexdigest()
        now = self.clock()
        self.store.put_semantic_cache(
            key_hash=key_hash,
            tenant_id=scope.tenant_id,
            project_id=scope.project_id,
            namespace_hash=scope.namespace_hash,
            signature=signature,
            source_run_id=source_run_id,
            response=response,
            confidence=confidence,
            created_at_epoch=now,
            expires_at_epoch=now + self.ttl_seconds,
            max_entries=self.max_entries_per_project,
        )

    def record_hit(self, hit: SemanticCacheHit) -> None:
        self.store.record_semantic_cache_hit(hit.key_hash)

    def invalidate(self, tenant_id: str, project_id: str, reason: str) -> int:
        return self.store.invalidate_semantic_cache(
            tenant_id, project_id, reason, self.clock()
        )

    def stats(self, tenant_id: str, project_id: str) -> dict[str, int]:
        return self.store.semantic_cache_stats(
            tenant_id, project_id, self.clock()
        )