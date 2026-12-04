import unittest

from webcache.cache import SharedCache
from webcache.models import Resource


class CustomPolicyTests(unittest.TestCase):
    def cache(self, capacity=10, hit_latency=5):
        return SharedCache(capacity, "CUSTOM", hit_latency)

    def test_size_can_outweigh_recency(self):
        cache = self.cache()
        small, large, new = Resource("small", 1, 105), Resource("large", 9, 105), Resource("new", 1, 105)
        cache.access(small, 1)
        cache.access(large, 2)
        # At step 3: small = 100/(1*2)=50; large = 100/(9*1)=11.11.
        self.assertEqual(cache.access(new, 3)[1], ("large",))

    def test_latency_can_outweigh_recency(self):
        cache = self.cache(2)
        cache.access(Resource("slow", 1, 1005), 1)
        cache.access(Resource("fast", 1, 15), 2)
        self.assertEqual(cache.access(Resource("new", 1, 105), 3)[1], ("fast",))

    def test_frequency_can_outweigh_recency(self):
        cache = self.cache(2)
        hot = Resource("hot", 1, 105)
        for step in range(1, 4):
            cache.access(hot, step)
        cache.access(Resource("recent", 1, 105), 4)
        # hot = 3*100/2=150; recent = 1*100/1=100.
        self.assertEqual(cache.access(Resource("new", 1, 105), 5)[1], ("recent",))

    def test_age_reduces_an_unused_entrys_priority(self):
        cache = self.cache(2)
        old = Resource("old", 1, 105)
        for step in range(1, 4):
            cache.access(old, step)
        # An oversized request advances logical time without changing contents.
        for step in range(4, 20):
            cache.access(Resource("oversized", 3, 500), step)
        cache.access(Resource("recent", 1, 105), 20)
        self.assertEqual(cache.access(Resource("new", 1, 105), 21)[1], ("old",))

    def test_equal_scores_break_ties_by_lru(self):
        cache = self.cache(2)
        cache.access(Resource("old", 1, 205), 1)
        cache.access(Resource("recent", 1, 105), 2)
        # Both score 100 at step 3.
        self.assertEqual(cache.access(Resource("new", 1, 105), 3)[1], ("old",))

    def test_hit_latency_changes_the_saved_latency(self):
        # At hit latency 5: A scores 75/2=37.5, B scores 45/1=45 -> evict A.
        # At hit latency 40: A scores 40/2=20, B scores 10/1=10 -> evict B.
        for latency, expected in [(5, "A"), (40, "B")]:
            with self.subTest(latency=latency):
                cache = self.cache(2, latency)
                cache.access(Resource("A", 1, 80), 1)
                cache.access(Resource("B", 1, 50), 2)
                self.assertEqual(cache.access(Resource("C", 1, 100), 3)[1], (expected,))

    def test_frequency_resets_after_eviction(self):
        cache = self.cache(1)
        a, b = Resource("A", 1, 105), Resource("B", 1, 105)
        cache.access(a, 1)
        cache.access(a, 2)
        cache.access(b, 3)
        cache.access(a, 4)
        self.assertEqual(cache.entries["A"].frequency, 1)
        self.assertEqual(cache.entries["A"].last_access, 4)

    def test_zero_bytes_and_nonpositive_savings_are_defined(self):
        cache = self.cache(1)
        cache.access(Resource("zero", 0, 5), 1)
        cache.access(Resource("fast", 1, 0), 2)
        self.assertEqual(cache.access(Resource("new", 1, 105), 3)[1], ("zero", "fast"))


if __name__ == "__main__":
    unittest.main()
