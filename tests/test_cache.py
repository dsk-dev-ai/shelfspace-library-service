from __future__ import annotations

import pytest

from cache import LRUCache


def test_lru_cache_evicts_least_recently_used_entry() -> None:
    cache = LRUCache(max_size=2)
    cache.put("a", 1)
    cache.put("b", 2)

    assert cache.get("a") == 1
    cache.put("c", 3)

    assert "a" in cache
    assert "c" in cache
    assert "b" not in cache
    assert len(cache) == 2
    assert cache.evictions == 1


def test_lru_cache_reports_hits_misses_and_invalidation() -> None:
    cache = LRUCache(max_size=3)
    assert cache.get("missing") is None
    cache.put("python", ["book"])
    assert cache.get("python") == ["book"]
    cache.clear()

    stats = cache.stats()
    assert stats == {
        "hits": 1,
        "misses": 1,
        "evictions": 0,
        "invalidations": 1,
        "size": 0,
        "max_size": 3,
    }


def test_lru_cache_rejects_invalid_max_size() -> None:
    with pytest.raises(ValueError):
        LRUCache(max_size=0)
