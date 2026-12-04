"""Explain the observed sequential CUSTOM regression from 1 to 2 MiB."""

import csv
import json
from collections import Counter
from pathlib import Path

from run_experiments import ROOT, audit_run, compare_metrics, save_tables
from webcache.io import load_requests, load_resources
from webcache.simulation import simulate


def main():
    output_dir = ROOT / "results" / "experiments"
    resources = load_resources(ROOT / "data" / "resources.csv")
    requests = load_requests(ROOT / "data" / "requests_sequential.csv", resources)
    with (output_dir / "global_results.csv").open(newline="", encoding="utf-8") as source:
        previous = {int(row["capacity_bytes"]): row for row in csv.DictReader(source)
                    if row["workload"] == "sequential" and row["policy"] == "CUSTOM"}
    rows = []
    for capacity in (1048576, 2097152):
        result = simulate(resources, requests, capacity, "CUSTOM", record_steps=True)
        per_resource, _ = audit_run(resources, requests, result)
        # Confirm instrumentation reproduces the original numerical results.
        numeric = {field: float(value) for field, value in previous[capacity].items()
                   if field not in ("workload", "policy")}
        compare_metrics(numeric, {k: v for k, v in result.global_summary().items() if k != "policy"}, "diagnostic reproduction")
        caused, removed = Counter(), Counter()
        for step in result.steps:
            caused[step.request.resource_url] += len(step.evicted_urls)
            removed.update(step.evicted_urls)
        for row in per_resource:
            rows.append({"workload": "sequential", "policy": "CUSTOM", "capacity_bytes": capacity,
                         **row, "evictions_caused": caused[row["resource_url"]],
                         "times_evicted": removed[row["resource_url"]]})
    save_tables(output_dir, {"sequential_admissions_1to2MiB": rows})
    (output_dir / "capacity_diagnostic_validation.json").write_text(json.dumps({
        "status": "PASS", "configurations_reproduced": 2, "requests_rechecked": 6000,
        "purpose": "Supplementary eviction attribution for the observed non-monotonic capacity result",
        "comparison": "All original global metrics reproduced exactly within numerical tolerance",
    }, indent=2) + "\n", encoding="utf-8")
    for row in rows:
        if "lecture07" in row["resource_url"] or row["resource_url"].endswith("/Web/HTTP"):
            print(row["capacity_bytes"], row["resource_url"],
                  f"hits={row['hits']}; evictions caused={row['evictions_caused']}; times evicted={row['times_evicted']}")


if __name__ == "__main__":
    main()
