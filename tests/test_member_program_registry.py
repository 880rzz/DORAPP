"""Regression tests for the federation-program source-of-truth boundary."""
import copy
import json
import unittest
from pathlib import Path

from scripts import sync_member_programs as sync


class MemberProgramSourceTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(
            (Path(__file__).resolve().parents[1] / "data/member-programs-ecosystem.json").read_text(encoding="utf-8")
        )

    def test_undated_social_leads_are_not_events(self):
        self.assertEqual(len(sync.validate_registry(self.payload)["programCandidates"]), 4)
        data = json.loads((Path(__file__).resolve().parents[1] / "data/organizations.json").read_text(encoding="utf-8"))
        orgs = {row["id"]: row for row in data["organizations"]}
        imported = sync.event_records(self.payload, orgs)
        self.assertEqual(len(imported), len(self.payload["verifiedEvents"]))
        candidate_ids = {p["id"] for p in self.payload["programCandidates"]}
        self.assertFalse(candidate_ids.intersection(e["id"] for e in imported))
        self.assertTrue(all(p["status"] == "date-unverified" for p in self.payload["programCandidates"]))

    def test_linz_federation_events_use_verified_wels_venue_city(self):
        org = {"name": "Linzi Magyar Katolikus Közösség", "state": "oberoesterreich",
               "city": "Linz", "memberships": [{"umbrellaId": "kozponti-szovetseg"}]}
        verified = [
            entry for entry in self.payload["verifiedEvents"]
            if entry["organizerId"] == "katolikus-linz"
        ]
        rows = sync.event_records(
            {**self.payload, "verifiedEvents": verified}, {"katolikus-linz": org}
        )
        wels = [row for row in rows if row["venue"] == "St. Stephan/Lichtenegg"]
        linz = [row for row in rows if row["venue"] == "Guter Hirte – Neue Heimat"]
        self.assertTrue(wels)
        self.assertTrue(linz)
        self.assertTrue(all(row["city"] == "Wels" for row in wels))
        self.assertTrue(all(row["city"] == "Linz" for row in linz))
        self.assertTrue(all(row["organizationId"] == "katolikus-linz" for row in wels + linz))

    def test_wels_scout_conflicting_midnight_publishes_only_date(self):
        entry = next(e for e in self.payload["verifiedEvents"]
                     if e["id"] == sync.WELS_SCOUT_TIME_CONFLICT_ID)
        self.assertIn("T00:00", entry["startDate"])
        org = {"name": "Wels", "state": "oberoesterreich", "city": "Wels",
               "memberships": [{"umbrellaId": "kozponti-szovetseg"}]}
        rows = sync.event_records({**self.payload, "verifiedEvents": [entry]},
                                  {entry["organizerId"]: org})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], entry["id"])
        self.assertEqual(rows[0]["startDate"], "2027-01-09")
        self.assertEqual(rows[0]["endDate"], "")
        self.assertIn("még nincs megerősítve", rows[0]["description"])
        confirmed = {**entry, "startDate": "2027-01-09T14:00+01:00",
                     "endDate": "2027-01-09T16:00+01:00"}
        self.assertEqual(sync.verified_event_timing(confirmed)[:2],
                         (confirmed["startDate"], confirmed["endDate"]))
        other = {**entry, "id": "other-event"}
        self.assertEqual(sync.verified_event_timing(other)[:2],
                         (entry["startDate"], entry["endDate"]))

    def test_wels_verified_venue_overlay_survives_member_sync(self):
        root = Path(__file__).resolve().parents[1]
        orgs = {row["id"]: row for row in json.loads((root / "data/organizations.json").read_text())["organizations"]}
        norm = [sync.normalize_event_alias(e, "at") for e in sync.event_records(self.payload, orgs)]
        actual = {e["id"]: e for e in sync.apply_editorial_event_details(copy.deepcopy(norm))}
        source = {e["id"]: e for e in norm}
        expected = {"2027-04-03": "Herrengasse 2", "2027-04-17": "Herrengasse 2",
                    "2027-05-01": "Herrengasse 2", "2027-05-15": "Gärtnerstraße 37"}
        for date, address in expected.items():
            eid = next(i for i in actual if i.startswith("cserkesz-80-") and date in i)
            row, original = actual[eid], source[eid]
            self.assertIn(address, row["address"])
            self.assertTrue(row["venue"])
            self.assertTrue(row["editorialSourceUrl"].startswith("https://wels.cserkesz.eu/"))
            for key in ("startDate", "endDate", "organizationId", "sourceUrl", "organizer"):
                self.assertEqual(row[key], original[key])
            for change in ({"sourceUrl": "https://example.org/other"}, {"startDate": "2027-12-01"}):
                stale = {**original, **change}
                self.assertEqual(sync.apply_editorial_event_details([stale.copy()]), [stale])
        for eid in actual:
            if eid.startswith("cserkesz-80-") and not any(date in eid for date in expected):
                self.assertEqual(actual[eid], source[eid])

    def test_candidate_with_invented_date_is_rejected(self):
        invalid = copy.deepcopy(self.payload)
        invalid["programCandidates"][0]["startDate"] = "2026-12-06"
        with self.assertRaises(ValueError):
            sync.validate_registry(invalid)

    def test_only_membership_verified_event_can_publish(self):
        verified = copy.deepcopy(self.payload)
        event = {
            "id": "salzung-test-2027-03-01", "memberId": "salzung",
            "organizerId": "salzung", "name": "Teszt rendezvény",
            "verificationStatus": "verified", "startDate": "2027-03-01T18:00:00+01:00",
            "verifiedAt": "2026-11-19T10:00:00+01:00",
            "sourceUrl": "https://example.org/verified-event"
        }
        verified["verifiedEvents"] = [event]
        sync.validate_registry(verified)
        allowed = {"salzung": {"name": "SalzUNG", "state": "salzburg",
                               "city": "Salzburg", "memberships": [{"umbrellaId": "kozponti-szovetseg"}]}}
        out = sync.event_records(verified, allowed)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["sourceType"], "ecosystem-member-programs")
        with self.assertRaises(ValueError):
            sync.event_records(verified, {})


if __name__ == "__main__":
    unittest.main()
