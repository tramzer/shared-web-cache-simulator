# Workload characterization and hypotheses

The hypotheses below were recorded in Part 2. Their subsequent evaluation is
available in [the Part 3 experiment findings](EXPERIMENT_RESULTS.md).

The three supplied traces each contain 3,000 requests from six clients and
access all 21 resources. Their differences are in popularity, request order,
and the amount of large-resource traffic. The repetitive trace concentrates
most requests in four resources. The sequential trace has almost uniform
popularity but still contains substantial short-gap reuse. Large videos
dominate requested bytes in the sequential and mixed traces.

Source files are the unchanged `data/resources.csv` and the three
`data/requests_{sequential,repetitive,mixed}.csv` files. The script
`analyze_workloads.py` produces the CSV tables and figures in
`results/workloads/`. `provenance.json` records source hashes and definitions.
This analysis measures the input traces; it does not run policy comparisons.

## Counts and requested data

Requested data counts every request's full resource size, including repeats.
It is the traffic that would be fetched if every request missed, rather than
the size of the distinct resource collection.

| Workload | Requests | Distinct resources | Clients | Requested bytes | Top-five request share |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sequential | 3,000 | 21 | 6 | 15,836,925,952 | 24.60% |
| Repetitive | 3,000 | 21 | 6 | 4,380,107,776 | 87.97% |
| Mixed | 3,000 | 21 | 6 | 14,038,665,216 | 30.10% |

The full per-resource count, request share, and requested bytes are in
`resource_distribution.csv`. Those counts sum to 3,000 in each workload.

![Workload comparison](../results/workloads/figures/workload_overview.png)

## The five most requested resources

Ties are ordered by full URL alphabetically so that output is reproducible.
The table below shortens URLs for readability; `top_five.csv` contains the
complete identifiers.

| Workload | Rank | Host and resource | Requests |
| --- | ---: | --- | ---: |
| Sequential | 1 | learn.university.edu — /static/main.css | 148 |
| Sequential | 2 | pypi.org — /project/requests/ | 148 |
| Sequential | 3 | video.university.edu — /media/networking-demo-720p.mp4 | 148 |
| Sequential | 4 | cdn.university.edu — /images/campus-banner.webp | 147 |
| Sequential | 5 | learn.university.edu — /api/course/ics/announcements | 147 |
| Repetitive | 1 | learn.university.edu — /courses/ics/lecture08.pdf | 680 |
| Repetitive | 2 | learn.university.edu — /static/logo.svg | 666 |
| Repetitive | 3 | learn.university.edu — /static/app.js | 630 |
| Repetitive | 4 | learn.university.edu — /courses/ics/index.html | 629 |
| Repetitive | 5 | library.university.edu — /articles/cache-replacement.pdf | 34 |
| Mixed | 1 | developer.mozilla.org — /static/assets/main.css | 188 |
| Mixed | 2 | learn.university.edu — /static/main.css | 187 |
| Mixed | 3 | learn.university.edu — /static/app.js | 185 |
| Mixed | 4 | video.university.edu — /media/intro-to-os-720p.mp4 | 173 |
| Mixed | 5 | library.university.edu — /articles/cache-replacement.pdf | 170 |

The repetitive workload's first four resources account for 2,605 requests
(86.83%). Its fifth resource is much less popular. These four resources occupy
2,500,608 bytes together, so the proposed 5 MiB configuration can hold all four
simultaneously. At 2 MiB, `lecture08.pdf` alone is too large to cache.

![Complete request distribution](../results/workloads/figures/resource_distribution.png)

## Popularity is different from temporal locality

Popularity counts how often a resource appears overall. Temporal locality
describes whether repeated accesses are close together in request order.
For this analysis, a reuse gap is the difference between two consecutive
request positions for the same URL. An immediate repeat has gap 1. Initial
requests have no reuse gap; each trace therefore has 2,979 repeat observations.
This measure is not an LRU stack distance and does not itself predict a hit.

| Workload | Median reuse gap (requests) | Repeats occurring within five requests |
| --- | ---: | ---: |
| Sequential | 3 | 50.52% |
| Repetitive | 4 | 61.40% |
| Mixed | 12 | 28.26% |

Despite the name, the sequential trace is not a one-pass scan with no reuse.
Its short reuse gaps suggest that recency-based retention can help even though
no resource is strongly dominant in the overall frequency distribution. The
mixed trace has weaker short-gap reuse by this measure.

## Oversized requests and capacity

A request is oversized only when its resource is strictly larger than the
cache capacity. A resource equal to capacity fits. Counts below include every
oversized request, rather than only distinct oversized URLs.

| Capacity | Bytes | Sequential requests | Repetitive requests | Mixed requests |
| --- | ---: | ---: | ---: | ---: |
| 100 KiB | 102,400 | 1,431 | 1,492 | 1,370 |
| 500 KiB | 512,000 | 716 | 784 | 730 |
| 1 MiB | 1,048,576 | 570 | 750 | 560 |
| 2 MiB | 2,097,152 | 424 | 730 | 393 |
| 5 MiB | 5,242,880 | 288 | 50 | 234 |
| 10 MiB | 10,485,760 | 288 | 50 | 234 |

The two videos are 59,637,760 and 44,462,080 bytes. They exceed every proposed
capacity. At 5 MiB, these are the only resources that cannot fit individually.

| Workload | Oversized request share at 5 MiB | Oversized byte share at 5 MiB | Optimistic byte-hit ceiling |
| --- | ---: | ---: | ---: |
| Sequential | 9.60% | 94.27% | 5.73% |
| Repetitive | 1.67% | 59.42% | 40.58% |
| Mixed | 7.80% | 92.81% | 7.19% |

For example, 92.81% of the mixed workload's requested bytes cannot be cached
at 5 MiB. Even if every other requested byte were a hit, its byte-hit ratio
would be at most 100% − 92.81% = 7.19%. This is an optimistic bound, not a
simulation result: compulsory first misses and cache competition reduce it.

The 19 non-video resources total 6,390,784 bytes. They do not all fit at once
in 5 MiB, but they do fit together in 10 MiB. Because every policy admits
fitting resources and oversized videos never cause evictions, all four should
have identical hit/miss results at 10 MiB: one initial miss per non-video URL,
then hits for its later requests, plus a miss for every video request. This is
a useful independent check for Part 3.

![Oversized demand by capacity](../results/workloads/figures/oversized_by_capacity.png)

## Mixed-workload clients

The traces supply client identifiers rather than profile labels. The following
measurements characterize behavior without assigning an unverified persona.

| Client | Requests | Top-three resource share | Video requests (oversized at 5 MiB) |
| --- | ---: | ---: | ---: |
| student-01 | 720 | 30.42% | 23 |
| student-02 | 662 | 29.00% | 12 |
| student-03 | 534 | 38.76% | 72 |
| student-04 | 432 | 43.06% | 64 |
| student-05 | 352 | 18.18% | 42 |
| student-06 | 300 | 19.67% | 21 |

Clients 03 and 04 have more video requests than 01 and 02 despite making fewer
total requests. Their uncachable demand may limit their gains. Global metrics
weight all requests equally, so clients with more requests contribute more to
the global average. Per-client results must be inspected separately.

## Hypotheses to test in Part 3

| Policy | Sequential | Repetitive | Mixed |
| --- | --- | --- | --- |
| FIFO | Can exploit close repeats before eviction, but hits do not protect useful entries from aging out. | May evict popular resources despite repeated hits, especially under pressure. | Insertion age may poorly reflect the varying value of retained resources. |
| LRU | Short reuse gaps make recency a plausible advantage over frequency alone. | Should exploit recent accesses to the four-resource hot set when they fit. | May respond to shifting client demand, though weaker short-gap reuse can limit hits. |
| LFU | Uniform overall popularity gives limited evidence for lasting frequency advantages. | Should favor the hot set after it accumulates hits, but small capacities exclude the largest hot resource. | Older accumulated frequencies could keep entries after demand shifts; compare clients as well as totals. |
| CUSTOM | Cheap storage and expensive misses may favor small useful entries, but age-based scores need not match the access order best. | Could protect the small hot resources while disadvantaging the large popular lecture; latency and byte results may disagree. | May lower response time by favoring frequent, costly small resources, while offering less benefit to large-resource clients. |

Capacity hypotheses: larger caches remove some individual-size barriers and
allow more resources to coexist. The change from 2 to 5 MiB admits the popular
lecture08 resource, so a marked repetitive-workload improvement is plausible.
The 10 MiB convergence follows from the total cacheable footprint. At smaller
capacities, relative policy rankings and monotonic improvements will be checked
empirically rather than assumed.

All hypotheses are recorded before the full performance experiments. The
experiment runner, performance graphs, and final interpretation belong to
Part 3.
