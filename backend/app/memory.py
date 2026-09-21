from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass, field
from uuid import uuid4

from .context_optimization import ContextOptimizer


@dataclass
class MemoryEntry:
    id: str
    project_id: str
    content: str
    optimized_content: str
    content_hash: str
    agents: set[str] = field(default_factory=set)
    tags: set[str] = field(default_factory=set)
    created_at: float = field(default_factory=time.time)
    access_count: int = 0


class SharedMemory:
    def __init__(self, optimizer: ContextOptimizer) -> None:
        self.optimizer = optimizer
        self._entries: dict[str, MemoryEntry] = {}
        self._hash_index: dict[tuple[str, str], str] = {}

    def put(self, project_id: str, content: str, agent: str, tags: list[str]) -> dict[str, object]:
        normalized = " ".join(content.split())
        content_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        existing_id = self._hash_index.get((project_id, content_hash))
        if existing_id:
            entry = self._entries[existing_id]
            entry.agents.add(agent)
            entry.tags.update(tags)
            return self._serialize(entry, deduplicated=True)
        optimized = self.optimizer.optimize(content, reversible=False, retrieval_policy="memory")
        entry = MemoryEntry(
            id=str(uuid4()),
            project_id=project_id,
            content=content,
            optimized_content=optimized.optimized_content,
            content_hash=content_hash,
            agents={agent},
            tags=set(tags),
        )
        self._entries[entry.id] = entry
        self._hash_index[(project_id, content_hash)] = entry.id
        return self._serialize(entry, deduplicated=False)

    def search(self, project_id: str, query: str, limit: int = 10) -> list[dict[str, object]]:
        terms = set(re.findall(r"[a-z0-9_]+", query.casefold()))
        ranked: list[tuple[int, MemoryEntry]] = []
        for entry in self._entries.values():
            if entry.project_id != project_id:
                continue
            haystack = set(re.findall(r"[a-z0-9_]+", f"{entry.content} {' '.join(entry.tags)}".casefold()))
            score = len(terms & haystack)
            if score or not terms:
                ranked.append((score, entry))
        ranked.sort(key=lambda item: (item[0], item[1].created_at), reverse=True)
        results = []
        for score, entry in ranked[:limit]:
            entry.access_count += 1
            payload = self._serialize(entry, deduplicated=False)
            payload["score"] = score
            results.append(payload)
        return results

    def stats(self, project_id: str) -> dict[str, int | str]:
        entries = [entry for entry in self._entries.values() if entry.project_id == project_id]
        return {
            "scope": "process_local",
            "entries": len(entries),
            "agents": len({agent for entry in entries for agent in entry.agents}),
            "accesses": sum(entry.access_count for entry in entries),
        }

    @staticmethod
    def _serialize(entry: MemoryEntry, deduplicated: bool) -> dict[str, object]:
        return {
            "id": entry.id,
            "content": entry.content,
            "optimized_content": entry.optimized_content,
            "agents": sorted(entry.agents),
            "tags": sorted(entry.tags),
            "created_at": entry.created_at,
            "access_count": entry.access_count,
            "deduplicated": deduplicated,
            "scope": "process_local",
        }