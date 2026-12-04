import unittest
from datetime import datetime, timezone

from webcache.models import Request, Resource
from webcache.workloads import characterize


class WorkloadTests(unittest.TestCase):
    def test_small_trace_has_hand_calculated_counts_bytes_and_reuse(self):
        resources = {"A": Resource("A", 4, 100), "B": Resource("B", 6, 200),
                     "BIG": Resource("BIG", 11, 300), "unused": Resource("unused", 0, 0)}
        time = datetime(2026, 10, 26, tzinfo=timezone.utc)
        requests = [Request(time, client, url) for client, url in
                    [("one", "A"), ("two", "B"), ("two", "A"), ("one", "BIG"), ("one", "A")]]
        result = characterize(resources, requests, (4, 10, 11))
        summary = result["summary"][0]
        self.assertEqual((summary["requests"], summary["distinct_resources"], summary["distinct_clients"]), (5, 3, 2))
        self.assertEqual(summary["requested_bytes"], 29)
        self.assertEqual(summary["repeat_requests"], 2)
        self.assertEqual(summary["median_reuse_gap_requests"], 2)
        self.assertEqual(summary["reuse_within_5_requests_pct"], 100)
        self.assertEqual([r["oversized_requests"] for r in result["oversized_by_capacity"]], [2, 1, 0])
        self.assertEqual([r["oversized_requested_bytes"] for r in result["oversized_by_capacity"]], [17, 11, 0])
        self.assertEqual([r["resource_url"] for r in result["top_five"]], ["A", "B", "BIG"])
        self.assertEqual(sum(r["requests"] for r in result["resource_distribution"]), 5)
        self.assertEqual(sum(r["requested_bytes"] for r in result["clients"]), 29)

    def test_empty_trace_and_zero_bytes(self):
        result = characterize({"zero": Resource("zero", 0, 5)}, [], (1,))
        self.assertEqual(result["summary"][0]["requested_bytes"], 0)
        self.assertEqual(result["top_five"], [])
        self.assertEqual(result["oversized_by_capacity"][0]["byte_hit_ratio_upper_bound_pct"], 0)

    def test_invalid_capacity_is_rejected(self):
        with self.assertRaises(ValueError):
            characterize({}, [], (0,))


if __name__ == "__main__":
    unittest.main()
