import unittest
from datetime import datetime, timezone

from validate_reference import validate
from webcache.cache import POLICIES
from webcache.models import Request, Resource
from webcache.simulation import simulate


TIME = datetime(2026, 10, 26, tzinfo=timezone.utc)


def run_trace(policy, names, sizes=None, capacity=2, clients=None, latencies=None, hit_latency=5):
    sizes = sizes or {name: 1 for name in names}
    latencies = latencies or {name: 100 for name in sizes}
    resources = {name: Resource(name, size, latencies[name]) for name, size in sizes.items()}
    clients = clients or ["client-1"] * len(names)
    # Equal timestamps intentionally test that request order breaks recency ties.
    requests = [Request(TIME, client, name) for client, name in zip(clients, names)]
    return simulate(resources, requests, capacity, policy, hit_latency, record_steps=True)


class ReferenceTests(unittest.TestCase):
    def test_every_supplied_reference_field(self):
        results = validate()
        self.assertEqual([len(result.steps) for result in results], [15, 15, 15])

    def test_reference_aggregate_metrics(self):
        # The reference requests total 500 KiB. Hit bytes are 88, 106, and 138 KiB.
        expected = {
            "FIFO": (3, 88, 412, 1430, 10),
            "LRU": (3, 106, 394, 1385, 10),
            "LFU": (4, 138, 362, 1265, 8),
        }
        for result in validate():
            with self.subTest(policy=result.policy):
                hits, hit_kib, origin_kib, response_total, evictions = expected[result.policy]
                summary = result.global_summary()
                self.assertEqual(summary["requested_bytes"], 500 * 1024)
                self.assertEqual(summary["hits"], hits)
                self.assertEqual(summary["hit_bytes"], hit_kib * 1024)
                self.assertAlmostEqual(summary["byte_hit_ratio_pct"], hit_kib / 5)
                self.assertEqual(summary["origin_bytes"], origin_kib * 1024)
                self.assertAlmostEqual(summary["average_response_ms"], response_total / 15)
                self.assertEqual(summary["evictions"], evictions)


class PolicyTests(unittest.TestCase):
    def test_fifo_hits_do_not_change_insertion_order(self):
        result = run_trace("FIFO", ["A", "B", "A", "C"])
        self.assertEqual(result.steps[2].cache_urls_oldest_first, ("A", "B"))
        self.assertEqual(result.steps[3].evicted_urls, ("A",))

    def test_lru_hits_update_recency_but_not_display_order(self):
        result = run_trace("LRU", ["A", "B", "A", "C"])
        self.assertEqual(result.steps[2].cache_urls_oldest_first, ("A", "B"))
        self.assertEqual(result.steps[3].evicted_urls, ("B",))

    def test_lfu_breaks_frequency_ties_by_recency(self):
        result = run_trace("LFU", ["A", "B", "A", "B", "C"])
        self.assertEqual(result.steps[-1].evicted_urls, ("A",))

    def test_lfu_keeps_more_frequent_resource_even_if_older(self):
        result = run_trace("LFU", ["A", "A", "A", "B", "C"])
        self.assertEqual(result.steps[-1].evicted_urls, ("B",))

    def test_lfu_frequency_resets_when_reinserted(self):
        result = run_trace("LFU", ["A", "B", "A", "B", "C", "A", "D"])
        self.assertEqual(result.steps[4].evicted_urls, ("A",))
        self.assertEqual(result.steps[5].evicted_urls, ("C",))
        self.assertEqual(result.steps[6].evicted_urls, ("A",))

    def test_multiple_evictions_are_counted_individually(self):
        for policy in POLICIES:
            with self.subTest(policy=policy):
                result = run_trace(policy, ["A", "B", "C"], {"A": 4, "B": 4, "C": 9}, 10)
                self.assertEqual(result.steps[-1].evicted_urls, ("A", "B"))
                self.assertEqual(result.steps[-1].cache_used_bytes, 9)
                self.assertEqual(result.evictions, 2)

    def test_repeated_oversized_requests_leave_cache_unchanged(self):
        for policy in POLICIES:
            with self.subTest(policy=policy):
                result = run_trace(policy, ["A", "BIG", "A", "BIG"], {"A": 4, "BIG": 11}, 10)
                self.assertEqual([step.hit for step in result.steps], [False, False, True, False])
                self.assertEqual(result.steps[-1].cache_urls_oldest_first, ("A",))
                self.assertEqual(result.evictions, 0)
                self.assertEqual(result.oversized_requests, 2)
                self.assertEqual(result.global_metrics.origin_bytes, 26)

    def test_resource_equal_to_capacity_can_be_cached(self):
        for policy in POLICIES:
            with self.subTest(policy=policy):
                result = run_trace(policy, ["A", "A"], {"A": 10}, 10)
                self.assertTrue(result.steps[-1].hit)
                self.assertEqual(result.steps[-1].cache_used_bytes, 10)
                self.assertEqual(result.oversized_requests, 0)

    def test_each_run_starts_with_an_empty_cache(self):
        first = run_trace("LFU", ["A", "A"])
        second = run_trace("LFU", ["A", "A"])
        self.assertEqual(first.as_dict(), second.as_dict())
        self.assertFalse(second.steps[0].hit)


class MeasurementTests(unittest.TestCase):
    def test_metrics_and_shared_cache_with_hand_calculated_example(self):
        for policy in POLICIES:
            with self.subTest(policy=policy):
                result = run_trace(
                    policy, ["A", "B", "A", "BIG", "A"],
                    {"A": 4, "B": 6, "BIG": 11}, 10,
                    ["one", "two", "two", "one", "one"],
                    {"A": 100, "B": 200, "BIG": 300},
                )
                summary = result.global_summary()
                self.assertEqual(summary["hits"], 2)
                self.assertEqual(summary["misses"], 3)
                self.assertEqual(summary["hit_ratio_pct"], 40)
                self.assertEqual(summary["requested_bytes"], 29)
                self.assertEqual(summary["hit_bytes"], 8)
                self.assertAlmostEqual(summary["byte_hit_ratio_pct"], 100 * 8 / 29)
                self.assertEqual(summary["origin_bytes"], 21)
                self.assertEqual(summary["average_response_ms"], 122)
                # Post-request occupancy: 4, 10, 10, 10, 10 bytes; capacity: 10.
                self.assertEqual(summary["average_cache_utilization_pct"], 88)
                self.assertEqual(summary["oversized_requests"], 1)
                self.assertEqual(summary["evictions"], 0)
                one, two = result.client_metrics["one"], result.client_metrics["two"]
                self.assertAlmostEqual(one.as_dict()["hit_ratio_pct"], 100 / 3)
                self.assertEqual(one.as_dict()["average_response_ms"], 135)
                self.assertEqual(two.as_dict()["hit_ratio_pct"], 50)
                self.assertEqual(two.as_dict()["average_response_ms"], 102.5)
                self.assertEqual((one.origin_bytes, two.origin_bytes), (15, 6))
                self.assertTrue(result.steps[2].hit)  # Another client's insertion serves client two.

    def test_empty_trace_has_zero_metrics(self):
        result = simulate({}, [], 100, "FIFO")
        for value in result.global_metrics.as_dict().values():
            self.assertEqual(value, 0)
        self.assertEqual(result.global_summary()["average_cache_utilization_pct"], 0)
        self.assertEqual(result.client_summaries(), [])

    def test_zero_byte_resource_has_defined_byte_ratio(self):
        result = run_trace("FIFO", ["A", "A"], {"A": 0}, 1)
        self.assertEqual(result.global_summary()["hit_ratio_pct"], 50)
        self.assertEqual(result.global_summary()["byte_hit_ratio_pct"], 0)
        self.assertEqual(result.global_summary()["average_cache_utilization_pct"], 0)

    def test_hit_latency_is_configurable_and_not_added_to_miss_latency(self):
        result = run_trace("FIFO", ["A", "A"], hit_latency=2.5)
        self.assertEqual([step.response_ms for step in result.steps], [100, 2.5])
        self.assertEqual(result.global_summary()["average_response_ms"], 51.25)

    def test_invalid_capacity_policy_and_latency_are_rejected(self):
        for capacity in [0, -1, 2.5, True]:
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                simulate({}, [], capacity, "FIFO")
        with self.assertRaises(ValueError):
            simulate({}, [], 100, "unknown")
        for latency in [-1, float("nan"), float("inf")]:
            with self.subTest(latency=latency), self.assertRaises(ValueError):
                simulate({}, [], 100, "FIFO", latency)


if __name__ == "__main__":
    unittest.main()
