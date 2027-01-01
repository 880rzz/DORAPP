import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from global_country_research import collection_outcome


class DiscoveryOutcomes(unittest.TestCase):
    def test_successful_empty_search(self):
        self.assertEqual(collection_outcome([], 5), "queried")

    def test_one_failed_lookup(self):
        self.assertEqual(collection_outcome([{}], 5), "partial")

    def test_every_query_failed(self):
        self.assertEqual(collection_outcome([{}] * 5, 5), "failed")
