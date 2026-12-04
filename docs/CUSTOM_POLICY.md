# Custom policy: latency benefit per byte

The custom strategy tries to retain resources that are likely to save substantial
response time while occupying little storage. It combines access frequency,
origin retrieval latency, resource size, and recency. Its command-line name is
`CUSTOM`. This is a project-defined heuristic, not a claim of a newly discovered
or provably optimal caching algorithm.

## What better means

The primary objective is **lower global average response time**, compared with
FIFO, LRU, and LFU on the same trace and capacity. Hit ratio, byte-hit ratio,
origin traffic, evictions, utilization, and per-client results remain required
secondary measurements. A response-time improvement does not establish a
traffic improvement or fairer treatment of clients.

## Eviction rule

On a miss that requires space, compute the following score for every cached
resource and evict the resource with the **lowest** score:

```text
saved_latency = max(origin_latency_ms - hit_latency_ms, 0)
age = max(current_request_index - last_access_index, 1)
effective_size = max(size_bytes, 1)

score = frequency * saved_latency / (effective_size * age)
```

| Quantity | Meaning and reason for using it |
| --- | --- |
| `frequency` | Accesses since the current insertion, including insertion. Reuse increases the evidence that retaining the resource may help again. |
| `saved_latency` | Time a hit saves compared with a miss for that resource. An expensive miss gives a stronger reason to keep it. |
| `effective_size` | Storage cost in bytes. Dividing by size favors resources that provide benefit using less cache space. |
| `age` | Number of requests since the last access. Dividing by age reduces the priority of resources that have gone unused. |

Frequency is a heuristic reuse signal, not a fitted request probability. The
score is a ranking rule; it is not a predicted response time. The scale combines
milliseconds, bytes, and request-index age. Only relative scores matter.

If scores tie, evict the least recently used resource. Request positions are
unique, so this tie-break is deterministic even when timestamps are equal.
Recompute scores for each eviction at the same current request index. Continue
until the incoming resource fits, then insert it.

## Worked example

The following values are **invented** to explain the calculation. Suppose the
current request index is 100, hit latency is 5 ms, and a miss requires an eviction.
For readability, sizes are in KiB here. Dividing all sizes by the same 1,024
factor changes all scores by the same factor and preserves their order.

| Resource | Size (KiB) | Frequency | Origin latency (ms) | Last access index | Age | Score using KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 20 | 4 | 105 | 97 | 3 | 4 × (105 − 5) / (20 × 3) = 6.67 |
| B | 40 | 3 | 205 | 99 | 1 | 3 × (205 − 5) / (40 × 1) = 15.00 |
| C | 10 | 2 | 55 | 98 | 2 | 2 × (55 − 5) / (10 × 2) = 5.00 |

C has the lowest score and is evicted first. Although it is the smallest
resource, its lower retrieval cost and frequency give it less estimated benefit
per unit of storage after accounting for age.

## State and assumptions

- All resources that fit individually are admitted on a miss. There is no
  additional admission filter, reserved capacity, or separate client cache.
- Every insertion starts at frequency 1. Every hit increments frequency and
  updates the last-access index. Reinsertion starts again at frequency 1.
- Age counts all processed requests, including requests for oversized resources.
  It is measured in requests, not elapsed milliseconds.
- Resources larger than capacity are fetched without changing cached contents.
- Zero-byte resources use a one-byte denominator for scoring, while consuming
  their actual zero bytes of cache capacity.
- If origin latency is no larger than hit latency, the saved-latency term is
  zero. Such entries rank lowest; ties use LRU. No negative scores are used.
- The configurable hit latency is used both in scores and measured responses.
  The assignment experiments will use 5 ms for every policy.
- There are no tunable weights and no future-request information. The policy
  uses only supplied metadata and accesses already processed. Offline workload
  counts are not passed to the eviction algorithm.
- Cache capacity measures payload bytes, consistently with the other policies.
  Python metadata overhead is not charged to any policy's cache capacity.

## Implementation and tests

`SharedCache._benefit_score` and the `CUSTOM` branch of `_victim` implement the
rule in `webcache/cache.py`. `simulate` supplies the configured hit latency.
The policy reuses the existing entry records and byte-accounting logic. Each
victim search scans the cached entries: O(k) time for k entries. If e victims
are removed, eviction work is O(e × k) in the worst case. It requires no extra
history beyond the entry frequency and last-access fields already recorded.

Eight focused tests check each scoring factor, age reduction, score ties,
configurable latency, reset on reinsertion, and zero-byte/zero-benefit behavior.
The shared-policy tests also exercise CUSTOM for multiple evictions, oversized
requests, exact fits, global metrics, and per-client accounting. The supplied
reference comparisons continue to apply only to FIFO, LRU, and LFU, because
there is no instructor reference output for CUSTOM.

## Expected strengths and limitations

Small, repeatedly requested resources with costly misses should be good
candidates for this policy. Aging should make it more responsive to changing
interest than a frequency-only policy, but the frequency counter is not
explicitly decayed or capped: a historically very popular entry can still
retain a large score.

The size divisor can disadvantage a large, popular document even if retaining
it would save many bytes or substantial total latency. The repetitive trace's
large `lecture08.pdf` makes this an important test case. Mandatory admission
also allows a newly requested large resource to evict several valuable small
resources. Ranking existing entries cannot prevent that cost.

The rule has no fairness guarantee. Clients requesting small resources may
benefit more than clients requesting large resources. It cannot improve any
request for a resource larger than capacity. A high hit ratio may therefore
coexist with substantial origin traffic.

Part 3 evaluated these hypotheses at the same six capacities for all four
policies, using all required metrics. See [the experiment findings](EXPERIMENT_RESULTS.md).
The design above is unchanged from Part 2; implementation tests alone do not
establish superiority on the supplied workloads.
