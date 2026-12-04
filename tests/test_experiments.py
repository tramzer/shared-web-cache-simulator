import unittest
from datetime import datetime, timezone

from run_experiments import audit_run, run_suite
from webcache.models import Request, Resource
from webcache.simulation import simulate


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.resources = {"A": Resource("A", 4, 100), "B": Resource("B", 6, 200), "BIG": Resource("BIG", 11, 300)}
        now = datetime(2026, 10, 26, tzinfo=timezone.utc)
        self.requests = [Request(now, client, url) for client, url in
                         [("one", "A"), ("two", "B"), ("two", "A"), ("one", "BIG"), ("one", "A")]]

    def test_independent_no_eviction_oracle_and_complete_grid(self):
        tables, audit = run_suite(self.resources, {"mixed": self.requests}, (10, 5242880))
        self.assertEqual(audit["configurations"], 8)
        self.assertEqual(audit["audited_requests"], 40)
        self.assertEqual(audit["no_eviction_oracle_runs"], 8)
        self.assertEqual(len(tables["per_client_results"]), 16)
        for row in tables["global_results"]:
            self.assertEqual(row["hits"], 2)
            self.assertEqual(row["origin_bytes"], 21)
            self.assertEqual(row["average_response_ms"], 122)
        self.assertTrue(all(row["custom_response_reduction_ms"] == 0 for row in tables["custom_vs_standard"]))

    def test_audit_rejects_incorrect_origin_total(self):
        result = simulate(self.resources, self.requests, 10, "LRU", record_steps=True)
        result.global_metrics.origin_bytes += 1
        with self.assertRaisesRegex(ValueError, "origin_bytes"):
            audit_run(self.resources, self.requests, result)

    def test_audit_rejects_incorrect_client_total(self):
        result = simulate(self.resources, self.requests, 10, "FIFO", record_steps=True)
        result.client_metrics["one"].hits += 1
        with self.assertRaisesRegex(ValueError, "hits"):
            audit_run(self.resources, self.requests, result)

    def test_duplicate_capacities_do_not_silently_duplicate_results(self):
        with self.assertRaisesRegex(ValueError, "configuration grid"):
            run_suite(self.resources, {"mixed": self.requests}, (10, 10))


if __name__ == "__main__":
    unittest.main()
