"""Describe input traces without running any caching policy."""

from collections import Counter, defaultdict
from statistics import median


WORKLOADS = ("sequential", "repetitive", "mixed")
CAPACITIES = (102400, 512000, 1048576, 2097152, 5242880, 10485760)
CAPACITY_LABELS = ("100 KiB", "500 KiB", "1 MiB", "2 MiB", "5 MiB", "10 MiB")


def characterize(resources, requests, capacities=CAPACITIES):
    """Return tables for one trace; percentages are 0..100, sizes are bytes.

    Reuse gap = difference between consecutive request positions for the same
    URL (an immediate repeat has gap 1). It is not an LRU stack distance.
    """
    counts = Counter(request.resource_url for request in requests)
    client_requests = defaultdict(list)
    gaps, last_position = [], {}
    for position, request in enumerate(requests):
        client_requests[request.client_id].append(request)
        if request.resource_url in last_position:
            gaps.append(position - last_position[request.resource_url])
        last_position[request.resource_url] = position
    total = len(requests)
    total_bytes = sum(resources[url].size_bytes * count for url, count in counts.items())
    # Stable ties by URL, independent of which resource appears first.
    ranked = sorted(counts, key=lambda url: (-counts[url], url))
    rank = {url: index + 1 for index, url in enumerate(ranked)}
    distribution = [
        {
            "resource_url": url,
            "size_bytes": resource.size_bytes,
            "origin_latency_ms": resource.origin_latency_ms,
            "requests": counts[url],
            "request_share_pct": 100 * counts[url] / total if total else 0,
            "requested_bytes": counts[url] * resource.size_bytes,
            "request_rank": rank.get(url, ""),
        }
        for url, resource in sorted(resources.items())
    ]
    by_url = {row["resource_url"]: row for row in distribution}
    top_five = [by_url[url] for url in ranked[:5]]
    summary = {
        "requests": total,
        "distinct_resources": len(counts),
        "distinct_clients": len(client_requests),
        "requested_bytes": total_bytes,
        "top_five_share_pct": 100 * sum(counts[url] for url in ranked[:5]) / total if total else 0,
        "unique_resource_bytes": sum(resources[url].size_bytes for url in counts),
        "repeat_requests": len(gaps),
        "median_reuse_gap_requests": median(gaps) if gaps else "",
        "reuse_within_5_requests_pct": 100 * sum(gap <= 5 for gap in gaps) / len(gaps) if gaps else 0,
    }
    oversized = []
    for capacity in capacities:
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacities must be positive integer byte counts")
        oversized_count = sum(count for url, count in counts.items() if resources[url].size_bytes > capacity)
        oversized_bytes = sum(count * resources[url].size_bytes for url, count in counts.items()
                              if resources[url].size_bytes > capacity)
        oversized.append({
            "capacity_bytes": capacity,
            "oversized_requests": oversized_count,
            "oversized_request_share_pct": 100 * oversized_count / total if total else 0,
            "oversized_requested_bytes": oversized_bytes,
            "oversized_byte_share_pct": 100 * oversized_bytes / total_bytes if total_bytes else 0,
            # Optimistic bounds exclude compulsory first misses and competition.
            "hit_ratio_upper_bound_pct": 100 * (total - oversized_count) / total if total else 0,
            "byte_hit_ratio_upper_bound_pct": 100 * (total_bytes - oversized_bytes) / total_bytes if total_bytes else 0,
        })
    clients = []
    for client, trace in sorted(client_requests.items()):
        local = Counter(request.resource_url for request in trace)
        clients.append({
            "client_id": client,
            "requests": len(trace),
            "distinct_resources": len(local),
            "requested_bytes": sum(resources[url].size_bytes * count for url, count in local.items()),
            "top_three_share_pct": 100 * sum(count for _, count in local.most_common(3)) / len(trace),
            "oversized_requests_at_5MiB": sum(count for url, count in local.items() if resources[url].size_bytes > 5242880),
        })
    return {"summary": [summary], "resource_distribution": distribution, "top_five": top_five,
            "oversized_by_capacity": oversized, "clients": clients}
