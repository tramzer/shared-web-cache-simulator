"""Process requests and measure global and per-client performance."""

import math
from dataclasses import dataclass
from typing import Dict, Iterable, List

from .cache import SharedCache
from .models import Request, Resource, StepResult


@dataclass
class Metrics:
    requests: int = 0
    hits: int = 0
    requested_bytes: int = 0
    hit_bytes: int = 0
    origin_bytes: int = 0
    total_response_ms: float = 0.0

    def record(self, resource: Resource, hit: bool, response_ms: float) -> None:
        self.requests += 1
        self.requested_bytes += resource.size_bytes
        self.total_response_ms += response_ms
        if hit:
            self.hits += 1
            self.hit_bytes += resource.size_bytes
        else:
            self.origin_bytes += resource.size_bytes

    def as_dict(self) -> dict:
        return {
            "requests": self.requests,
            "hits": self.hits,
            "misses": self.requests - self.hits,
            "hit_ratio_pct": 100 * self.hits / self.requests if self.requests else 0.0,
            "requested_bytes": self.requested_bytes,
            "hit_bytes": self.hit_bytes,
            "byte_hit_ratio_pct": (
                100 * self.hit_bytes / self.requested_bytes if self.requested_bytes else 0.0
            ),
            "origin_bytes": self.origin_bytes,
            "total_response_ms": self.total_response_ms,
            "average_response_ms": self.total_response_ms / self.requests if self.requests else 0.0,
        }


@dataclass
class SimulationResult:
    policy: str
    capacity_bytes: int
    hit_latency_ms: float
    global_metrics: Metrics
    client_metrics: Dict[str, Metrics]
    evictions: int
    oversized_requests: int
    sum_used_bytes: int
    steps: List[StepResult]

    def global_summary(self) -> dict:
        count = self.global_metrics.requests
        return {
            "policy": self.policy,
            "capacity_bytes": self.capacity_bytes,
            "hit_latency_ms": self.hit_latency_ms,
            **self.global_metrics.as_dict(),
            "evictions": self.evictions,
            "oversized_requests": self.oversized_requests,
            "average_cache_utilization_pct": (
                100 * self.sum_used_bytes / (count * self.capacity_bytes) if count else 0.0
            ),
        }

    def client_summaries(self) -> List[dict]:
        return [
            {"policy": self.policy, "client_id": client, **metrics.as_dict()}
            for client, metrics in sorted(self.client_metrics.items())
        ]

    def as_dict(self) -> dict:
        return {"global": self.global_summary(), "clients": self.client_summaries()}


def simulate(
    resources: Dict[str, Resource],
    requests: Iterable[Request],
    capacity_bytes: int,
    policy: str,
    hit_latency_ms: float = 5.0,
    record_steps: bool = False,
) -> SimulationResult:
    """Start an empty cache and process a chronological trace once.

    Request timestamps establish order; their gaps do not add response time.
    A miss costs the origin latency alone. No network connections are made.
    """
    if not math.isfinite(hit_latency_ms) or hit_latency_ms < 0:
        raise ValueError("cache-hit latency must be finite and nonnegative")
    cache = SharedCache(capacity_bytes, policy, hit_latency_ms)
    result = SimulationResult(cache.policy, capacity_bytes, hit_latency_ms, Metrics(), {}, 0, 0, 0, [])
    previous = None
    for step, request in enumerate(requests, start=1):
        if request.timestamp.utcoffset() is None:
            raise ValueError("request timestamps must include a timezone")
        if previous is not None and request.timestamp < previous:
            raise ValueError("requests must be in chronological order")
        previous = request.timestamp
        if request.resource_url not in resources:
            raise ValueError(f"resource missing from metadata: {request.resource_url}")
        resource = resources[request.resource_url]
        hit, evicted = cache.access(resource, step)
        response_ms = hit_latency_ms if hit else resource.origin_latency_ms

        result.global_metrics.record(resource, hit, response_ms)
        if request.client_id not in result.client_metrics:
            result.client_metrics[request.client_id] = Metrics()
        result.client_metrics[request.client_id].record(resource, hit, response_ms)
        result.evictions += len(evicted)
        result.oversized_requests += int(resource.size_bytes > capacity_bytes)
        result.sum_used_bytes += cache.used_bytes

        if record_steps:
            result.steps.append(StepResult(
                step, request, hit, evicted, tuple(cache.entries), cache.used_bytes,
                response_ms, result.global_metrics.origin_bytes, result.global_metrics.hits,
            ))
    return result
