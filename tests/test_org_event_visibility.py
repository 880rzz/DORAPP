"""Regression coverage for upcoming events on generated organization profiles."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import event_time
import generate_global_profiles as profiles


class OrganizationEventVisibilityTests(unittest.TestCase):
    def test_profile_keeps_today_through_end_of_day_and_excludes_invalid_and_expired(self):
        noon = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
        common = {"organizerId": "org"}
        cases = [
            {**common, "id": "today", "name": "Date-only event today", "startDate": "2026-12-04"},
            {**common, "id": "range", "name": "Date-only range ends today", "startDate": "2026-12-03", "endDate": "2026-12-04"},
            {**common, "id": "legacy", "name": "Legacy date-only event today", "date": "2026-12-04"},
            {**common, "id": "over", "name": "Timed event already over", "startDate": "2026-12-04T12:30:00+01:00"},
            {**common, "id": "bad", "name": "Event without a valid date", "startDate": "not a date"},
            {**common, "id": "empty", "name": "Event without any date"},
            {**common, "id": "bad-end", "name": "Valid start despite invalid end", "startDate": "2026-12-04T13:00:00Z", "endDate": "invalid"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            country = data / "countries" / "at"
            country.mkdir(parents=True)
            (data / "global.json").write_text(json.dumps({"countries": [{"iso2": "at", "name": {"en": "Austria"}}]}))
            (country / "organizations.json").write_text(json.dumps({"organizations": [{
                "id": "org", "name": "Example Organization",
                "profileVerifiedAt": "2026-10-01",
                "evidenceSources": [
                    {"label": "Közösségi beszámoló", "type": "community-media", "url": "https://example.test/article"}
                ],
            }]}))
            (country / "events.json").write_text(json.dumps({"events": cases}))
            with patch.object(profiles, "ROOT", root), patch.object(profiles, "DATA", data), \
                    patch.object(event_time, "datetime", wraps=datetime) as policy_clock, \
                    patch.object(profiles, "datetime", wraps=datetime, create=True) as old_clock:
                policy_clock.now.return_value = noon
                old_clock.now.return_value = noon
                profiles.main()
            page = (root / "countries" / "at" / "organizations" / "org.html").read_text(encoding="utf-8")
        self.assertIn("<strong>1 forráshivatkozás</strong>", page)
        self.assertIn("a forráslista önmagában nem igazolja külön az adatlap minden állítását", page)
        self.assertIn("Utolsó nyilvántartott profil-ellenőrzés", page)
        self.assertNotIn("nyilvános, elsődleges források alapján", page)
        for allowed in ("today", "range", "legacy", "bad-end"):
            self.assertIn(f'href="../events/{allowed}.html"', page)
        for excluded in ("over", "bad", "empty"):
            self.assertNotIn(f'href="../events/{excluded}.html"', page)

    def test_only_evidenced_nested_institutional_contacts_reach_html_and_jsonld(self):
        official = {"label": "Official contacts", "url": "https://example.org/contact", "type": "official"}
        proof = {"url": official["url"], "checkedAt": "2026-12-04"}
        contact = {"email": "office@example.org", "phone": "+44 1234 567890"}
        records = [
            {"id": "verified", "name": "Verified Organization", "contact": contact,
             "evidenceSources": [official], "fieldEvidence": {"email": proof, "phone": [proof]}},
            {"id": "unlinked", "name": "Unlinked Organization", "contact": contact, "evidenceSources": [official]},
            {"id": "preferred", "name": "Preferred Organization", "contact": contact,
             "email": "preferred@example.org", "evidenceSources": [official],
             "fieldEvidence": {"email": proof, "phone": {"url": "https://elsewhere.org/", "checkedAt": "2026-12-04"}}},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            country = data / "countries" / "gb"
            country.mkdir(parents=True)
            (data / "global.json").write_text(json.dumps({"countries": [{"iso2": "gb", "name": {"en": "UK"}}]}))
            (country / "organizations.json").write_text(json.dumps({"organizations": records}))
            with patch.object(profiles, "ROOT", root), patch.object(profiles, "DATA", data):
                profiles.main()
            pages = {row["id"]: (root / "countries" / "gb" / "organizations" / (row["id"]+".html")).read_text()
                     for row in records}
        def entity(page):
            data = page.split('<script type="application/ld+json">', 1)[1].split('</script>', 1)[0]
            return next(row for row in json.loads(data)["@graph"] if row.get("@id", "").endswith("#entity"))
        self.assertIn('href="mailto:office@example.org"', pages["verified"])
        self.assertIn('href="tel:+44 1234 567890"', pages["verified"])
        self.assertEqual(entity(pages["verified"])["email"], contact["email"])
        self.assertEqual(entity(pages["verified"])["contactPoint"]["telephone"], contact["phone"])
        self.assertNotIn(contact["email"], pages["unlinked"])
        self.assertNotIn(contact["phone"], pages["unlinked"])
        self.assertNotIn("contactPoint", entity(pages["unlinked"]))
        self.assertIn('href="mailto:preferred@example.org"', pages["preferred"])
        self.assertNotIn(contact["email"], pages["preferred"])
        self.assertNotIn(contact["phone"], pages["preferred"])
