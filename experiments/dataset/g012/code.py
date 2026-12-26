from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import threading
import time
from typing import Generic, Optional, TypeVar

K = TypeVar("K")
V = TypeVar("V")

_UNSET = object()


@dataclass(slots=True)
class _CacheEntry(Generic[V]):
    value: V
    expires_at: Optional[float]


class ThreadSafeLRUCache(Generic[K, V]):
    """Thread-safe in-memory LRU cache with size limit and TTL expiration."""

    def __init__(
        self,
        max_size: int = 128,
        default_ttl: Optional[float] = None,
    ) -> None:
        if max_size < 0:
            raise ValueError("max_size must be >= 0")
        if default_ttl is not None and default_ttl < 0:
            raise ValueError("default_ttl must be >= 0 or None")

        self._max_size = max_size
        self._default_ttl = default_ttl
        self._entries: OrderedDict[K, _CacheEntry[V]] = OrderedDict()
        self._lock = threading.RLock()

    def get(self, key: K, default: Optional[V] = None) -> Optional[V]:
        """Return the value for key if present and unexpired; otherwise return default."""
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return default

            if self._is_expired(entry, time.monotonic()):
                del self._entries[key]
                return default

            self._entries.move_to_end(key)
            return entry.value

    def set(
        self,
        key: K,
        value: V,
        ttl: Optional[float] | object = _UNSET,
    ) -> None:
        """
        Insert or update a key with an optional TTL (in seconds).

        - If ttl is omitted, default_ttl is used.
        - If ttl is None, the entry does not expire.
        - If ttl <= 0, the key is removed (if present) and not stored.
        """
        effective_ttl: Optional[float]
        if ttl is _UNSET:
            effective_ttl = self._default_ttl
        else:
            effective_ttl = ttl  # type: ignore[assignment]

        if effective_ttl is not None and effective_ttl <= 0:
            with self._lock:
                self._entries.pop(key, None)
            return

        if self._max_size == 0:
            return

        now = time.monotonic()
        expires_at = None if effective_ttl is None else now + effective_ttl

        with self._lock:
            if key in self._entries:
                self._entries[key] = _CacheEntry(value=value, expires_at=expires_at)
                self._entries.move_to_end(key)
                return

            if len(self._entries) >= self._max_size:
                self._purge_expired_locked(now)

            while len(self._entries) >= self._max_size:
                self._entries.popitem(last=False)  # Evict least-recently-used

            self._entries[key] = _CacheEntry(value=value, expires_at=expires_at)

    def delete(self, key: K) -> bool:
        """Remove key from the cache. Returns True if it existed."""
        with self._lock:
            return self._entries.pop(key, None) is not None

    def clear(self) -> None:
        """Remove all entries from the cache."""
        with self._lock:
            self._entries.clear()

    def purge_expired(self) -> int:
        """Actively remove all expired entries. Returns the number of removed items."""
        with self._lock:
            return self._purge_expired_locked(time.monotonic())

    def __contains__(self, key: object) -> bool:
        with self._lock:
            entry = self._entries.get(key)  # type: ignore[arg-type]
            if entry is None:
                return False
            if self._is_expired(entry, time.monotonic()):
                del self._entries[key]  # type: ignore[arg-type]
                return False
            return True

    def __len__(self) -> int:
        with self._lock:
            self._purge_expired_locked(time.monotonic())
            return len(self._entries)

    @staticmethod
    def _is_expired(entry: _CacheEntry[V], now: float) -> bool:
        return entry.expires_at is not None and now >= entry.expires_at

    def _purge_expired_locked(self, now: float) -> int:
        expired_keys = [
            key for key, entry in self._entries.items() if self._is_expired(entry, now)
        ]
        for key in expired_keys:
            del self._entries[key]
        return len(expired_keys)
