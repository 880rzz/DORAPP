import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_field_evidence import SOURCE_FILES, evidence_ok, problems


class FieldEvidenceGateTests(unittest.TestCase):
    today = date(2026, 12, 4)

    def test_legacy_record_without_field_proof_only_blocks_new_claim(self):
        old = {"organizations": [{"id":"a","name":"Earlier name","city":"Vienna", "address":"Former address"}]}
        new = {"organizations": [{"id":"a","name":"Earlier name","city":"Graz", "address":None}]}
        self.assertEqual(list(problems(old, new, self.today)), [("a","city")])
        new["organizations"][0]["fieldEvidence"] = {"city":{"url":"https://example.org/contact","checkedAt":"2026-12-03"}}
        self.assertEqual(list(problems(old, new, self.today)), [])

    def test_invalid_freshness_or_private_url_rejected(self):
        for url, day in (("http://127.0.0.1/x","2026-12-04"), ("https://u:p@example.org/","2026-12-04"),
                         ("https://example.org/x","2026-12-05"), ("https://example.org/x","2026-09-01")):
            self.assertFalse(evidence_ok({"url":url,"checkedAt":day}, self.today))

    def test_new_records_require_name_and_city_proof_if_present(self):
        new = {"institutions": [{"id":"study","name":"Study centre","city":"London","level":"primary"}]}
        self.assertEqual(list(problems({"institutions":[]}, new, self.today)), [("study","city"),("study","level"),("study","name")])

    def test_austrian_mirror_not_a_second_claim(self):
        self.assertTrue(SOURCE_FILES.fullmatch("data/organizations.json"))
        self.assertTrue(SOURCE_FILES.fullmatch("data/countries/gb/education.json"))
        self.assertFalse(SOURCE_FILES.fullmatch("data/countries/at/organizations.json"))
