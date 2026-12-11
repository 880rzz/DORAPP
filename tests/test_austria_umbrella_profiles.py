import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from umbrella_profiles import austria_scout_roster, schema_member_of, umbrella_sections


class AustriaUmbrellaProfilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((ROOT / "data/organizations.json").read_text())
        cls.data = data
        cls.rows = {x["id"]: x for x in data["organizations"] if x.get("entityClass") != "activity"}
        cls.umbrellas = {x["id"]: x for x in data["umbrellaOrganizations"]}

    def render(self, identifier):
        return umbrella_sections(self.rows[identifier], self.rows, self.umbrellas)

    def test_no_empty_umbrella_section_for_unaffiliated_profiles(self):
        for row in self.rows.values():
            if row.get("memberships") or row["id"] in self.umbrellas:
                continue
            self.assertEqual(self.render(row["id"]), "", row["id"])

    def test_reverse_roster_matches_audited_memberships(self):
        central = self.render("kozponti-szovetseg")
        table = self.render("kerekasztal")
        self.assertEqual(central.count("<li>"), 29)
        self.assertEqual(table.count("<li>"), 19)
        self.assertIn("megfigyelőként dokumentált", table)
        self.assertNotIn("fuggetlen-magyar-csucsszervezet.html", table)

    def test_legacy_and_canonical_routes_share_exact_links_and_sources(self):
        scouting = self.render("cserkesz-72")
        self.assertIn('href="kozponti-szovetseg.html#tagszervezetek"', scouting)
        self.assertIn("https://www.kozpontiszovetseg.at/tagszervezetek", scouting)
        self.assertIn("https://www.cserkesz.eu/rolunk/", scouting)
        church = self.render("katolikus-wien")
        self.assertIn('id="ernyoszervezet"', church)
        self.assertIn('id="egyhazi-kapcsolat"', church)
        self.assertEqual(schema_member_of(self.rows["katolikus-wien"], self.umbrellas), [])
        self.assertNotIn('id="ernyoszervezet"', self.render("oriszigeti-evangelikus"))

    def test_scout_links_distinguish_umbrella_levels_without_counting_a_new_group(self):
        roster = austria_scout_roster(self.data)
        self.assertIn('id="cserkeszhalozat"', roster)
        district, federation = roster.split("Szövetségi tagság igazolt")
        for identifier in ("cserkesz-72", "cserkesz-79", "cserkesz-80"):
            self.assertIn(f"organizations/{identifier}.html", district)
        self.assertNotIn("burgenlandi-magyar-cserkeszet.html", district)
        self.assertIn("burgenlandi-magyar-cserkeszet.html", federation)
        entities = schema_member_of(self.rows["burgenlandi-magyar-cserkeszet"], self.umbrellas)
        self.assertEqual(entities[0]["name"], "Külföldi Magyar Cserkészszövetség")
        self.assertNotIn("kmcssz", self.rows)
