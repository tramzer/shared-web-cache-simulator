# Final submission requirements and packaging

This checklist maps the original `PROJECT_BRIEF.txt` and the updated submission
instructions to **one ZIP archive: `complete_submission.zip`**. It extracts to
`shared-web-cache-simulator/`, with every component directly accessible inside
that folder. No nested ZIP needs to be extracted. Earlier stage archives are
review checkpoints, not the final submission.

## Final package structure

| Deliverable | Supplied form | Current status |
| --- | --- | --- |
| Source code | `webcache/` and the validation, experiment, plotting, and authoring scripts | Complete; Python 3.9+ simulator with no external runtime packages |
| Executable or build instructions | `Makefile`, with direct Python equivalents in `HOWTO.md` | Complete; build check and configurable run target, with no native compilation required |
| README | `README.md` | Complete; project structure, implementation, design choices, and reproduction commands |
| HOWTO | `HOWTO.md` | Complete; installation/build, input schemas, every command-line parameter, examples, and troubleshooting |
| Experimental measurements | `results/experiments/` and `results/workloads/` CSVs, plus the generating scripts | Complete: 72 global rows, 432 client rows, and supporting CSVs |
| Comparative graphs | `results/experiments/figures/` and `results/workloads/figures/` | Complete: eight experimental and three workload figures, each PNG/SVG |
| Technical report | `technical_report.pdf`, inside the same ZIP | Complete: four pages, three comparative graphs, and all five report questions addressed |
| Prerecorded demonstration from the original brief | `demonstration/`, inside the same ZIP | Complete: 5:46 H.264/AAC MP4 with synthetic narration, captured output, captions, and transcript |

## Required coverage

- [x] One shared byte-limited cache for all clients.
- [x] Trace, metadata, capacity, and policy selected through input arguments.
- [x] FIFO, LRU, LFU, and a documented custom replacement strategy.
- [x] Correct LFU tie-break and reinsertion reset; repeated evictions as needed.
- [x] Empty initial cache, sequential GET requests, no expiration, oversized bypass.
- [x] Global hit ratio, byte-hit ratio, response time, origin traffic, evictions,
  oversized requests, and mean post-request cache utilization.
- [x] Per-client hit ratios, average response times, and origin traffic.
- [x] All supplied reference outputs matched at 100 KiB and 5 ms hit latency.
- [x] Workload request/resource/client counts, resource distributions, top five,
  total requested bytes, oversized counts, graphs, and preliminary hypotheses.
- [x] Custom objective, exact rule, parameters, admission behavior, example,
  tests, expected advantages, and limitations.
- [x] All four policies × all three provided workloads × six capacities:
  **72 configurations**, with identical assumptions and metadata.
- [x] Experiment 1: policy comparison across all three workloads at 5 MiB.
- [x] Experiment 2: cache-capacity comparison using six explicit byte capacities.
- [x] Experiment 3: individual-client comparison on mixed workload at 5 MiB.
- [x] Structured results plus the scripts that reproduce the experiments.
- [x] Graphs covering policy, capacity, and client comparisons.
- [x] A 3–4 page technical report containing comparative figures and explanatory analysis.
- [x] A playable prerecorded demonstration video.
- [x] One submission ZIP containing source, a Makefile, README, HOWTO, all results
  and graphs, and the four-page technical report.
- [x] Final audit of every requirement, file integrity, report page count,
  video playback, reproduction commands, and agreement between CSVs/graphs/report.

The six capacities are 102,400; 512,000; 1,048,576; 2,097,152; 5,242,880; and
10,485,760 bytes. Binary unit labels are 100 KiB, 500 KiB, 1 MiB, 2 MiB, 5 MiB,
and 10 MiB. The brief's illustrative list has five entries, while its final
submission requirement explicitly says six. The completed evaluation uses all six.

## Questions the final report must answer

The brief says “three central questions” but lists five. Address all five:

1. Which policy performed best, and by which metric?
2. How did workload characteristics influence performance?
3. How did increased capacity change relative performance?
4. Did overall improvements benefit all clients equally?
5. What trade-offs did the custom policy introduce?

Also explain the related metric trade-offs requested in the brief: hit ratio
versus traffic, latency versus traffic, hit ratio versus evictions, large versus
small resources, oversized demand, popularity, recency, and client fairness.

## Assessment coverage

| Criterion | Weight | Evidence |
| --- | ---: | --- |
| Simulator and standard-policy correctness | 30% | Source, tests, reference comparisons |
| Measurements and experimental testing | 20% | Metric tests, 72-configuration CSVs, experiment scripts |
| Custom policy design and justification | 20% | Custom design, implementation, tests, empirical evaluation |
| Analysis, graphs, interpretation | 20% | Characterization, comparison figures, report, video |
| Code quality and documentation | 10% | Modular code, README, clear configuration and reproducibility instructions |

All four stages are complete. Submit `complete_submission.zip` as the single
submission package. `SUBMISSION_GUIDE.txt` identifies the files inside it;
`submission_validation.json` records the archive and build/run checks. The
previously requested demonstration is retained in the same package. No
course-portal upload has been performed.
