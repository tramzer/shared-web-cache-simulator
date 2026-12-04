# Shared Web Cache Simulator

## Current stage: All four parts complete

This project simulates several clients using one shared HTTP cache. It reads the
provided CSV files and makes no network connections. The simulator implements
FIFO, LRU, LFU, CUSTOM, all required performance measurements, and reference
validation. Workload characterization, the custom-policy design, and all 72
performance experiment configurations are complete.

Submit **one archive, `complete_submission.zip`**. It extracts directly to this
project, including all source, the `Makefile`, README, dedicated
[HOWTO](HOWTO.md), input data, experimental CSVs and graphs, and the four-page
`technical_report.pdf`. The previously requested 5-minute-46-second demonstration
with synthetic narration and English captions is included in `demonstration/`.
See [the submission checklist](SUBMISSION_CHECKLIST.md) for the requirement map.

## Requirements

Python 3.9 or newer. The simulator, tests, and CSV-only analysis use only the
standard library and have been verified with Python 3.9.6. Plot generation uses
Matplotlib 3.9.4, declared in `requirements-analysis.txt`.

Open a terminal in this project directory before running the commands below.
No native compilation or package installation is needed for the simulator.
`make build` checks Python and compiles the source to bytecode; `make run` executes
CUSTOM on mixed at 5 MiB. The [HOWTO](HOWTO.md) includes complete input schemas,
command-line parameters, and equivalent commands when Make is unavailable.

## Run the simulator

Example: simulate LFU on the reference trace with a 100 KiB cache:

```sh
python3 -m webcache \
  --resources data/resources.csv \
  --trace data/requests_reference.csv \
  --policy LFU \
  --capacity-bytes 102400 \
  --hit-latency-ms 5 \
  --summary-json results/lfu_reference.json \
  --steps-csv results/lfu_reference_steps.csv
```

The terminal prints JSON containing global and per-client metrics. The optional
`--summary-json` and `--steps-csv` arguments save those results and a detailed
request log. The simulator creates output directories when needed. Reusing an
output filename replaces that output, so use a different name to keep earlier runs.

`--policy` accepts FIFO, LRU, LFU, or CUSTOM (case insensitive). `--capacity-bytes` is a
positive integer in bytes. Cache-hit latency defaults to 5 ms. Help is available
with `python3 -m webcache --help`.

The input trace and resource metadata can be changed through the command-line
arguments. Use the same supplied `resources.csv` for every assignment experiment.

## Verify the implementation

Run the tests and reproduce the saved reference results:

```sh
python3 -m unittest discover -s tests -v
python3 validate_reference.py
```

The validator compares **all 10 fields of all 15 requests for each of the three
policies** against the supplied expected CSVs: 450 field comparisons. It checks
hit/miss decisions, eviction order, insertion-order cache contents, occupied
space, response time, cumulative origin traffic, and cumulative hits. A mismatch
produces an error and a nonzero exit status.

The tests additionally check hand-calculated aggregate and per-client metrics,
LFU tie-breaking and counter resets, equal timestamps, multiple evictions,
oversized requests, exact fits, empty traces, zero-byte resources, configurable
hit latency, independent runs, and malformed inputs.

Final observed result: **41 tests passed; every standard-policy reference
field matched.** Tests cover custom-policy scoring, workload analysis, complete
experiment grids, and audit rejection of deliberately corrupted metrics.
The reference validator intentionally checks the three standard policies only;
no instructor reference output exists for CUSTOM.

## Reproduce Part 2

Generate the five workload CSV tables using the standard library:

```sh
python3 analyze_workloads.py --no-plots
```

To regenerate the three figures as both PNG and SVG, install the plotting
dependency into a virtual environment and run the same script with plotting:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
.venv/bin/python analyze_workloads.py
```

The output directory is `results/workloads/`. It contains `summary.csv`,
`resource_distribution.csv`, `top_five.csv`, `oversized_by_capacity.csv`,
`clients.csv`, source hashes in `provenance.json`, and a `figures/` directory.
No caching-policy experiments are performed by this script.

Read [the workload analysis](docs/WORKLOAD_ANALYSIS.md) for the measured
characteristics and hypotheses, and [the custom policy design](docs/CUSTOM_POLICY.md)
for its objective, formula, worked example, implementation, and trade-offs.

To try CUSTOM on the small reference trace, replace `--policy LFU` with
`--policy CUSTOM` in the simulator command. The illustrative output in
`results/custom_validation/` checks that the CLI and exports work; it is not
an instructor-validated custom reference or a full performance comparison.

### Reference results

Configuration: 102,400 bytes, 5 ms cache hits, empty initial cache, 15 requests.

| Policy | Hits | Hit ratio | Byte-hit ratio | Origin traffic (bytes) | Average response (ms) | Evictions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FIFO | 3 | 20.00% | 17.60% | 421,888 | 95.33 | 10 |
| LRU | 3 | 20.00% | 21.20% | 403,456 | 92.33 | 10 |
| LFU | 4 | 26.67% | 27.60% | 370,688 | 84.33 | 8 |

These are implementation checks on the small reference trace, not conclusions
about which policy is best on the three experimental workloads.

Generated files in `results/reference/`:

- `actual_fifo.csv`, `actual_lru.csv`, `actual_lfu.csv`: request-by-request outputs,
  using the instructor's A–E labels and column format.
- `summary.csv`: global metrics for each policy.
- `per_client.csv`: each client's request counts, hit and byte-hit ratios,
  response times, and origin traffic.
- `validation.json`: the reference comparison result and number of checks.

## Reproduce Part 3

Run the full experiment grid and the targeted capacity diagnostic:

```sh
python3 run_experiments.py
python3 diagnose_capacity.py
```

These commands use the standard library. The experiment runner checks all 450
reference fields, all 72 configurations, and 216,000 request states. It writes
nine principal CSV tables plus provenance and validation JSON to
`results/experiments/`. The diagnostic adds a tenth CSV and its validation file.

Generate the eight comparative figures, each in PNG and SVG, using the plotting
environment from Part 2:

```sh
.venv/bin/python plot_experiments.py
```

The plotting script checks the saved CSV hashes before drawing. It writes to
`results/experiments/figures/`. Run `--help` on the experiment and plotting
scripts for alternate data/output directories. The targeted diagnostic uses
the supplied project data and default results directory.

Read [the experiment findings](docs/EXPERIMENT_RESULTS.md) for all three
experiments, client trade-offs, oversized effects, and the explanation of the
non-monotonic 1-to-2 MiB result. The core submission data are
`global_results.csv` (72 configurations) and `per_client_results.csv` (432 rows).
These plain CSV files are included directly in the submission's project tree.

## Reproduce the report and demonstration

The final PDF is `technical_report.pdf`; the MP4 is in `demonstration/` inside
the same submission archive as the source.
Regeneration is optional; running the simulator does not require these tools.
The publication scripts were verified with Python 3.12 and the versions in
`requirements-publication.txt`:

```sh
python3.12 -m venv .publication-venv
.publication-venv/bin/python -m pip install -r requirements-publication.txt
.publication-venv/bin/python make_report.py \
  --output publication/technical_report.pdf \
  --assets-dir publication/assets
```

The report script verifies the experiment CSV hashes, creates three compact
comparative figures, and writes a four-page PDF. The report addresses all five
questions listed in the assignment, including metric and client trade-offs.

The demonstration builder additionally requires **macOS**, the `Samantha` voice
provided by `say`, the system Arial and Menlo fonts, and `ffmpeg` / `ffprobe` on
PATH. It was verified with FFmpeg 9.1. After creating the report assets, run:

```sh
.publication-venv/bin/python make_demo.py \
  --output publication/demonstration.mp4 \
  --work-dir publication/build \
  --assets-dir publication/assets
```

The builder captures real test, reference-validator, simulator, and experiment
output; checks that all nine main experiment CSVs reproduce exactly; and combines
those excerpts and result graphs with synthetic narration. It creates a playable
1920 × 1080 H.264/AAC MP4, an embedded English caption track, an SRT caption file,
a transcript, and chapter timing JSON. This is a narrated demonstration assembled
from captured output, not a recording of a person's voice or desktop session.
The macOS requirement applies only to rebuilding the video.

## How the implementation works

### Resource identity and request order

Each resource is identified by the exact `scheme://host/path` formed from the
CSV columns. Client identity is separate: a resource inserted by one client can
serve a later request from another client. URLs are not otherwise normalized.

Requests are processed in their supplied chronological order. Equal timestamps
retain their CSV order. A request's position (1, 2, 3, ...) records recency, so
equal timestamps still produce deterministic LRU and LFU decisions. Timestamp
gaps do not add response time.

The reader requires timezone-aware ISO 8601 timestamps, including the supplied
`Z` format. It rejects out-of-order requests, unknown resources, duplicate
metadata, missing required fields, invalid sizes/latencies, and non-GET methods.
Extra metadata columns are allowed. Cache-Control, expiration, content type,
and status code do not affect caching, as specified in the brief.

### Cache data structure and replacement

One dictionary maps each cached URL to its resource, insertion index, last
access index, and frequency. The dictionary preserves insertion order. A
separate byte counter tracks occupied space.

- **FIFO:** evict the first dictionary entry. Hits leave insertion order alone.
- **LRU:** evict the entry with the smallest last-access index.
- **LFU:** evict the entry with the lowest frequency; break ties using the
  smallest last-access index. Frequency starts at 1 on insertion, increases on
  hits, and resets when a resource is evicted and later reinserted.
- **CUSTOM:** evict the lowest `frequency × saved latency / (size × age)`
  score, with LRU ties. The full definition and zero-value handling appear in
  `docs/CUSTOM_POLICY.md`.

On a cacheable-size miss, evict as many entries as necessary, then insert the
requested resource. A resource exactly equal to capacity fits. A larger
resource is fetched on every request and leaves the cache unchanged.

Dictionary lookup is O(1) on average. FIFO victim selection is O(1); LRU, LFU, and CUSTOM
victim selection scan the k cached entries and take O(k). This keeps the code
straightforward for the supplied 21-resource metadata set. Several victims may
be required for one insertion. Detailed step logging is optional, because its
stored cache snapshots require additional memory.

### Performance measurements

All fields ending in `_pct` are percentages from 0 to 100. Sizes and traffic
are bytes; response times are milliseconds. A KiB is 1,024 bytes, and a MiB is
1,048,576 bytes.

| Metric | Calculation |
| --- | --- |
| Hit ratio | 100 × hit requests / total requests |
| Byte-hit ratio | 100 × bytes served on hits / total requested bytes |
| Average response time | Sum of request response times / total requests |
| Origin traffic | Sum of resource sizes for every miss |
| Cache evictions | Number of individual resources removed to make space |
| Oversized requests | Number of requests whose resource size exceeds capacity |
| Average cache utilization | 100 × sum of occupied bytes after each request / (request count × capacity) |

A hit contributes the configured hit latency; a miss contributes only the
resource's origin latency. Every request contributes its size to requested
bytes, including repeated and oversized requests. A zero denominator produces
0 for the relevant metric. An empty trace has no per-client rows.

Each client has a separate metrics accumulator for its own requests, while all
clients use the same cache. Global ratios use the global totals; they are not
an unweighted average of the client ratios. Cache utilization is averaged after
requests, not weighted by time between requests.

## Project files

```text
webcache/
  models.py           Resource, request, cache-entry, and request-result records
  io.py               CSV loading and validation
  cache.py            Shared storage and all four eviction policies
  simulation.py       Request processing and performance measurements
  workloads.py        Workload counts, distributions, and reuse measurements
  __main__.py         Command-line interface and JSON/CSV exports
validate_reference.py Exact comparison with the instructor's reference CSVs
analyze_workloads.py   Preliminary CSV analysis and PNG/SVG figures
run_experiments.py     Complete experiment grid, audits, and structured exports
plot_experiments.py    Eight comparative figures from verified CSVs
diagnose_capacity.py   Targeted admission/eviction analysis for the capacity effect
requirements-analysis.txt Optional Matplotlib dependency
make_report.py         Four-page technical report and compact comparative figures
make_demo.py           Narrated MP4, captions, and transcript from captured output
requirements-publication.txt Optional report/video authoring dependencies
Makefile              Build checks, run commands, tests, experiments, and plots
HOWTO.md              Installation, inputs, parameters, and step-by-step execution
technical_report.pdf  Four-page report with methods, comparative graphs, conclusions
demonstration/        Prerecorded MP4, captions, transcript, and chapter timings
tests/                Standard-library unittest tests
data/                 Unmodified supplied resource metadata and request traces
reference/            Unmodified expected CSVs and instructor answer key
results/reference/    Generated Part 1 validation outputs
results/workloads/    Generated characterization tables and figures
results/custom_validation/ Illustrative CUSTOM CLI run
results/experiments/  Complete CSV results, validation, provenance, and figures
docs/                 Workload analysis, custom design, and experiment findings
SUBMISSION_CHECKLIST.md Required final deliverables and packaging
PROJECT_BRIEF.txt     Original supplied assignment text
```

The A–E labels are used only by `validate_reference.py`; the simulator itself
uses full resource URLs and supports all resources in the input metadata.

## Staged completion plan

1. **Complete:** standard policies, all measurements, command-line interface,
   and validation against the 100 KiB reference trace.
2. **Complete:** characterize the three workloads, form performance hypotheses,
   and design, explain, implement, and test the custom policy.
3. **Complete:** evaluate all four policies on all three workloads across six
   capacities, export structured results, and create comparative graphs. Include
   the required 5 MiB policy comparison and mixed-workload per-client analysis.
4. **Complete:** four-page technical report, prerecorded demonstration, and final
   one ZIP containing every required submission component directly in the project.

The brief gives five illustrative capacities but requires six in the final
submission. The six used are 100 KiB, 500 KiB, 1 MiB, 2 MiB, 5 MiB, and
10 MiB. They were applied consistently to every policy and workload in Part 3.

## Presentation and submission files

The updated 18-slide presentation uses the purple, pink, and yellow design.

- [PowerPoint presentation](presentation/shared-web-cache-simulator.pptx)
- [Speaking script](presentation/presentation_script.txt)
- [Live-demo commands](presentation/live_demo_commands.txt)
- [Technical report](technical_report.pdf)
- [Prerecorded demonstration](demonstration/demonstration.mp4)
- [Complete submission ZIP](submission/complete_submission.zip)

The complete ZIP contains the project, input data, results, figures, report,
demonstration, and updated presentation materials. The video is the original
recording; the presentation and script contain the expanded 18-slide explanation.

Team: Tom Gao, Ramina Bolatova, and Jiahua Wang. Responsibilities are allocated
equally, with Ramina as technical lead.
