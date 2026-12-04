"""Small data objects shared by the input reader and simulator."""

from dataclasses import dataclass
from datetime import datetime
from typing import Tuple


@dataclass(frozen=True)
class Resource:
    url: str
    size_bytes: int
    origin_latency_ms: float


@dataclass(frozen=True)
class Request:
    timestamp: datetime
    client_id: str
    resource_url: str


@dataclass
class CacheEntry:
    resource: Resource
    inserted_at: int
    last_access: int
    frequency: int = 1


@dataclass(frozen=True)
class StepResult:
    step: int
    request: Request
    hit: bool
    evicted_urls: Tuple[str, ...]
    cache_urls_oldest_first: Tuple[str, ...]
    cache_used_bytes: int
    response_ms: float
    cumulative_origin_bytes: int
    cumulative_hits: int
