"""Contract tests for the two generated public discovery feeds."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class GlobalDiscoveryFieldsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        # Copy isolated scripts. Never build over the checkout's generated feeds.
        for script in ("generate_global_search_index.py", "generate_global_calendar.py",
                       "event_time.py", "validate_civic_records.py",
                       "validate_field_evidence.py", "search_public_fields.py", "public_education.py"):
            shutil.copyfile(SCRIPTS / script, scripts / script)
        self.write("global.json", {"countries": [
            {"iso2": "at", "name": {"hu": "Ausztria"}, "researchStatus": "reviewed"},
            {"iso2": "de", "name": {"hu": "Németország"}, "researchStatus": "researching"},
        ]})
        self.write("organizations.json", {"categoryDefinitions": [
            {"id": "oktatas", "label": "Oktatási szervezet"},
        ]})
        self.write("events.json", {"programCategoryDefinitions": [
            {"id": "gyermek", "label": "Gyermekprogram"}, {"id": "zene", "label": "Zene"},
        ]})
        evidence = [{"type": "official", "url": "https://example.org/about"}]
        private = {"email": "wrong@example.org", "phone": "+123456789",
                   "contact": {"name": "Privát Kapcsolattartó", "address": "Titkos köz 45 9090"}}
        self.write("countries/at/organizations.json", {"organizations": [
            {"id": "school", "name": "Bécsi Magyar Iskola", "type": "school", "city": "Wien",
             "entityClass": "institution", "categories": ["oktatas"], "aliases": ["BMI"],
             "address": "Schwedenplatz 2, 1010 Wien", "evidenceSources": evidence,
             "serviceLocations": [
                 {"city": "Baden", "label": "Tanítás", "address": "Nyilvános terem, 2500 Baden"},
                 {"city": "Melk", "label": "Private", "address": "Titkos köz 91", "private": True},
             ], **private},
            {"id": "club", "name": "Szervezet", "city": "Wien", "address": "Minta utca 17, 1030 Wien",
             "entityClass": "organization", "evidenceSources": evidence, **private},
            {"id": "candidate", "name": "Tiltott", "status": "needs-review"},
        ]})
        self.write("countries/at/education.json", {"institutions": [
            {"id": "education-candidate", "name": "Tiltott iskola", "status": "candidate"},
        ]})
        self.write("countries/at/events.json", {"events": [
            {"id": "concert", "name": "Koncert", "city": "Wien", "startDate": "2099-12-03",
             "programCategories": ["zene", "gyermek"], "venue": "Nyilvános helyszín",
             "address": "Schwedenplatz\\, 2\\, 1010 Wien", "sourceUrl": "https://example.org/concert",
             "organizerId": "school"},
            {"id": "online", "name": "Online beszélgetés", "city": "Wien", "startDate": "2099-12-03",
             "programCategories": ["gyermek"], "attendanceMode": "https://schema.org/OnlineEventAttendanceMode",
             "venue": "https://example.org/meeting", "address": "Privát Tér 99", "sourceUrl": "https://example.org/event"},
            {"id": "past", "name": "Elmúlt program", "city": "Wien", "startDate": "2000-12-03"},
        ]})
        self.write("countries/de/events.json", {"events": [
            {"id": "not-published", "name": "Kutatás alatt", "city": "Berlin", "startDate": "2099-12-03"},
        ]})

    def write(self, name, data):
        file = self.root / "data" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def build(self, script, name):
        subprocess.run([sys.executable, str(self.root / "scripts" / (script + ".py"))],
                       check=True, stdout=subprocess.DEVNULL)
        return json.loads((self.root / "data" / name).read_text(encoding="utf-8"))

    def test_search_has_canonical_categories_and_public_locations_only(self):
        data = self.build("generate_global_search_index", "global-search-index.json")
        rows = {row["id"]: row for row in data["items"]}
        school = rows["school"]
        self.assertEqual(["oktatas"], school["categoryIds"])
        self.assertEqual(["Oktatási szervezet"], school["categories"])
        self.assertIn("bmi", school["search"])
        self.assertIn("1010 wien", school["search"])
        self.assertIn("2500 baden", school["search"])
        self.assertEqual(["Baden"], school["serviceCities"])
        self.assertNotIn("addresses", rows["club"])
        self.assertEqual(["Zene", "Gyermekprogram"], rows["concert"]["categories"])
        text = json.dumps(data, ensure_ascii=False).lower()
        for excluded in ("titkos", "wrong@example.org", "1030 wien", "kapcsolattartó",
                         "example.org/meeting", "privat ter", "education-candidate",
                         '"id": "candidate"', "not-published", '"id": "past"'):
            self.assertNotIn(excluded, text)

    def test_calendar_exposes_only_good_addresses_and_preserves_publication(self):
        data = self.build("generate_global_calendar", "global-events.json")
        rows = {row["id"]: row for row in data["events"]}
        self.assertEqual({"concert", "online"}, set(rows))
        self.assertEqual(["zene", "gyermek"], rows["concert"]["categoryIds"])
        self.assertEqual(["Zene", "Gyermekprogram"], rows["concert"]["categories"])
        self.assertEqual("Schwedenplatz, 2, 1010 Wien", rows["concert"]["address"])
        self.assertEqual("school", rows["concert"]["organizerId"])
        self.assertIsNone(rows["online"]["venue"])
        self.assertNotIn("address", rows["online"])

    def test_equivalent_calendar_rebuilds_are_byte_stable(self):
        self.build("generate_global_calendar", "global-events.json")
        file = self.root / "data" / "global-events.json"
        previous = file.read_bytes()
        self.build("generate_global_calendar", "global-events.json")
        self.assertEqual(previous, file.read_bytes())


if __name__ == "__main__":
    unittest.main()
