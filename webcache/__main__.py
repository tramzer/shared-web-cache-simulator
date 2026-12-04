"""Command-line entry point: python3 -m webcache --help."""

import argparse
import csv
import json
from pathlib import Path

from .cache import POLICIES
from .io import load_requests, load_resources
from .simulation import simulate


STEP_FIELDS = (
    "step", "timestamp", "resource_url", "client_id", "result", "evicted_urls",
    "cache_urls_oldest_first", "cache_used_bytes", "response_ms",
    "cumulative_origin_bytes", "cumulative_hits",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate a shared HTTP cache without network access.")
    parser.add_argument("--resources", required=True, type=Path, help="resource metadata CSV")
    parser.add_argument("--trace", required=True, type=Path, help="chronological request CSV")
    parser.add_argument("--policy", required=True, type=str.upper, choices=POLICIES)
    parser.add_argument("--capacity-bytes", required=True, type=int, help="positive capacity in bytes")
    parser.add_argument("--hit-latency-ms", type=float, default=5.0)
    parser.add_argument("--summary-json", type=Path, help="save global and per-client metrics")
    parser.add_argument("--steps-csv", type=Path, help="save each request's result and cache state")
    args = parser.parse_args()
    try:
        resources = load_resources(args.resources)
        requests = load_requests(args.trace, resources)
        result = simulate(
            resources, requests, args.capacity_bytes, args.policy,
            args.hit_latency_ms, record_steps=args.steps_csv is not None,
        )
        summary = json.dumps(result.as_dict(), indent=2, allow_nan=False)
        if args.summary_json:
            args.summary_json.parent.mkdir(parents=True, exist_ok=True)
            args.summary_json.write_text(summary + "\n", encoding="utf-8")
        if args.steps_csv:
            args.steps_csv.parent.mkdir(parents=True, exist_ok=True)
            with args.steps_csv.open("w", newline="", encoding="utf-8") as output:
                writer = csv.DictWriter(output, fieldnames=STEP_FIELDS)
                writer.writeheader()
                for step in result.steps:
                    writer.writerow({
                        "step": step.step,
                        "timestamp": step.request.timestamp.isoformat(),
                        "resource_url": step.request.resource_url,
                        "client_id": step.request.client_id,
                        "result": "HIT" if step.hit else "MISS",
                        "evicted_urls": json.dumps(step.evicted_urls),
                        "cache_urls_oldest_first": json.dumps(step.cache_urls_oldest_first),
                        "cache_used_bytes": step.cache_used_bytes,
                        "response_ms": step.response_ms,
                        "cumulative_origin_bytes": step.cumulative_origin_bytes,
                        "cumulative_hits": step.cumulative_hits,
                    })
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(summary)


if __name__ == "__main__":
    main()
