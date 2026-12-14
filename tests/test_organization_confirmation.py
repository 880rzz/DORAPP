from datetime import date
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from organization_confirmation import confirmation_badge, profile_digest


class OrganizationConfirmationTest(unittest.TestCase):
    def setUp(self):
        self.org = {"id": "test-org", "name": "Mintaszervezet", "verifiedAt": "2026-12-10"}
        self.entry = {"status": "editor-approved", "channel": "verified-official-channel",
                      "confirmedOn": "2026-12-14", "profileSha256": profile_digest(self.org)}
        self.confirmations = {"at": {"test-org": self.entry}}

    def badge(self, registry=None, iso="at", record=None):
        return confirmation_badge(
            self.confirmations if registry is None else registry, iso,
            self.org if record is None else record, today=date(2026, 12, 15))

    def test_exact_record_shows_accessible_vector_and_date(self):
        badge = self.badge()
        self.assertIn('<svg ', badge)
        self.assertIn('aria-hidden="true"', badge)
        self.assertIn('Szervezet által visszaigazolt adatlap', badge)
        self.assertIn('<time datetime="2026-12-14">', badge)
        self.assertNotIn(self.entry["profileSha256"], badge)

    def test_no_inherited_badge(self):
        self.assertEqual(self.badge({}), "")
        self.assertEqual(self.badge(iso="nl"), "")
        self.assertEqual(self.badge(record={**self.org, "name": "Módosított"}), "")
        self.assertEqual(self.badge(record={**self.org, "entityClass": "activity"}), "")

    def test_candidate_remains_unbadged_even_when_digest_matches(self):
        record = {**self.org, "status": "candidate"}
        self.entry["profileSha256"] = profile_digest(record)
        self.assertEqual(self.badge(record=record), "")

    def test_unapproved_or_malformed_confirmation_is_hidden(self):
        for key, value in (("status", "pending"), ("channel", "claimed"),
                           ("confirmedOn", "2026-02-31"), ("confirmedOn", "2027-01-01"),
                           ("privateEmail", "not-public@example.invalid")):
            with self.subTest(key=key):
                self.assertEqual(self.badge({"at": {"test-org": {**self.entry, key: value}}}), "")
