"""A byte-limited cache shared by all clients."""

from typing import Dict, Tuple

from .models import CacheEntry, Resource


STANDARD_POLICIES = ("FIFO", "LRU", "LFU")
POLICIES = STANDARD_POLICIES + ("CUSTOM",)


class SharedCache:
    def __init__(self, capacity_bytes: int, policy: str, hit_latency_ms: float = 5.0):
        if type(capacity_bytes) is not int or capacity_bytes <= 0:
            raise ValueError("cache capacity must be a positive integer number of bytes")
        self.policy = policy.upper()
        if self.policy not in POLICIES:
            raise ValueError(f"unknown policy: {policy}; choose {', '.join(POLICIES)}")
        self.capacity_bytes = capacity_bytes
        self.hit_latency_ms = hit_latency_ms
        self.used_bytes = 0
        # Python dictionaries retain insertion order. Hits never reorder entries.
        self.entries: Dict[str, CacheEntry] = {}

    def _benefit_score(self, entry: CacheEntry, step: int) -> float:
        """Heuristic latency benefit per byte, reduced as the entry grows older."""
        saving_ms = max(0.0, entry.resource.origin_latency_ms - self.hit_latency_ms)
        age = max(1, step - entry.last_access)
        size = max(1, entry.resource.size_bytes)
        return entry.frequency * saving_ms / (size * age)

    def _victim(self, step: int) -> str:
        if self.policy == "FIFO":
            return next(iter(self.entries))
        if self.policy == "LRU":
            return min(self.entries, key=lambda url: self.entries[url].last_access)
        if self.policy == "CUSTOM":
            return min(
                self.entries,
                key=lambda url: (
                    self._benefit_score(self.entries[url], step),
                    self.entries[url].last_access,
                ),
            )
        # Frequency is counted only during the current stay in the cache.
        return min(
            self.entries,
            key=lambda url: (self.entries[url].frequency, self.entries[url].last_access),
        )

    def access(self, resource: Resource, step: int) -> Tuple[bool, Tuple[str, ...]]:
        """Return (hit, evicted URLs), using the request index as logical time."""
        if resource.url in self.entries:
            entry = self.entries[resource.url]
            entry.last_access = step
            entry.frequency += 1
            return True, ()

        # An uncacheable-size miss must not disturb the existing cache.
        if resource.size_bytes > self.capacity_bytes:
            return False, ()

        evicted = []
        while self.used_bytes + resource.size_bytes > self.capacity_bytes:
            victim = self._victim(step)
            self.used_bytes -= self.entries[victim].resource.size_bytes
            del self.entries[victim]
            evicted.append(victim)

        self.entries[resource.url] = CacheEntry(resource, step, step)
        self.used_bytes += resource.size_bytes
        return False, tuple(evicted)
