import tempfile
import unittest
from pathlib import Path

from webcache.io import load_requests, load_resources


RESOURCE_HEADER = "scheme,host,path,status_code,size_bytes,origin_latency_ms,cache_control\n"
REQUEST_HEADER = "timestamp,client_id,method,scheme,host,path\n"


class InputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def file(self, name, text):
        path = self.directory / name
        path.write_text(text, encoding="utf-8")
        return path

    def resources(self):
        return load_resources(self.file(
            "resources.csv", RESOURCE_HEADER + "https,example.test,/a,200,10,100,no-store\n"
        ))

    def test_extra_metadata_is_ignored_and_cache_control_does_not_filter_resources(self):
        resources = self.resources()
        self.assertEqual(len(resources), 1)
        self.assertEqual(resources["https://example.test/a"].size_bytes, 10)

    def test_resource_identity_includes_host_and_scheme(self):
        path = self.file("resources.csv", RESOURCE_HEADER +
                         "https,one.test,/a,200,10,100,\n"
                         "https,two.test,/a,200,20,100,\n"
                         "http,one.test,/a,200,30,100,\n")
        self.assertEqual(len(load_resources(path)), 3)

    def test_duplicate_resources_are_rejected(self):
        row = "https,example.test,/a,200,10,100,\n"
        with self.assertRaisesRegex(ValueError, "duplicate resource"):
            load_resources(self.file("resources.csv", RESOURCE_HEADER + row + row))

    def test_invalid_size_and_latency_are_rejected(self):
        for size, latency in [("-1", "100"), ("1.5", "100"), ("1", "nan"), ("1", "-1"), ("1", "inf")]:
            with self.subTest(size=size, latency=latency), self.assertRaises(ValueError):
                load_resources(self.file(
                    "resources.csv", RESOURCE_HEADER + f"https,example.test,/a,200,{size},{latency},\n"
                ))

    def test_missing_columns_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing columns"):
            load_resources(self.file("resources.csv", "scheme,host,path\nhttps,example.test,/a\n"))

    def test_missing_values_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "required value is blank"):
            load_resources(self.file("resources.csv", RESOURCE_HEADER + "https,example.test,/a,200,,100,\n"))

    def test_equal_timestamps_preserve_client_order(self):
        path = self.file("requests.csv", REQUEST_HEADER +
                         "2026-10-26T09:00:00Z,first,GET,https,example.test,/a\n"
                         "2026-10-26T09:00:00Z,second,GET,https,example.test,/a\n")
        self.assertEqual([r.client_id for r in load_requests(path, self.resources())], ["first", "second"])

    def test_unknown_resource_is_rejected(self):
        path = self.file("requests.csv", REQUEST_HEADER +
                         "2026-10-26T09:00:00Z,one,GET,https,example.test,/unknown\n")
        with self.assertRaisesRegex(ValueError, "missing from metadata"):
            load_requests(path, self.resources())

    def test_out_of_order_requests_are_rejected(self):
        path = self.file("requests.csv", REQUEST_HEADER +
                         "2026-10-26T09:00:01Z,one,GET,https,example.test,/a\n"
                         "2026-10-26T09:00:00Z,one,GET,https,example.test,/a\n")
        with self.assertRaisesRegex(ValueError, "chronological order"):
            load_requests(path, self.resources())

    def test_invalid_timestamp_and_non_get_are_rejected(self):
        for timestamp, method in [("invalid", "GET"), ("2026-10-26T09:00:00", "GET"), ("2026-10-26T09:00:00Z", "POST")]:
            with self.subTest(timestamp=timestamp, method=method), self.assertRaises(ValueError):
                path = self.file("requests.csv", REQUEST_HEADER +
                                 f"{timestamp},one,{method},https,example.test,/a\n")
                load_requests(path, self.resources())


if __name__ == "__main__":
    unittest.main()
