"""The memory report behind ``/api/health/memory``: what is resident and how the cache has fared."""

from __future__ import annotations

from typing import Any

from .books import BookLibrary
from .memory_guard import MemoryGuard


def memory_report(guard: MemoryGuard, library: BookLibrary) -> dict[str, Any]:
    """Current RSS against the limits, which books are loaded, and the book cache's counters.

    Args:
        guard: The memory guard, for RSS, limits and forced-eviction counts.
        library: The book library.
    """
    stats = library.cache_stats()
    return {
        **guard.snapshot(),
        "loadedBooks": library.loaded_ids(),
        "cache": {
            "entries": stats.entries,
            "maxEntries": stats.max_entries,
            "hits": stats.hits,
            "misses": stats.misses,
            "evictions": stats.evictions,
        },
    }
