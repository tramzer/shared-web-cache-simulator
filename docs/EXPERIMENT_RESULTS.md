# Cache policy experiments and interpretation

CUSTOM achieved the highest hit ratio and lowest mean response time at every
tested capacity below 10 MiB on these three traces. At 10 MiB, all four policies
produced identical results. Traffic rankings were different: at 5 MiB on the
mixed workload, FIFO fetched fewer bytes than CUSTOM. CUSTOM also increased
response time for two clients relative to LFU despite improving the global
average. These results support the custom policy's latency objective while
showing its traffic and fairness limitations.

This is the detailed experiment record. The single submission ZIP also contains
the four-page `technical_report.pdf` and prerecorded video in `demonstration/`.

## Experimental method

The experiment grid contains four policies (FIFO, LRU, LFU, CUSTOM), three
supplied workloads, and six capacities, for **72 configurations**. Capacities
are 100 KiB, 500 KiB, 1 MiB, 2 MiB, 5 MiB, and 10 MiB: respectively 102,400;
512,000; 1,048,576; 2,097,152; 5,242,880; and 10,485,760 bytes.

Every configuration uses the same supplied resource metadata, 5 ms hit latency,
the supplied origin latency on a miss, an empty initial cache, chronological
request order, and all 3,000 requests. No warm-up requests are removed. Resources
do not expire; oversized requests fetch from the origin without evicting cached
resources. Payload bytes determine capacity for all policies. CUSTOM retains
the exact Part 2 formula and parameters; it was not tuned after these results.

The simulator is deterministic. Each grid configuration is evaluated once;
repeating it would not provide an independent statistical sample. Reported
times are modeled request latencies, not execution time of the Python program.
There are no confidence intervals or claims about unseen workloads. Two
additional instrumented runs reproduce existing grid cases to explain the
1-to-2 MiB capacity effect; they are not counted as new configurations.

`run_experiments.py` produces the measurements and audits. `plot_experiments.py`
reads the saved CSVs and checks their hashes before plotting.
`diagnose_capacity.py` reproduces the two capacity cases with eviction
attribution. Numerical values in this document are rounded only for display.

## Validation and reproducibility

- All 450 supplied standard-policy reference fields match.
- All 72 configurations are present exactly once.
- Every one of the 216,000 processed requests passes cache-state, admission,
  hit/miss, response-time, and byte-capacity checks.
- Global and per-client metrics are independently recalculated from recorded
  events, rather than trusted only because totals look plausible.
- At 10 MiB, a separate first-request/seen-resource oracle confirms all 12 runs.
- All 41 unit tests pass, including tests that deliberately corrupt metrics
  and verify that the experiment audit rejects them.

`manifest.json` records the source/code hashes, configuration, Python version,
and CSV hashes. `validation.json` records the checks and counts. The figure
manifest records the plotting script hash, Matplotlib version, and source CSV
hashes. The targeted capacity diagnostic also reproduces all original global
metrics and records a separate validation result.

## Experiment 1: policy comparison at 5 MiB

| Workload | Policy | Hit ratio (%) | Byte-hit ratio (%) | Mean response (ms) | Evictions |
| --- | --- | ---: | ---: | ---: | ---: |
| Sequential | FIFO | 45.67 | 2.86 | 260.10 | 1,324 |
| Sequential | LRU | 48.17 | 3.02 | 254.39 | 1,251 |
| Sequential | LFU | 65.70 | 3.23 | 223.16 | 724 |
| Sequential | CUSTOM | 80.63 | 3.64 | 196.84 | 275 |
| Repetitive | FIFO | 91.83 | 38.77 | 47.40 | 184 |
| Repetitive | LRU | 92.93 | 39.33 | 44.91 | 151 |
| Repetitive | LFU | 94.00 | 39.42 | 43.35 | 117 |
| Repetitive | CUSTOM | 95.70 | 39.45 | 40.09 | 63 |
| Mixed | FIFO | 69.50 | 5.19 | 191.44 | 672 |
| Mixed | LRU | 68.47 | 5.16 | 193.18 | 699 |
| Mixed | LFU | 78.73 | 5.03 | 184.70 | 389 |
| Mixed | CUSTOM | 83.37 | 5.13 | 172.57 | 247 |

The full precision values and all global metrics, including utilization,
oversized requests, and exact origin bytes, are in
`results/experiments/policy_comparison_5MiB.csv`.

![Policy comparison](../results/experiments/figures/policy_comparison_5MiB.png)

CUSTOM reduces mean latency relative to LFU by **11.80%** on sequential,
**7.53%** on repetitive, and **6.57%** on mixed. The no-cache means are
356.82, 246.20, and 333.04 ms respectively, so even the best cache still leaves
substantial latency on traces with many video requests.

### How workload characteristics affect the results

The repetitive trace places 86.83% of requests in four resources whose combined
size is 2,500,608 bytes. At 5 MiB all four can coexist, and every policy achieves
a hit ratio above 91%. The frequency and recency signals can therefore exploit
the concentrated demand. CUSTOM gains additional hits and removes fewer entries.

The sequential trace's nearly uniform overall popularity does not prevent
caching benefits: it includes many close repeats. At 5 MiB, however, FIFO and
LRU have much lower hit ratios than LFU and CUSTOM. A plausible explanation is
that retaining frequently reused small resources reduces interference from
large admissions. The custom rule explicitly values benefit per byte; its
275 evictions, compared with LRU's 1,251, are consistent with less replacement
activity. These are behavioral interpretations, not a proof that one score
factor alone caused the whole advantage.

The mixed trace has weaker short-gap reuse and heterogeneous client demand.
FIFO slightly beats LRU globally at 5 MiB; recency does not automatically win.
LFU and CUSTOM improve hit ratio and latency, but the traffic ranking differs.

### Hit ratio, traffic, and latency measure different benefits

On mixed at 5 MiB, FIFO serves **2,085 hits totaling 728,892,416 bytes**.
CUSTOM serves **2,501 hits totaling 720,623,616 bytes**. CUSTOM has 416 more
hits, but those hits collectively cover fewer bytes. Consequently, it fetches
**13,318,041,600 origin bytes**, compared with FIFO's **13,309,772,800**:
8,268,800 additional bytes despite its better hit ratio and mean latency.

Thus a higher hit ratio does not always reduce traffic, and minimizing latency
does not necessarily minimize traffic. At fixed demand, byte-hit ratio and
origin traffic are complementary: origin bytes = requested bytes − hit bytes.
This is why they always identify the same best policy here.

## Experiment 2: effect of cache capacity

![Hit ratio by capacity](../results/experiments/figures/capacity_hit_ratio_pct.png)

![Response time by capacity](../results/experiments/figures/capacity_average_response_ms.png)

At each of the 15 workload/capacity combinations below 10 MiB, CUSTOM has the
highest hit ratio, lowest mean latency, and fewest evictions. It has the best
byte-hit ratio in only **six** of those 15 combinations. The remaining traffic
winners vary among FIFO, LRU, and LFU. Full ties and winning values for every
combination are recorded in `policy_winners.csv`.

Increasing capacity generally improves results, but the improvement is not
monotonic in every case. It changes both the room available and which objects
are eligible for mandatory admission.

### Why 2 MiB can be worse than 1 MiB

In the sequential trace, CUSTOM's hit ratio falls from **54.80% to 52.57%**,
and mean latency rises from **267.88 to 273.07 ms**, when capacity increases
from 1 to 2 MiB. Its eviction count rises from 777 to 991. FIFO and LRU also
get worse across this capacity step.

The 1,884,160-byte `lecture07.pdf` is oversized at 1 MiB and leaves the cache
untouched. At 2 MiB it fits individually and must be admitted. The instrumented
CUSTOM run shows its requests cause **791 individual evictions**, while the
resource gets only **8 hits**. The MDN HTTP documentation resource falls from
134 hits to 71 hits; its extra 63 misses add **18,585 ms** of response time.
The eight lecture hits save **4,040 ms**. Other resources also change, giving
the observed net increase of **15,575 ms** across 3,000 requests, or 5.19 ms
per request. Exact per-resource values and eviction attribution are saved in
`sequential_admissions_1to2MiB.csv`.

This illustrates the cost of mandatory large-object admission. Extra space
does not merely preserve the smaller cache's contents; it permits a resource
that can displace many smaller entries. The effect follows the assignment's
rules and was retained in the analysis.

### Why the repetitive trace improves sharply at 5 MiB

The repetitive trace's most popular resource, `lecture08.pdf`, is 2,263,040
bytes. It remains oversized at 2 MiB but fits at 5 MiB. CUSTOM's mean latency
falls from 172.58 to 40.09 ms, and its hit ratio rises from 69.30% to 95.70%.
The other policies also improve substantially because the whole four-resource
hot set fits at 5 MiB. This agrees with the Part 2 capacity hypothesis.

### Why all policies converge at 10 MiB

The 19 non-video resources occupy only 6,390,784 bytes together. At 10 MiB,
they all fit; neither video fits, so video requests leave the cache untouched.
Every non-video resource has one initial miss and then hits. There are no
evictions and no replacement choices to distinguish the policies.

| Workload | All-policy hit ratio (%) | All-policy mean response (ms) | Misses | Evictions |
| --- | ---: | ---: | ---: | ---: |
| Sequential | 89.77 | 166.33 | 288 video requests + 19 first requests = 307 | 0 |
| Repetitive | 97.70 | 34.18 | 50 video requests + 19 first requests = 69 | 0 |
| Mixed | 91.57 | 141.27 | 234 video requests + 19 first requests = 253 | 0 |

This also explains why utilization need not approach 100% for a cache to give
its best achievable results at these capacities. The cache can hold all useful
eligible content while retaining unused space.

### Evictions and utilization are not substitutes for hit or latency metrics

Within each fixed workload/capacity comparison, the highest-hit policy also has
the fewest evictions in this dataset. This is an observation, not an identity.
Across capacities, CUSTOM on repetitive increases hits from 2,073 to 2,079
between 1 and 2 MiB while increasing evictions from 167 to 182. Hits and
evictions can both increase because newly admitted resources change replacement
behavior and a single miss can remove multiple entries.

Utilization likewise measures occupied storage, not value. On mixed at 5 MiB,
LFU occupies 83.96% on average and CUSTOM 78.01%, but CUSTOM has better global
latency and hit ratio. All capacity curves, including utilization and origin
traffic, are available as separate figures.

## Experiment 3: individual clients on mixed at 5 MiB

![Per-client comparison](../results/experiments/figures/mixed_clients_5MiB.png)

| Client | FIFO mean (ms) | LRU mean (ms) | LFU mean (ms) | CUSTOM mean (ms) | CUSTOM versus LFU |
| --- | ---: | ---: | ---: | ---: | --- |
| student-01 | 98.08 | 97.42 | 73.84 | 80.04 | 6.20 ms slower |
| student-02 | 76.02 | 71.67 | 50.60 | 51.61 | 1.00 ms slower |
| student-03 | 307.10 | 311.09 | 316.73 | 290.21 | 26.53 ms faster |
| student-04 | 331.49 | 334.98 | 344.55 | 311.99 | 32.56 ms faster |
| student-05 | 266.72 | 274.35 | 268.61 | 248.91 | 19.70 ms faster |
| student-06 | 174.37 | 181.85 | 182.97 | 161.78 | 21.18 ms faster |

CUSTOM improves every client's mean response relative to FIFO and LRU, but
clients 01 and 02 are respectively **8.40% and 1.99% slower than under LFU**.
The other four clients improve enough to lower the request-weighted global
mean from 184.70 to 172.57 ms. Global performance improvements therefore do
not benefit every client equally, and can make some clients worse off.

Client 02 even has a higher hit ratio under CUSTOM than LFU (93.20% versus
92.45%) while experiencing higher mean latency. Which resources miss matters,
not just how many. Per-client hit bytes, origin bytes, hits, and total latency
are exported so this distinction can be inspected directly.

Clients 03 and 04 still have much higher response times than 01 and 02. Their
large numbers of uncachable video requests, identified before the experiments,
limit the improvements any policy can deliver. CUSTOM has no explicit client
quotas or fairness objective, and the comparison does not establish fairness
from a single global average.

## Oversized demand and custom-policy trade-offs

At 5 MiB, oversized requests account for 94.27% of sequential requested bytes,
59.42% of repetitive bytes, and 92.81% of mixed bytes. A request-hit ratio above
80% can therefore coexist with a byte-hit ratio of only a few percent. Even
10 MiB cannot cache either video. This is a workload/capacity limit shared by
all policies, not an implementation defect.

The custom rule succeeds on its chosen latency objective in this experiment
grid. It combines reuse, miss cost, storage cost, and age without future
knowledge, and avoids many evictions compared with the standard policies.
Its main observed costs are weaker traffic results in some configurations,
slower responses for some clients relative to LFU, and vulnerability to costly
mandatory admissions. Victim selection scans the cached entries, so this
implementation also performs more work per victim than FIFO. Simulated response
latency does not include CPU cost of choosing that victim.

The preliminary concern that size weighting might hurt the popular lecture
did not prevent CUSTOM from winning latency on the repetitive trace. The
measured 1-to-2 MiB regression nevertheless confirms that large resources can
harm smaller-resource reuse. The workload-specific findings should be stated
at their measured scope rather than generalized into a universal best policy.

## Result files and units

All files below are in `results/experiments/` and remain separate inside the
consolidated project archive:

| File | Contents |
| --- | --- |
| `global_results.csv` | 72 rows, all required global metrics |
| `per_client_results.csv` | 432 rows, all six clients in every configuration |
| `per_resource_results.csv` | 1,512 rows, resource-level hits, bytes, and latency |
| `policy_comparison_5MiB.csv` | 12 rows for Experiment 1 |
| `mixed_clients_5MiB.csv` | 24 rows for Experiment 3 |
| `policy_winners.csv` | 18 workload/capacity comparisons, including all ties |
| `custom_vs_standard.csv` | 54 CUSTOM-versus-standard comparisons |
| `mixed_client_changes_5MiB.csv` | 18 per-client CUSTOM-versus-standard comparisons |
| `no_cache_baseline.csv` | Three all-miss baseline calculations |
| `sequential_admissions_1to2MiB.csv` | 42 resource rows for the targeted capacity explanation |
| `manifest.json`, `validation.json` | Main experiment provenance and audit evidence |
| `capacity_diagnostic_validation.json` | Reproduction check for the targeted diagnostic |
| `figures/` | Eight comparative figures, each in PNG and SVG, plus figure provenance |

Sizes and origin traffic are bytes; `*_ms` values are milliseconds;
`*_pct` values are percentages from 0 to 100, except signed percentage changes.
`*_pp` changes are percentage points, not relative percentages. Positive custom
response/traffic reductions mean improvement; negative values mean worse
performance. Winners are determined using unrounded values, with a numerical
tolerance of 1e-12 relative and 1e-10 absolute; ties are separated by semicolons.

The separate technical report and demonstration summarize these findings. This
document preserves the detailed evidence and interpretation for reproducibility.
