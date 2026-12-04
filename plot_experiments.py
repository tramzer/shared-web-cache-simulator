"""Plot verified experiment CSVs; does not rerun or modify simulation results."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from webcache.cache import POLICIES
from webcache.workloads import CAPACITIES, CAPACITY_LABELS, WORKLOADS


ROOT = Path(__file__).resolve().parent
COLORS = ("#376997", "#B65D24", "#27816D", "#8755A3")
MARKERS = ("o", "s", "^", "D")
STYLES = ("-", "--", "-.", ":")
TEXT_FIELDS = {"workload", "policy", "client_id"}


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as source:
        return [{field: value if field in TEXT_FIELDS else float(value)
                 for field, value in row.items()} for row in csv.DictReader(source)]


def plot_results(input_dir, output_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    manifest = json.loads((input_dir / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["output_sha256"].items():
        if hashlib.sha256((input_dir / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"{name} changed after validation; rerun run_experiments.py")
    rows = read_rows(input_dir / "global_results.csv")
    clients = read_rows(input_dir / "mixed_clients_5MiB.csv")
    index = {(r["workload"], r["capacity_bytes"], r["policy"]): r for r in rows}
    output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.titleweight": "bold", "axes.spines.top": False,
                         "axes.spines.right": False, "savefig.dpi": 180})
    saved = []

    def save(fig, name):
        for extension in ("png", "svg"):
            target = output_dir / f"{name}.{extension}"
            fig.savefig(target, bbox_inches="tight")
            saved.append(target)
        plt.close(fig)

    metrics = [
        ("hit_ratio_pct", "Cache-hit ratio", "Requests served from cache (%)", 1),
        ("byte_hit_ratio_pct", "Byte-hit ratio", "Requested bytes served from cache (%)", 1),
        ("average_response_ms", "Average response time", "Response time (ms; lower is better)", 1),
        ("origin_bytes", "Origin-server traffic", "GiB retrieved (lower is better)", 1 / 1024**3),
        ("evictions", "Cache evictions", "Resources evicted", 1),
        ("average_cache_utilization_pct", "Average cache utilization", "Capacity occupied after requests (%)", 1),
    ]
    fig, axes = plt.subplots(3, 2, figsize=(12, 11), layout="constrained")
    for ax, (metric, title, ylabel, scale) in zip(axes.flat, metrics):
        for p, (policy, color) in enumerate(zip(POLICIES, COLORS)):
            values = [index[(workload, 5242880, policy)][metric] * scale for workload in WORKLOADS]
            ax.bar([w + (p - 1.5) * 0.19 for w in range(3)], values,
                   width=0.18, color=color, label=policy)
        ax.set_xticks(range(3), [w.title() for w in WORKLOADS])
        ax.set(title=title, ylabel=ylabel, ylim=(0, None))
        if metric in ("hit_ratio_pct", "average_cache_utilization_pct"):
            ax.set_ylim(0, 105)
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.18)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncol=4, frameon=False)
    fig.suptitle("Policy comparison at 5 MiB", fontsize=17, weight="bold")
    save(fig, "policy_comparison_5MiB")

    for metric, title, ylabel, scale in metrics:
        fig, axes = plt.subplots(1, 3, figsize=(14, 4.7), layout="constrained")
        for ax, workload in zip(axes, WORKLOADS):
            for policy, color, marker, style in zip(POLICIES, COLORS, MARKERS, STYLES):
                values = [index[(workload, capacity, policy)][metric] * scale for capacity in CAPACITIES]
                ax.plot(CAPACITIES, values, label=policy, color=color, marker=marker,
                        linestyle=style, linewidth=1.7, markersize=5)
            ax.set(xscale="log", title=workload.title(), xlabel="Cache capacity (log scale)", ylabel=ylabel, ylim=(0, None))
            ax.set_xticks(CAPACITIES, CAPACITY_LABELS, rotation=30)
            ax.minorticks_off()
            if metric in ("hit_ratio_pct", "average_cache_utilization_pct"):
                ax.set_ylim(0, 105)
            elif metric == "origin_bytes":
                largest = max(index[(workload, capacity, policy)][metric] * scale
                              for capacity in CAPACITIES for policy in POLICIES)
                ax.set_ylim(0, max(1, largest * 1.1))
            ax.grid(alpha=0.18)
        fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncol=4, frameon=False)
        fig.suptitle(title + " versus cache capacity", fontsize=16, weight="bold")
        save(fig, "capacity_" + metric)

    client_ids = sorted({row["client_id"] for row in clients})
    client_index = {(row["client_id"], row["policy"]): row for row in clients}
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    for ax, metric, title, ylabel in zip(axes,
            ("hit_ratio_pct", "average_response_ms"), ("Cache-hit ratio", "Average response time"),
            ("Requests served from cache (%)", "Response time (ms; lower is better)")):
        for p, (policy, color) in enumerate(zip(POLICIES, COLORS)):
            values = [client_index[(client, policy)][metric] for client in client_ids]
            ax.bar([c + (p - 1.5) * 0.19 for c in range(len(client_ids))], values,
                   width=0.18, label=policy, color=color)
        ax.set_xticks(range(len(client_ids)), [client.replace("student-", "") for client in client_ids])
        ax.set(title=title, ylabel=ylabel, xlabel="Client (student ID suffix)", ylim=(0, None))
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.18)
    axes[0].set_ylim(0, 105)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncol=4, frameon=False)
    fig.suptitle("Individual clients: mixed workload, 5 MiB", fontsize=16, weight="bold")
    save(fig, "mixed_clients_5MiB")
    (output_dir / "figure_manifest.json").write_text(json.dumps({
        "matplotlib_version": matplotlib.__version__,
        "plot_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_csv_sha256": manifest["output_sha256"],
        "figures": [path.name for path in saved],
        "axis_note": "Capacity is logarithmic. Percentage units are 0..100. Each panel starts at zero; some maxima vary.",
    }, indent=2) + "\n", encoding="utf-8")
    return len(saved) // 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "results" / "experiments")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    output_dir = args.output_dir or args.input_dir / "figures"
    try:
        count = plot_results(args.input_dir, output_dir)
    except ImportError:
        parser.exit(1, "Install requirements-analysis.txt before plotting.\n")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Plotting failed: {error}\n")
    print(f"Saved {count} figures in PNG and SVG to {output_dir}")


if __name__ == "__main__":
    main()
