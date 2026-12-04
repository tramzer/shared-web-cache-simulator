# HOWTO: install, build, and run

## 1. Extract the submission and check Python

Extract `complete_submission.zip`, then open a terminal inside the extracted
`shared-web-cache-simulator/` directory. All commands below run from that directory.
The archive contains the source, inputs, results, graphs, report, and demonstration
directly in this project tree; no additional archive needs to be extracted.

```sh
cd shared-web-cache-simulator
python3 --version
```

Use **Python 3.9 or newer**. The simulator, reference validator, tests, and CSV
experiment scripts use only the Python standard library. There is no package
installation, native compiler, binary executable, or network connection needed to
run them. Python executes the supplied source directly. If your Python command is
`python` or `py -3`, substitute it for `python3` in the direct commands below.

## 2. Build check

The supplied `Makefile` is the build/run configuration. With Make installed:

```sh
make build
```

This checks the interpreter version and compiles the simulator and analysis
scripts to Python bytecode. Successful completion returns exit status zero.
Generated `__pycache__/` files are local build products and need not be submitted.
To select another interpreter, use `make build PYTHON=/path/to/python3`.

Make is optional. The equivalent source check is:

```sh
python3 -m compileall -q webcache validate_reference.py analyze_workloads.py run_experiments.py plot_experiments.py diagnose_capacity.py
```

## 3. Required input files

Each simulator run needs two CSV files: resource metadata and one request trace.
The supplied files are included in `data/`.

| File | Purpose |
| --- | --- |
| `data/resources.csv` | Sizes and origin latencies; use this same file for every experiment |
| `data/requests_reference.csv` | 15-request correctness check at 102,400 bytes |
| `data/requests_sequential.csv` | Sequential workload, 3,000 requests |
| `data/requests_repetitive.csv` | Repetitive workload, 3,000 requests |
| `data/requests_mixed.csv` | Mixed workload, 3,000 requests |

Resource CSVs require the columns `scheme`, `host`, `path`, `size_bytes`, and
`origin_latency_ms`. Sizes are nonnegative integer bytes; latencies are finite,
nonnegative milliseconds. The exact combination `scheme://host/path` identifies
each unique resource.

Trace CSVs require `timestamp`, `client_id`, `method`, `scheme`, `host`, and `path`.
Use `GET`, known resource URLs, and timezone-aware ISO 8601 timestamps in
chronological order. Equal timestamps keep their CSV order. Additional metadata
columns are allowed; Cache-Control and expiration are ignored for this assignment.
The files in `reference/` are expected outputs used by the validator, not inputs
required for an ordinary simulator run.

## 4. Run one simulation

Run CUSTOM on the mixed workload at 5 MiB:

```sh
python3 -m webcache --resources data/resources.csv --trace data/requests_mixed.csv --policy CUSTOM --capacity-bytes 5242880
```

The terminal prints JSON with `global` and `per_client` measurements. This example
should report 3,000 requests, 2,501 hits, 247 evictions, 13,318,041,600 origin bytes,
and a mean response time of 172.565 ms.

The equivalent Make command is `make run`. Override its default configuration with:

```sh
make run POLICY=LFU TRACE=data/requests_reference.csv CAPACITY_BYTES=102400
```

That reference run should produce four hits and 370,688 origin bytes.
`RESOURCES` and `HIT_LATENCY_MS` can also be overridden. All clients in a trace
share the same cache, and every run starts with an empty cache.

## 5. Command-line parameters and saved outputs

| Parameter | Required? | Meaning |
| --- | --- | --- |
| `--resources PATH` | Yes | Resource metadata CSV |
| `--trace PATH` | Yes | Chronological request trace CSV |
| `--policy NAME` | Yes | `FIFO`, `LRU`, `LFU`, or `CUSTOM`; case insensitive |
| `--capacity-bytes INTEGER` | Yes | Positive cache capacity in bytes |
| `--hit-latency-ms NUMBER` | No | Finite, nonnegative hit latency; defaults to 5 ms |
| `--summary-json PATH` | No | Save global and per-client metrics as JSON |
| `--steps-csv PATH` | No | Save each request's hit/miss, evictions, cache state, and timing |
| `-h`, `--help` | No | Show command-line help |

Example with both output files:

```sh
python3 -m webcache --resources data/resources.csv --trace data/requests_reference.csv --policy LFU --capacity-bytes 102400 --hit-latency-ms 5 --summary-json results/my_run/summary.json --steps-csv results/my_run/steps.csv
```

Output directories are created automatically; an existing output file is replaced.
Ratios ending in `_pct` use percentages, response times use milliseconds, and
sizes/traffic use bytes. A KiB is 1,024 bytes and a MiB is 1,048,576 bytes.
Use 5 ms hit latency for every assignment experiment. A miss uses the supplied
origin latency and generates origin traffic equal to the resource size.

## 6. Validate correctness

```sh
make test
make validate
```

Without Make:

```sh
python3 -m unittest discover -s tests -v
python3 validate_reference.py
```

Expected: all 41 tests pass, and all 450 reference fields match across FIFO, LRU,
and LFU. Reference validation uses a 102,400-byte cache and 5 ms hit latency.
Generated reference outputs are saved under `results/reference/`.

## 7. Reproduce the experimental CSVs

```sh
make workloads
make experiments
```

The equivalent direct commands are:

```sh
python3 analyze_workloads.py --no-plots
python3 run_experiments.py
python3 diagnose_capacity.py
```

The workload script writes five CSV tables to `results/workloads/`. The experiment
runner writes nine principal CSV tables to `results/experiments/`, covering four
policies, three workloads, and six capacities: 102,400; 512,000; 1,048,576;
2,097,152; 5,242,880; and 10,485,760 bytes. This is 72 configurations, with 432
per-client rows. The diagnostic adds a tenth CSV explaining the 1-to-2 MiB effect.
The scripts also write provenance hashes and validation records. Their default
output paths replace previously generated results.

## 8. Reproduce the graphs (optional installation)

The graphs are already included. To regenerate them, install the pinned plotting
dependency into a virtual environment. The following commands are for macOS/Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
make figures PYTHON=.venv/bin/python
```

Without Make, run `.venv/bin/python analyze_workloads.py`, then
`.venv/bin/python plot_experiments.py`. On Windows, the environment's interpreter
is `.venv\Scripts\python.exe`; use that path for pip and the two scripts.
Installing dependencies requires access to a package source; ordinary simulation
and CSV experiments do not.

Three workload figures are in `results/workloads/figures/`; eight experimental
comparison figures are in `results/experiments/figures/`. Every figure is supplied
as both PNG and SVG. The plotting script checks experiment CSV hashes before
using them. If you intentionally regenerate results, rerun `run_experiments.py`
before plotting so that the CSVs and their manifest agree.

## 9. Locate the report, design notes, and demonstration

- `technical_report.pdf`: the four-page technical report required for submission.
- `README.md`: project structure, implementation details, and design choices.
- `docs/CUSTOM_POLICY.md`: exact custom score, examples, rationale, and limitations.
- `docs/WORKLOAD_ANALYSIS.md`: workload characterization and preliminary hypotheses.
- `docs/EXPERIMENT_RESULTS.md`: detailed results and interpretation.
- `demonstration/demonstration.mp4`: the completed demonstration from the original
  brief, with synthetic narration; captions and transcript are alongside it.

The README also describes optional regeneration of the report and video. Those
authoring dependencies are separate from the simulator's runtime requirements.

## 10. Common problems

- **`No module named webcache`:** run the command from the extracted project root,
  where the `webcache/` directory and `Makefile` are located.
- **Missing input file:** check the path, quote paths containing spaces, and keep
  the supplied `data/` directory with the source.
- **`make` is unavailable:** use the equivalent direct Python commands above.
- **`No module named matplotlib`:** install `requirements-analysis.txt` in the
  environment used for plotting. This dependency is not needed for the simulator.
- **Invalid CSV or command-line argument:** the program prints the reason and
  exits with a nonzero status; correct the specified field or parameter.
