"""Reproduce preliminary workload tables and figures, without simulating policies."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

from webcache.io import load_requests, load_resources
from webcache.workloads import CAPACITIES, CAPACITY_LABELS, WORKLOADS, characterize


ROOT = Path(__file__).resolve().parent
COLORS = ("#376997", "#B65D24", "#27816D")


def write_tables(output_dir, tables):
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (output_dir / f"{name}.csv").open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def plot_tables(output_dir, tables):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as error:
        raise ValueError("Install requirements-analysis.txt for plots, or use --no-plots") from error
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "savefig.dpi": 180})
    figure_dir = output_dir / "figures"
    figure_dir.mkdir(exist_ok=True)

    def save(fig, name):
        fig.savefig(figure_dir / f"{name}.png", bbox_inches="tight")
        fig.savefig(figure_dir / f"{name}.svg", bbox_inches="tight")
        plt.close(fig)

    summaries = tables["summary"]
    at_5mib = [row for row in tables["oversized_by_capacity"] if row["capacity_bytes"] == 5242880]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    panels = [
        ([row["requested_bytes"] / 1024**3 for row in summaries], "Requested data", "GiB", False),
        ([row["top_five_share_pct"] for row in summaries], "Requests for the five most popular resources", "Share of all requests (%)", True),
        ([row["oversized_request_share_pct"] for row in at_5mib], "Requests that cannot fit in 5 MiB", "Share of all requests (%)", False),
        ([row["oversized_byte_share_pct"] for row in at_5mib], "Requested bytes that cannot fit in 5 MiB", "Share of all requested bytes (%)", True),
    ]
    for ax, (values, title, ylabel, full_percent) in zip(axes.flat, panels):
        bars = ax.bar([w.title() for w in WORKLOADS], values, color=COLORS, width=0.55)
        ax.bar_label(bars, labels=[f"{value:.2f}" for value in values], padding=4)
        ax.set(title=title, ylabel=ylabel, ylim=(0, 110 if full_percent else max(max(values) * 1.25, 1)))
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.18)
    fig.suptitle("Workload characteristics before caching", fontsize=16, weight="bold")
    save(fig, "workload_overview")

    urls = sorted({row["resource_url"] for row in tables["resource_distribution"]})
    labels = [f"{urlsplit(url).hostname.split('.')[0]}: {urlsplit(url).path}" for url in urls]
    fig, ax = plt.subplots(figsize=(14, 11), layout="constrained")
    for index, (workload, color) in enumerate(zip(WORKLOADS, COLORS)):
        rows = {row["resource_url"]: row for row in tables["resource_distribution"] if row["workload"] == workload}
        ax.barh([position + (index - 1) * 0.25 for position in range(len(urls))],
                [rows[url]["request_share_pct"] for url in urls], height=0.23,
                label=workload.title(), color=color)
    ax.set_yticks(range(len(urls)), labels)
    ax.invert_yaxis()
    ax.set(xlabel="Share of workload requests (%)", title="Request distribution across all 21 resources")
    ax.set_axisbelow(True)
    ax.grid(axis="x", alpha=0.18)
    ax.legend(loc="lower right")
    save(fig, "resource_distribution")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), layout="constrained")
    for workload, color in zip(WORKLOADS, COLORS):
        rows = [row for row in tables["oversized_by_capacity"] if row["workload"] == workload]
        for ax, field in zip(axes, ("oversized_request_share_pct", "oversized_byte_share_pct")):
            ax.plot(CAPACITIES, [row[field] for row in rows], marker="o", label=workload.title(), color=color)
    for ax, title, ylabel in zip(axes,
            ("Requests too large to cache", "Bytes in requests too large to cache"),
            ("Share of requests (%)", "Share of requested bytes (%)")):
        ax.set(xscale="log", ylim=(0, 105), title=title, ylabel=ylabel, xlabel="Cache capacity (log scale)")
        ax.set_xticks(CAPACITIES, CAPACITY_LABELS, rotation=25)
        ax.minorticks_off()
        ax.grid(alpha=0.18)
    axes[0].legend()
    save(fig, "oversized_by_capacity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results" / "workloads")
    parser.add_argument("--no-plots", action="store_true", help="write CSV tables with only the Python standard library")
    args = parser.parse_args()
    try:
        resources = load_resources(args.data_dir / "resources.csv")
        tables = {}
        sources = [args.data_dir / "resources.csv"]
        for workload in WORKLOADS:
            path = args.data_dir / f"requests_{workload}.csv"
            sources.append(path)
            requests = load_requests(path, resources)
            for name, rows in characterize(resources, requests).items():
                tables.setdefault(name, []).extend({"workload": workload, **row} for row in rows)
        write_tables(args.output_dir, tables)
        (args.output_dir / "provenance.json").write_text(json.dumps({
            "analysis": "Input characterization only; no policy experiments",
            "source_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
            "capacities_bytes": CAPACITIES,
            "top_five_tie_break": "URL ascending",
            "reuse_gap": "Difference between successive request positions of the same URL",
            "upper_bounds": "Exclude oversized requests only; ignore compulsory misses and competition",
        }, indent=2) + "\n", encoding="utf-8")
        if not args.no_plots:
            plot_tables(args.output_dir, tables)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Analysis failed: {error}\n")
    for row in tables["summary"]:
        print(f"{row['workload']}: {row['requests']} requests; {row['distinct_resources']} resources; "
              f"{row['distinct_clients']} clients; {row['requested_bytes']} requested bytes")
    print(f"Saved workload analysis to {args.output_dir}")


if __name__ == "__main__":
    main()
