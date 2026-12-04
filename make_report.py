"""Build the four-page technical report and compact figures from verified CSVs."""

import argparse
import csv
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from pypdf import PdfReader

from webcache.cache import POLICIES
from webcache.workloads import CAPACITIES, WORKLOADS


ROOT = Path(__file__).resolve().parent
PALETTE = ("#376997", "#B65D24", "#27816D", "#8755A3")


def f2(value):
    return str(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def load_data():
    directory = ROOT / "results" / "experiments"
    manifest = json.loads((directory / "manifest.json").read_text())
    for name, expected in manifest["output_sha256"].items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unverified result file: {name}")
    results = read_csv(directory / "global_results.csv")
    index = {(r["workload"], int(r["capacity_bytes"]), r["policy"]): r for r in results}
    clients = read_csv(directory / "mixed_clients_5MiB.csv")
    return index, clients


def figures(index, clients, asset_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                         "axes.spines.top": False, "axes.spines.right": False})
    asset_dir.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(7.15, 2.25), layout="constrained")
    for i, (policy, color) in enumerate(zip(POLICIES, PALETTE)):
        ax.bar([j + (i - 1.5) * .19 for j in range(3)],
               [float(index[w, 5242880, policy]["average_response_ms"]) for w in WORKLOADS],
               width=.18, label=policy, color=color)
    ax.set_xticks(range(3), [w.title() for w in WORKLOADS])
    ax.set_ylabel("Mean response time (ms)")
    ax.grid(axis="y", alpha=.18); ax.set_axisbelow(True)
    fig.legend(*ax.get_legend_handles_labels(), loc="outside lower center", ncol=4, frameon=False)
    fig.savefig(asset_dir / "latency_5MiB.png", dpi=240)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(7.15, 2.65), sharey=True, layout="constrained")
    for ax, workload in zip(axes, WORKLOADS):
        for policy, color, marker, style in zip(POLICIES, PALETTE, ("o", "s", "^", "D"), ("-", "--", "-.", ":")):
            ax.plot(CAPACITIES, [float(index[workload, c, policy]["hit_ratio_pct"]) for c in CAPACITIES],
                    color=color, marker=marker, markersize=3, linewidth=1.2, linestyle=style, label=policy)
        ax.set(xscale="log", ylim=(0, 105), title=workload.title())
        ax.set_xticks(CAPACITIES, ("100\nKiB", "500\nKiB", "1\nMiB", "2\nMiB", "5\nMiB", "10\nMiB"), fontsize=7)
        ax.minorticks_off(); ax.grid(alpha=.18)
    axes[0].set_ylabel("Cache-hit ratio (%)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncol=4, frameon=False)
    fig.savefig(asset_dir / "capacity_hits.png", dpi=240)
    plt.close(fig)

    ids = sorted({r["client_id"] for r in clients})
    ci = {(r["client_id"], r["policy"]): r for r in clients}
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 2.65), layout="constrained")
    for ax, field, label in zip(axes, ("hit_ratio_pct", "average_response_ms"), ("Cache-hit ratio (%)", "Mean response time (ms)")):
        for i, (policy, color) in enumerate(zip(POLICIES, PALETTE)):
            ax.bar([j + (i - 1.5) * .19 for j in range(6)], [float(ci[c, policy][field]) for c in ids],
                   width=.18, color=color, label=policy)
        ax.set_xticks(range(6), [c[-2:] for c in ids])
        ax.set(xlabel="Client (student ID suffix)", ylabel=label)
        ax.grid(axis="y", alpha=.18); ax.set_axisbelow(True)
    axes[0].set_ylim(0, 105)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncol=4, frameon=False)
    fig.savefig(asset_dir / "clients_5MiB.png", dpi=240)
    plt.close(fig)


def build_report(output, assets):
    index, clients = load_data()
    figures(index, clients, assets)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("Body", fontName="Helvetica", fontSize=10, leading=13.2, spaceAfter=6))
    styles.add(ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=12.6, leading=16, textColor=colors.HexColor("#17354C"), spaceBefore=8, spaceAfter=6))
    styles.add(ParagraphStyle("Caption", fontName="Helvetica", fontSize=8, leading=10.2, textColor=colors.HexColor("#475569"), spaceAfter=7))
    styles.add(ParagraphStyle("Cell", fontName="Helvetica", fontSize=8.4, leading=10.2))
    styles.add(ParagraphStyle("Formula", fontName="Courier", fontSize=9, leading=12, backColor=colors.HexColor("#F1F5F9"), borderPadding=8, spaceBefore=6, spaceAfter=10))
    story = []
    def para(text): story.append(Paragraph(text, styles["Body"]))
    def heading(text): story.append(Paragraph(text, styles["Section"]))
    def caption(text): story.append(Paragraph(text, styles["Caption"]))
    def picture(name, height): story.append(Image(str(assets / name), width=511, height=height))
    def table(rows, widths):
        cells = [[Paragraph(str(value), styles["Cell"]) for value in row] for row in rows]
        t = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2EAF0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F8FA")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 0), (-1, 0), .5, colors.HexColor("#A0B2C0")),
        ]))
        story.extend([t, Spacer(1, 7)])

    story.append(Paragraph("Shared Web Cache Simulator", ParagraphStyle("ReportTitle", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=colors.HexColor("#17354C"), spaceAfter=5)))
    caption("Implementation and Experimentation | Technical report")
    para("<b>Abstract.</b> A trace-driven Python simulator compares FIFO, LRU, LFU, and a custom latency-benefit policy on three shared-cache workloads and six capacities. Across the 15 workload/capacity combinations below 10 MiB, CUSTOM has the highest hit ratio and lowest modeled mean response time; all policies tie at 10 MiB. Traffic and client outcomes differ: FIFO retrieves fewer bytes on mixed at 5 MiB, and two clients are slower under CUSTOM than LFU. The findings show why popularity, object size, and the chosen performance metric must be considered together.")
    heading("1. Simulator design and correctness")
    para("The simulator reads resource metadata and chronological GET requests from CSV [1, 2]. Each exact scheme://host/path identifies one resource in a cache shared by all clients. An insertion-ordered dictionary stores size, origin latency, insertion index, last-access index, and frequency; a byte counter tracks storage. Request indices provide deterministic recency even when timestamps are equal.")
    para("FIFO removes the oldest insertion; hits leave its order unchanged. LRU removes the oldest last access. LFU removes the lowest access count, breaking ties by LRU. Counts start at one, increase on hits, and reset on reinsertion. A fitting miss evicts as many resources as necessary before admission. An oversized resource always misses and never disturbs existing contents. Lookup is O(1) on average; FIFO victim selection is O(1), while LRU, LFU, and CUSTOM scan k cached entries in O(k) per victim.")
    para("Reference validation at 100 KiB and 5 ms reproduces all 450 supplied per-request fields [3]. FIFO, LRU, and LFU respectively yield 3, 3, and 4 hits, and mean latencies of 95.33, 92.33, and 84.33 ms. All 41 tests pass. Experiment audits check 216,000 request states and independently reconstruct metrics; a first-request oracle verifies all 12 runs where every cacheable resource fits.")
    heading("2. Custom policy and objective")
    para("CUSTOM targets <b>lower global mean response time</b>. On a miss requiring space, it evicts the entry with the lowest score, breaking score ties by LRU:")
    story.append(Paragraph("score = f * max(L - h, 0) / (max(s, 1) * max(t - a, 1))", styles["Formula"]))
    para("Here f is accesses since insertion, L is origin latency in ms, h is hit latency, s is resource size in bytes, t is the current request index, and a is the last-access index. Frequency rewards reuse; L - h measures latency saved; dividing by size values storage efficiency; dividing by age reduces priority as an entry goes unused. For example, f = 4, L = 105, h = 5, s = 1,024, and age = 2 give score 0.1953. This is a ranking heuristic, not an estimated probability or an optimality guarantee.")
    para("Every fitting resource is admitted. Counters reset on reinsertion; all requests advance age. A zero-byte resource uses a one-byte scoring denominator but consumes zero storage. Nonpositive latency savings give score zero. There are no tuned weights, client quotas, future requests, or offline popularity counts in the policy. Its rule was fixed before the full experiments. Size preference can disadvantage large objects; mandatory admission can still displace valuable small ones; accumulated frequency is not explicitly decayed.")

    story.append(PageBreak())
    heading("3. Workloads and experimental method")
    para("Each supplied workload has 3,000 requests, 21 distinct resources, and six clients [2]. Preliminary characterization preceded policy experiments. The table summarizes requested volume (including repeats), concentration, and requests too large for 5 MiB. Full distributions, top-five URLs, per-client counts, and oversized counts at all six capacities are supplied as CSVs.")
    table([
        ["Workload", "Requested bytes", "Top-five share", "Oversized at 5 MiB"],
        ["Sequential", "15,836,925,952", "24.60%", "288 (9.60%)"],
        ["Repetitive", "4,380,107,776", "87.97%", "50 (1.67%)"],
        ["Mixed", "14,038,665,216", "30.10%", "234 (7.80%)"],
    ], [94, 145, 117, 155])
    para("The repetitive trace concentrates 86.83% of requests in four resources totaling 2,500,608 bytes. Sequential has nearly uniform popularity but substantial short-gap reuse: 50.52% of repeat gaps are at most five requests, compared with 61.40% for repetitive and 28.26% for mixed. This suggested benefits from recency and frequency, with possible costs from large-object admission. Uniform overall popularity does not mean there is no temporal locality.")
    para("The grid is four policies x three workloads x six capacities = <b>72 configurations</b>. Capacities are 100 KiB, 500 KiB, 1, 2, 5, and 10 MiB (102,400; 512,000; 1,048,576; 2,097,152; 5,242,880; 10,485,760 bytes). All runs start empty, process the complete trace, use the same metadata, ignore expiration, and use 5 ms on hits or the supplied origin latency on misses. No warm-up is excluded. Runs are deterministic; these are modeled latencies, not Python execution times or independent statistical samples.")
    para("Metrics are request hits / requests; hit bytes / requested bytes; mean response time; origin bytes on misses; individual resource evictions; oversized request count; and mean occupied bytes after each request / capacity. Ratios are reported as percentages. Client metrics use each client's own requests, while global ratios use global totals rather than unweighted client averages.")
    heading("4. Experiment 1: replacement policies at 5 MiB")
    picture("latency_5MiB.png", 161)
    caption("Figure 1. Mean response time at 5 MiB; lower is better. All policies use identical input and timing assumptions.")
    table([["Workload", "FIFO (ms)", "LRU (ms)", "LFU (ms)", "CUSTOM (ms)"]] +
          [[w.title()] + [f2(index[w, 5242880, p]["average_response_ms"]) for p in POLICIES] for w in WORKLOADS], [111, 100, 100, 100, 100])
    para("CUSTOM reduces latency relative to LFU by 11.80%, 7.53%, and 6.57% on sequential, repetitive, and mixed. At 5 MiB its hit ratios are 80.63%, 95.70%, and 83.37%. Repetitive's fitting hot set gives every policy over 91% hits. Sequential's large gap between LRU and CUSTOM is consistent with protecting useful small resources: CUSTOM makes 275 evictions versus LRU's 1,251. Mixed even gives FIFO slightly lower latency than LRU, so recency alone does not ensure the best outcome.")

    story.append(PageBreak())
    heading("5. Experiment 2: capacity, traffic, and resource size")
    picture("capacity_hits.png", 189)
    caption("Figure 2. Hit ratio versus capacity for all policies and workloads. Horizontal spacing is logarithmic; KiB and MiB are binary units.")
    para("CUSTOM has the best hit ratio, mean latency, and eviction count in all 15 workload/capacity comparisons below 10 MiB. It has the best byte-hit ratio in only six of them. The traffic winner varies among policies because an extra hit can save very few bytes, and origin latency is not proportional to object size.")
    para("<b>More hits need not mean less traffic.</b> On mixed at 5 MiB, FIFO serves 2,085 hits covering 728,892,416 bytes; CUSTOM serves 2,501 hits covering only 720,623,616 bytes. CUSTOM therefore retrieves 13,318,041,600 origin bytes, 8,268,800 more than FIFO, despite better latency. Byte-hit ratios are 5.13% and 5.19% respectively. At fixed demand, origin bytes equal requested bytes minus hit bytes, so byte-hit ratio and traffic give complementary rankings.")
    para("<b>A larger cache can admit a harmful object.</b> From 1 to 2 MiB on sequential, CUSTOM's hit ratio falls from 54.80% to 52.57%, latency rises from 267.88 to 273.07 ms, and evictions rise from 777 to 991. The 1,884,160-byte lecture07.pdf changes from oversized bypass to mandatory admission. Instrumented reruns reproduce the results and show its requests cause 791 individual evictions for only eight hits. MDN HTTP documentation hits fall from 134 to 71, adding 18,585 ms; the lecture hits save 4,040 ms. Across all resources, total latency increases by 15,575 ms. FIFO and LRU also worsen across this step.")
    para("<b>A large popular resource can also be worth admitting.</b> Repetitive's 2,263,040-byte lecture08.pdf does not fit at 2 MiB but does at 5 MiB. The whole four-resource hot set then fits, and CUSTOM's mean latency falls from 172.58 to 40.09 ms. Thus resource size interacts with popularity, admission, and the available capacity; the same size preference is not universally beneficial.")
    para("<b>At 10 MiB the policies converge.</b> All 19 non-video resources occupy 6,390,784 bytes together, so only first accesses miss and no eviction occurs. Both videos remain oversized. This yields the following independently checked results:")
    table([
        ["Workload", "Hit ratio", "Mean response", "Misses / evictions"],
        ["Sequential", "89.77%", "166.33 ms", "307 / 0"],
        ["Repetitive", "97.70%", "34.18 ms", "69 / 0"],
        ["Mixed", "91.57%", "141.27 ms", "253 / 0"],
    ], [115, 110, 125, 161])
    para("The two videos exceed every tested capacity and account for 94.27%, 59.42%, and 92.81% of requested bytes at 5 MiB on sequential, repetitive, and mixed. These unavoidable misses explain low byte-hit ratios despite high request-hit ratios. More occupied storage is not automatically better: mixed at 5 MiB uses 83.96% under LFU and 78.01% under CUSTOM, yet CUSTOM has better latency. Across repetitive's 1-to-2 MiB step, CUSTOM's hits and evictions both rise, so the metrics are not interchangeable.")

    story.append(PageBreak())
    heading("6. Experiment 3: individual clients at 5 MiB")
    picture("clients_5MiB.png", 189)
    caption("Figure 3. Mixed-workload client performance. The same shared cache can distribute its benefits unevenly; lower latency is better.")
    ci = {(r["client_id"], r["policy"]): r for r in clients}
    table([["Client", "LFU mean (ms)", "CUSTOM mean (ms)", "CUSTOM latency change"]] + [
        [client, f2(ci[client, "LFU"]["average_response_ms"]),
         f2(ci[client, "CUSTOM"]["average_response_ms"]),
         f"{abs(float(ci[client, 'CUSTOM']['average_response_ms']) - float(ci[client, 'LFU']['average_response_ms'])):.2f} ms " +
         ("slower" if float(ci[client, 'CUSTOM']['average_response_ms']) > float(ci[client, 'LFU']['average_response_ms']) else "faster")]
        for client in sorted({r["client_id"] for r in clients})], [90, 120, 135, 166])
    para("CUSTOM improves every client's mean latency relative to FIFO and LRU, but clients 01 and 02 are 8.40% and 1.99% slower than under LFU. Gains for the other four clients lower the global mean from 184.70 to 172.57 ms. Global improvements therefore do not benefit all clients equally and can make some worse off. Client 02 even gains hit ratio (92.45% to 93.20%) while becoming slower: which resource misses matters as much as the count. Clients 03 and 04 retain high latency because their many oversized video requests cannot benefit from caching.")
    heading("7. Conclusions and limitations")
    para("<b>Best policy and metric:</b> CUSTOM wins modeled latency and hit ratio below 10 MiB on these traces, but not traffic in every case. <b>Workload sensitivity:</b> the fitting repetitive hot set helps all policies, while size competition and weaker locality make the other traces harder. <b>Capacity:</b> larger caches usually help, with admission-induced regressions and full convergence at 10 MiB. <b>Fairness:</b> global gains coexist with two client regressions relative to LFU. <b>Custom trade-offs:</b> latency efficiency costs traffic or client benefit in some cases, and cannot prevent expensive mandatory admissions.")
    para("The heuristic has no fairness or optimality guarantee, may retain large historical frequency, and can disadvantage large objects. Its O(k) victim scan also costs more CPU than FIFO; that CPU overhead is excluded from simulated response time. Results cover three deterministic traces and six capacities, not unseen traffic or a real concurrent proxy. An admission rule or explicit client fairness objective would be useful future comparisons, rather than changes to the evaluated policy.")
    heading("Sources and reproducibility")
    caption("[1] Supplied project brief and resources.csv. [2] Supplied requests_sequential.csv, requests_repetitive.csv, and requests_mixed.csv. [3] Supplied requests_reference.csv, expected_fifo.csv, expected_lru.csv, expected_lfu.csv, and reference_trace_answer_key.md. [4] Generated results/experiments/global_results.csv, per_client_results.csv, per_resource_results.csv, and sequential_admissions_1to2MiB.csv; source and output hashes are recorded in manifest.json.")
    caption("Reproduce: python3 -m unittest discover -s tests -v; python3 validate_reference.py; python3 run_experiments.py; python3 diagnose_capacity.py. Install requirements-analysis.txt, then run plot_experiments.py for all eight comparative figures. Complete CSVs, scripts, characterization, tests, and documentation accompany the separate report and demonstration.")

    output.parent.mkdir(parents=True, exist_ok=True)
    def footer(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(42, 22, "Shared Web Cache Simulator | Technical report")
        canvas.drawRightString(A4[0] - 42, 22, str(doc.page))
    doc = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=42, rightMargin=42,
                            topMargin=36, bottomMargin=36, title="Shared Web Cache Simulator: Implementation and Experimentation",
                            author="Shared Web Cache Simulator project")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    count = len(PdfReader(str(output)).pages)
    if count != 4:
        raise ValueError(f"Report must be 4 pages, got {count}; inspect and adjust layout")
    print(f"Created four-page report: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--assets-dir", type=Path, required=True)
    args = parser.parse_args()
    build_report(args.output.resolve(), args.assets_dir.resolve())
