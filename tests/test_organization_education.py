"""Regression tests for the Austrian organization-to-education links."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from organization_education import education_by_organization, profile_education_section


class EducationLinksTests(unittest.TestCase):
    def row(self, **updates):
        return {
            "id": "test-course", "name": 'A & B <műhely>', "city": "Wien",
            "sourceUrl": "https://example.org/programs", "parentOrganizationId": "org-a",
            **updates,
        }

    def test_only_explicit_verified_public_links(self):
        rows = education_by_organization([
            self.row(),
            self.row(),
            self.row(id="unlinked", name="org-a", parentOrganizationId=None),
            self.row(id="no-source", sourceUrl=None),
            self.row(id="private-course", status="candidate"),
            self.row(id="../bad-path"),
            self.row(id="second-course", operatorId="org-b"),
        ])
        self.assertEqual([x["id"] for x in rows["org-a"]], ["test-course"])
        self.assertEqual([x["id"] for x in rows["org-b"]], ["second-course"])
        html = profile_education_section(rows["org-a"])
        self.assertIn('href="https://www.diaszporaterkep.hu/countries/at/education/test-course.html"', html)
        self.assertIn("A &amp; B &lt;műhely&gt;", html)
        self.assertIn("Wien", html)
        self.assertNotIn("second-course", html)
        self.assertEqual(profile_education_section([]), "")

    def test_austrian_catalog_has_canonical_targets_for_linked_programs(self):
        orgs = json.loads((ROOT / "data/organizations.json").read_text(encoding="utf-8"))["organizations"]
        education = json.loads((ROOT / "data/education.json").read_text(encoding="utf-8"))["institutions"]
        by_id = {o["id"]: o for o in orgs}
        linked = education_by_organization(education)
        self.assertIn("amaped-csicsergo", {row["id"] for row in linked["amaped"]})
        self.assertIn("bmi-baba-mama", {row["id"] for row in linked["becsi-magyar-iskola"]})
        for operator_id, rows in linked.items():
            self.assertIn(operator_id, by_id)
            output = profile_education_section(rows)
            for row in rows:
                self.assertIn(f'/countries/at/education/{row["id"]}.html"', output)


if __name__ == "__main__":
    unittest.main()
