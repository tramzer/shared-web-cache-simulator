"""Compare every request and field against the instructor's reference CSVs."""

import argparse
import csv
import json
from pathlib import Path

from webcache.cache import STANDARD_POLICIES
from webcache.io import load_requests, load_resources
from webcache.simulation import simulate


ROOT = Path(__file__).resolve().parent
FIELDS = (
    "step", "resource_id", "client_id", "result", "evicted",
    "cache_contents_oldest_first", "cache_used_KiB", "response_ms",
    "cumulative_origin_bytes", "cumulative_hits",
)
# These labels exist only in the supplied answer key, not in the simulator.
REFERENCE_LABELS = {
    "https://learn.university.edu/courses/ics/index.html": "A",
    "https://learn.university.edu/static/main.css": "B",
    "https://learn.university.edu/static/logo.svg": "C",
    "https://cdn.university.edu/images/avatar-default.png": "D",
    "https://pypi.org/static/css/warehouse.css": "E",
}


def reference_rows(result):
    rows = []
    for step in result.steps:
        rows.append({
            "step": str(step.step),
            "resource_id": REFERENCE_LABELS[step.request.resource_url],
            "client_id": step.request.client_id,
            "result": "HIT" if step.hit else "MISS",
            "evicted": ",".join(REFERENCE_LABELS[url] for url in step.evicted_urls) or "-",
            "cache_contents_oldest_first": ",".join(
                REFERENCE_LABELS[url] for url in step.cache_urls_oldest_first
            ),
            "cache_used_KiB": f"{step.cache_used_bytes / 1024:g}",
            "response_ms": f"{step.response_ms:g}",
            "cumulative_origin_bytes": str(step.cumulative_origin_bytes),
            "cumulative_hits": str(step.cumulative_hits),
        })
    return rows


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def validate(data_dir=ROOT / "data", reference_dir=ROOT / "reference", output_dir=None):
    resources = load_resources(data_dir / "resources.csv")
    requests = load_requests(data_dir / "requests_reference.csv", resources)
    results, checked = [], {}
    for policy in STANDARD_POLICIES:
        result = simulate(resources, requests, 102400, policy, 5.0, record_steps=True)
        actual = reference_rows(result)
        with (reference_dir / f"expected_{policy.lower()}.csv").open(
            newline="", encoding="utf-8-sig"
        ) as source:
            reader = csv.DictReader(source)
            if reader.fieldnames != list(FIELDS):
                raise ValueError(f"{policy}: unexpected reference CSV columns")
            expected = list(reader)
        if len(actual) != len(expected):
            raise ValueError(f"{policy}: expected {len(expected)} requests, got {len(actual)}")
        for index, (observed, wanted) in enumerate(zip(actual, expected), start=1):
            for field in FIELDS:
                if observed[field] != wanted[field]:
                    raise ValueError(
                        f"{policy}, request {index}, {field}: "
                        f"expected {wanted[field]!r}, got {observed[field]!r}"
                    )
        checked[policy] = len(actual)
        results.append((result, actual))

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        for result, rows in results:
            write_csv(output_dir / f"actual_{result.policy.lower()}.csv", rows, FIELDS)
        summaries = [result.global_summary() for result, _ in results]
        clients = [row for result, _ in results for row in result.client_summaries()]
        write_csv(output_dir / "summary.csv", summaries, summaries[0].keys())
        write_csv(output_dir / "per_client.csv", clients, clients[0].keys())
        (output_dir / "validation.json").write_text(json.dumps({
            "status": "PASS",
            "capacity_bytes": 102400,
            "hit_latency_ms": 5,
            "requests_checked_per_policy": checked,
            "fields_checked_per_request": len(FIELDS),
            "field_comparisons": sum(checked.values()) * len(FIELDS),
            "comparison": "Exact match against all supplied per-request CSV fields",
        }, indent=2) + "\n", encoding="utf-8")
    return [result for result, _ in results]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--reference-dir", type=Path, default=ROOT / "reference")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results" / "reference")
    args = parser.parse_args()
    try:
        results = validate(args.data_dir, args.reference_dir, args.output_dir)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"FAIL: {error}\n")
    for result in results:
        summary = result.global_summary()
        print(
            f"PASS {result.policy}: {len(result.steps)} requests, all {len(FIELDS)} fields match; "
            f"hits={summary['hits']}, hit ratio={summary['hit_ratio_pct']:.2f}%, "
            f"byte-hit ratio={summary['byte_hit_ratio_pct']:.2f}%, "
            f"origin={summary['origin_bytes']} bytes, "
            f"average response={summary['average_response_ms']:.2f} ms"
        )
    print(f"Validation results saved to {args.output_dir}")


if __name__ == "__main__":
    main()
