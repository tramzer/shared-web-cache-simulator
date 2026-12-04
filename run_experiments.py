"""Run and audit the required 4 policies x 3 workloads x 6 capacities."""

import argparse
import csv
import hashlib
import json
import math
import platform
from collections import defaultdict
from pathlib import Path

from validate_reference import validate
from webcache.cache import POLICIES, STANDARD_POLICIES
from webcache.io import load_requests, load_resources
from webcache.simulation import simulate
from webcache.workloads import CAPACITIES, WORKLOADS


ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def metrics_from_events(events):
    """Independent arithmetic from (size, hit, response) observations."""
    count = len(events)
    hits = sum(hit for _, hit, _ in events)
    requested = sum(size for size, _, _ in events)
    hit_bytes = sum(size for size, hit, _ in events if hit)
    latency = sum(response for _, _, response in events)
    return {
        "requests": count, "hits": hits, "misses": count - hits,
        "requested_bytes": requested, "hit_bytes": hit_bytes,
        "origin_bytes": requested - hit_bytes, "total_response_ms": latency,
        "hit_ratio_pct": 100 * hits / count if count else 0,
        "byte_hit_ratio_pct": 100 * hit_bytes / requested if requested else 0,
        "average_response_ms": latency / count if count else 0,
    }


def compare_metrics(actual, expected, context):
    for field, wanted in expected.items():
        observed = actual.get(field)
        if isinstance(wanted, int):
            matches = observed == wanted
        else:
            matches = observed is not None and math.isclose(observed, wanted, rel_tol=1e-12, abs_tol=1e-10)
        require(matches, f"{context}: {field}: expected {wanted}, got {observed}")


def audit_run(resources, requests, result):
    """Audit states, reconstruct metrics, and apply a no-eviction oracle if valid.

    This does not prove optimality or independently reimplement replacement
    policies. Reference comparisons and policy unit tests check eviction rules.
    """
    require(len(result.steps) == len(requests), "step count differs from input")
    previous = ()
    events, client_events, resource_events = [], defaultdict(list), defaultdict(list)
    used_sum, evictions, oversized = 0, 0, 0
    cacheable_urls = {request.resource_url for request in requests
                      if resources[request.resource_url].size_bytes <= result.capacity_bytes}
    fits_all = sum(resources[url].size_bytes for url in cacheable_urls) <= result.capacity_bytes
    seen = set()
    for index, (request, step) in enumerate(zip(requests, result.steps), 1):
        resource = resources[request.resource_url]
        current = step.cache_urls_oldest_first
        require(step.step == index and step.request == request, "request order changed")
        require(step.hit == (resource.url in previous), "hit does not match previous cache")
        require(len(current) == len(set(current)), "duplicate cached resource")
        require(len(step.evicted_urls) == len(set(step.evicted_urls)), "duplicate eviction")
        require(set(step.evicted_urls) <= set(previous), "evicted an uncached resource")
        used = sum(resources[url].size_bytes for url in current)
        require(used == step.cache_used_bytes and 0 <= used <= result.capacity_bytes, "invalid cache occupancy")
        is_oversized = resource.size_bytes > result.capacity_bytes
        if step.hit or is_oversized:
            require(current == previous and not step.evicted_urls, "hit or oversized miss changed contents")
        else:
            remaining = tuple(url for url in previous if url not in step.evicted_urls)
            require(current == remaining + (resource.url,), "invalid admission or insertion order")
        response = result.hit_latency_ms if step.hit else resource.origin_latency_ms
        require(step.response_ms == response, "incorrect response time")
        observation = (resource.size_bytes, step.hit, response)
        events.append(observation)
        client_events[request.client_id].append(observation)
        resource_events[resource.url].append(observation)
        evictions += len(step.evicted_urls)
        oversized += is_oversized
        used_sum += used
        if fits_all:
            require(step.hit == (resource.url in seen), "no-eviction oracle disagrees with hit")
            require(not step.evicted_urls, "eviction despite room for every cacheable resource")
            if not is_oversized:
                seen.add(resource.url)
        previous = current
    global_expected = metrics_from_events(events)
    compare_metrics(result.global_summary(), {
        **global_expected, "evictions": evictions, "oversized_requests": oversized,
        "average_cache_utilization_pct": 100 * used_sum / (len(requests) * result.capacity_bytes) if requests else 0,
    }, "global audit")
    require(set(result.client_metrics) == set(client_events), "client set differs from trace")
    for client, client_observations in client_events.items():
        compare_metrics(result.client_metrics[client].as_dict(), metrics_from_events(client_observations), client)
    require(all(0 <= result.global_summary()[field] <= 100 for field in
                ("hit_ratio_pct", "byte_hit_ratio_pct", "average_cache_utilization_pct")), "percentage outside 0..100")
    return [
        {"resource_url": url, "size_bytes": resources[url].size_bytes,
         "origin_latency_ms": resources[url].origin_latency_ms,
         **metrics_from_events(observations)}
        for url, observations in sorted(resource_events.items())
    ], fits_all


def policy_differences(rows, group_fields):
    groups = defaultdict(dict)
    for row in rows:
        groups[tuple(row[field] for field in group_fields)][row["policy"]] = row
    differences = []
    for key, group in groups.items():
        custom = group["CUSTOM"]
        for policy in STANDARD_POLICIES:
            baseline = group[policy]
            old_latency = baseline["average_response_ms"]
            differences.append({
                **dict(zip(group_fields, key)), "baseline_policy": policy,
                "custom_hit_ratio_change_pp": custom["hit_ratio_pct"] - baseline["hit_ratio_pct"],
                "custom_byte_hit_ratio_change_pp": custom["byte_hit_ratio_pct"] - baseline["byte_hit_ratio_pct"],
                "custom_response_reduction_ms": old_latency - custom["average_response_ms"],
                "custom_response_reduction_pct": 100 * (old_latency - custom["average_response_ms"]) / old_latency if old_latency else 0,
                "custom_origin_reduction_bytes": baseline["origin_bytes"] - custom["origin_bytes"],
            })
    return differences


def run_suite(resources, traces, capacities=CAPACITIES):
    global_rows, client_rows, resource_rows, baselines = [], [], [], []
    checked_steps, oracle_runs = 0, 0
    for workload, requests in traces.items():
        observations = [(resources[q.resource_url].size_bytes, False,
                         resources[q.resource_url].origin_latency_ms) for q in requests]
        baselines.append({"workload": workload, **metrics_from_events(observations)})
        for capacity in capacities:
            for policy in POLICIES:
                result = simulate(resources, requests, capacity, policy, 5.0, record_steps=True)
                per_resource, oracle_applied = audit_run(resources, requests, result)
                checked_steps += len(requests)
                oracle_runs += oracle_applied
                context = {"workload": workload, "capacity_bytes": capacity, "hit_latency_ms": 5.0}
                global_rows.append({**context, **result.global_summary()})
                client_rows.extend({**context, **row} for row in result.client_summaries())
                resource_rows.extend({**context, "policy": policy, **row} for row in per_resource)
    keys = {(row["workload"], row["capacity_bytes"], row["policy"]) for row in global_rows}
    expected = {(w, c, p) for w in traces for c in capacities for p in POLICIES}
    require(keys == expected and len(global_rows) == len(expected), "configuration grid is incomplete or duplicated")
    at_5mib = [row for row in global_rows if row["capacity_bytes"] == 5242880]
    mixed_clients = [row for row in client_rows if row["workload"] == "mixed" and row["capacity_bytes"] == 5242880]
    winners = []
    for workload in traces:
        for capacity in capacities:
            group = [row for row in global_rows if row["workload"] == workload and row["capacity_bytes"] == capacity]
            record = {"workload": workload, "capacity_bytes": capacity}
            for field, choose in [("hit_ratio_pct", max), ("byte_hit_ratio_pct", max),
                                  ("average_response_ms", min), ("origin_bytes", min), ("evictions", min)]:
                best = choose(row[field] for row in group)
                record[field + "_winners"] = ";".join(row["policy"] for row in group
                    if math.isclose(row[field], best, rel_tol=1e-12, abs_tol=1e-10))
                record[field + "_best"] = best
            winners.append(record)
    tables = {
        "global_results": global_rows, "per_client_results": client_rows,
        "per_resource_results": resource_rows, "no_cache_baseline": baselines,
        "policy_comparison_5MiB": at_5mib, "mixed_clients_5MiB": mixed_clients,
        "policy_winners": winners,
        "custom_vs_standard": policy_differences(global_rows, ("workload", "capacity_bytes")),
        "mixed_client_changes_5MiB": policy_differences(mixed_clients, ("workload", "capacity_bytes", "client_id")),
    }
    audit = {"status": "PASS", "configurations": len(global_rows), "client_rows": len(client_rows),
             "resource_rows": len(resource_rows), "audited_requests": checked_steps,
             "no_eviction_oracle_runs": oracle_runs,
             "checks": ["complete unique configuration grid", "every request's cache state and byte limit",
                        "hit/miss consistency and admission", "global and per-client metrics reconstructed from events",
                        "independent first-miss oracle when all cacheable resources fit"]}
    return tables, audit


def save_tables(output_dir, tables):
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        require(bool(rows), f"empty required result table: {name}")
        with (output_dir / f"{name}.csv").open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results" / "experiments")
    args = parser.parse_args()
    try:
        validate()  # Always preserve the original standard-policy regression check.
        resources = load_resources(args.data_dir / "resources.csv")
        traces = {w: load_requests(args.data_dir / f"requests_{w}.csv", resources) for w in WORKLOADS}
        tables, audit = run_suite(resources, traces)
        save_tables(args.output_dir, tables)
        audit["reference_field_comparisons"] = 450
        (args.output_dir / "validation.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
        inputs = [args.data_dir / "resources.csv"] + [args.data_dir / f"requests_{w}.csv" for w in WORKLOADS]
        code_files = [Path(__file__)] + sorted((ROOT / "webcache").glob("*.py"))
        (args.output_dir / "manifest.json").write_text(json.dumps({
            "python_version": platform.python_version(), "policies": POLICIES,
            "workloads": WORKLOADS, "capacities_bytes": CAPACITIES, "hit_latency_ms": 5,
            "initial_cache": "empty for every configuration", "warmup_excluded": False,
            "repetitions": 1, "method": "deterministic full-trace simulation; no random sampling",
            "custom_policy": "Part 2 rule unchanged; no parameter tuning after experiments",
            "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
            "code_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in code_files},
            "output_sha256": {name + ".csv": hashlib.sha256((args.output_dir / (name + ".csv")).read_bytes()).hexdigest() for name in tables},
        }, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Experiment failed: {error}\n")
    print(f"PASS: {audit['configurations']} configurations; {audit['audited_requests']} audited requests; "
          f"{audit['no_eviction_oracle_runs']} no-eviction oracle checks; 450 reference fields.")
    print(f"Saved {len(tables)} CSV tables to {args.output_dir}")


if __name__ == "__main__":
    main()
