from pathlib import Path

from app.cache import PersistentSemanticCache, SemanticCacheScope
from app.database import RunStore


def test_persistent_cache_is_scoped_versioned_and_survives_recreation(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'semantic-v2.db').as_posix()}")
    scope = SemanticCacheScope("tenant-a", "project-a", "behavior-v1")
    cache = PersistentSemanticCache(store, similarity_threshold=0.8)
    cache.put(scope, "classify stable support ticket", "run-1", {"answer": "ok"}, confidence=0.9)

    recreated = PersistentSemanticCache(store, similarity_threshold=0.8)
    hit = recreated.lookup(
        scope,
        "classify stable support ticket please",
        minimum_confidence=0.85,
    )

    assert hit is not None
    assert hit.source_run_id == "run-1"
    assert hit.response == {"answer": "ok"}
    assert recreated.lookup(
        SemanticCacheScope("tenant-b", "project-a", "behavior-v1"),
        "classify stable support ticket please",
        minimum_confidence=0.85,
    ) is None
    assert recreated.lookup(
        SemanticCacheScope("tenant-a", "project-a", "behavior-v2"),
        "classify stable support ticket please",
        minimum_confidence=0.85,
    ) is None


def test_confidence_ttl_invalidation_and_bounded_storage(tmp_path: Path) -> None:
    now = [100.0]
    store = RunStore(f"sqlite:///{(tmp_path / 'semantic-lifecycle.db').as_posix()}")
    scope = SemanticCacheScope("tenant-a", "project-a", "behavior-v1")
    cache = PersistentSemanticCache(
        store,
        similarity_threshold=1,
        ttl_seconds=10,
        max_entries_per_project=2,
        clock=lambda: now[0],
    )
    cache.put(scope, "alpha", "run-low", {"answer": "low"}, confidence=0.7)
    assert cache.lookup(scope, "alpha", minimum_confidence=0.8) is None

    cache.put(scope, "beta", "run-beta", {"answer": "beta"}, confidence=0.9)
    cache.put(scope, "gamma", "run-gamma", {"answer": "gamma"}, confidence=0.9)
    assert cache.stats("tenant-a", "project-a")["active_entries"] == 2
    assert cache.lookup(scope, "alpha", minimum_confidence=0.5) is None

    assert cache.invalidate("tenant-a", "project-a", "manual") == 2
    assert cache.lookup(scope, "beta", minimum_confidence=0.8) is None

    cache.put(scope, "delta", "run-delta", {"answer": "delta"}, confidence=0.9)
    now[0] = 111.0
    assert cache.lookup(scope, "delta", minimum_confidence=0.8) is None


def test_semantic_cache_rejects_meaningful_high_overlap_changes(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'semantic-meaning.db').as_posix()}")
    scope = SemanticCacheScope("tenant-a", "project-a", "behavior-v1")
    cache = PersistentSemanticCache(store, similarity_threshold=0.8)
    source = "classify claim is approved " + " ".join(f"stable{index}" for index in range(40))
    changed = source.replace("approved", "rejected")
    cache.put(scope, source, "run-1", {"answer": "approved"}, confidence=1.0)

    assert cache.lookup(scope, f"{source} please", minimum_confidence=0.8) is not None
    assert cache.lookup(scope, changed, minimum_confidence=0.8) is None