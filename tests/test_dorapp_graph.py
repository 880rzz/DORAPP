"""Regression fixtures for the offline typed DÖR profile graph."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_dorapp_graph import audit, can_find_org

SITE = "https://www.diaszporaterkep.hu"
BUILD_TIME = datetime(2026, 12, 4, tzinfo=timezone.utc)
START = "2026-12-10T18:00+01:00"


class GraphTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.us = {"iso2": "us", "name": {"en": "USA"}, "route": "countries/us/", "researchStatus": "reviewed"}
        self.de = {"iso2": "de", "name": {"en": "Germany"}, "route": "countries/de/", "researchStatus": "researching"}
        self.org = {"id": "academy", "name": "Academy Organization", "country": "us", "scope": "national",
                    "memberships": [{"umbrellaId": "external-group", "url": "https://example.test/association"}]}
        self.school = {"id": "academy", "name": "Academy School", "country": "us", "operatorId": "academy"}
        self.event = {"id": "festive-program", "name": "Program", "startDate": START, "city": "Berlin"}
        self.write("data/global.json", {"countries": [self.us, self.de]})
        self.write("data/countries/us/organizations.json", {"organizations": [self.org]})
        self.write("data/countries/us/education.json", {"institutions": [self.school]})
        self.write("data/countries/de/events.json", {"events": [self.event]})
        self.write("data/global-events.json", {"count": 0, "events": [], "generatedAt": BUILD_TIME.isoformat()})
        for row in (self.us, self.de):
            self.write(f"{row['route']}index.html", self.page(row["route"]))
        self.write("countries/us/organizations/academy.html", self.page("countries/us/organizations/academy.html",
                   entity={"areaServed": {"@type": "Country", "name": "USA"}}))
        self.write("countries/us/education/academy.html", self.page("countries/us/education/academy.html", entity={}))
        self.write("countries/de/events/festive-program.html", self.page("countries/de/events/festive-program.html"))
        self.search_rows = [
            self.result("country", "us", "us", "USA", "countries/us/", ready=True, researchStatus="reviewed"),
            self.result("country", "de", "de", "Germany", "countries/de/", ready=False, researchStatus="researching"),
            self.result("organization", "us", "academy", "Academy Organization", "countries/us/organizations/academy.html"),
            self.result("organization", "us", "academy", "Academy School", "countries/us/education/academy.html", subtype="education"),
        ]
        self.update_search()
        self.write("sitemap.xml", f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                   f'<url><loc>{SITE}/countries/us/</loc></url></urlset>')

    def page(self, route, *, entity=None, alias_target=None):
        target = alias_target or route
        graph = ""
        if entity is not None:
            graph = '<script type="application/ld+json">' + json.dumps(
                {"@graph": [{"@id": f"{SITE}/{route}#entity", **entity}]}
            ) + '</script>'
        refresh = (f'<meta name="robots" content="noindex,follow"><meta http-equiv="refresh" '
                   f'content="0;url={SITE}/{target}">') if alias_target else ""
        return f'<head><link rel="canonical" href="{SITE}/{target}">{refresh}{graph}</head>'

    def result(self, kind, iso, ident, label, href, **extras):
        return {"type": kind, "country": iso, "id": ident, "label": label, "href": href,
                "countryLabel": self.us["name"]["en"] if iso == "us" else self.de["name"]["en"],
                "search": label.lower(), **extras}

    def write(self, route, value):
        dst = self.root / route
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(json.dumps(value) if not isinstance(value, str) else value, encoding="utf-8")

    def update_search(self):
        self.write("data/global-search-index.json", {"count": len(self.search_rows), "items": self.search_rows})

    def test_typed_namespaces_and_intentional_exclusions(self):
        result = audit(self.root)
        self.assertEqual(result["summary"]["blockers"], 0)
        self.assertEqual(result["summary"]["reviewFindings"], 0)
        self.assertEqual(result["summary"]["scopeFindings"], 1)
        self.assertEqual(result["summary"]["relationCounts"]["external-memberships"], 1)
        self.assertEqual(result["summary"]["relationCounts"]["operatorId"], 1)
        self.assertEqual(result["findings"][0]["code"], "upcoming-event-excluded-by-country-status")
        self.assertEqual(result, audit(self.root))

    def test_education_search_collision_is_not_marked_as_duplicate_entity(self):
        self.search_rows.pop()
        self.update_search()
        result = audit(self.root)
        blockers = [f for f in result["findings"] if f["severity"] == "blocker"]
        self.assertEqual(blockers, [{"severity": "blocker", "code": "autocomplete-typed-id-collision",
                                     "country": "us", "kind": "education", "id": "academy"}])
        self.assertEqual(result["summary"]["inventory"]["organizations"], 1)
        self.assertEqual(result["summary"]["inventory"]["education"], 1)

    def test_explicit_scope_and_relation_target_mismatches_are_blockers(self):
        self.org["parentOrganizationId"] = "missing-parent"
        self.write("data/countries/us/organizations.json", {"organizations": [self.org]})
        self.write("countries/us/organizations/academy.html", self.page("countries/us/organizations/academy.html",
                   entity={"areaServed": {"@type": "Country", "name": "Germany"}}))
        self.search_rows[-1]["href"] = "countries/us/organizations/academy.html"
        self.update_search()
        actual = audit(self.root)["findings"]
        self.assertEqual({x["code"] for x in actual if x["severity"] == "blocker"},
                         {"missing-internal-relation-target", "invalid-published-service-scope", "autocomplete-href-mismatch"})

    def test_reviewed_alias_must_resolve_only_to_same_proven_event(self):
        self.event["organizationId"] = "events-club"
        self.event["sourceUrl"] = "https://example.test/official-calendar"
        self.write("data/countries/de/events.json", {"events": [self.event]})
        old = "téves-régi"
        target = "countries/de/events/festive-program.html"
        rule = {"id": "festive-program", "startDate": START, "city": "Berlin", "organizationId": "events-club",
                "sourceUrl": self.event["sourceUrl"]}
        self.write("data/event-aliases.json", {"de": {old: rule}})
        self.write(f"countries/de/events/{old}.html",
                   self.page(f"countries/de/events/{quote(old)}.html", alias_target=target))
        result = audit(self.root)
        self.assertEqual(result["summary"]["inventory"]["eventAliasRoutes"], 1)
        self.assertNotIn("event-alias-identity-evidence-conflict", {x["code"] for x in result["findings"]})
        rule["startDate"] = "2026-12-19"
        self.write("data/event-aliases.json", {"de": {old: rule}})
        self.write(f"countries/de/events/{old}.html", self.page(f"countries/de/events/{quote(old)}.html"))
        codes = {x["code"] for x in audit(self.root)["findings"] if x["severity"] == "blocker"}
        self.assertTrue({"event-alias-identity-evidence-conflict", "canonical-target-mismatch",
                         "event-alias-indexable", "event-alias-redirect-mismatch"}.issubset(codes))

    def test_calendar_refresh_keeps_country_gate_and_target_type(self):
        self.write("data/global-events.json", {"count": 1, "events": [{
            "country": "de", "id": "festive-program", "startDate": START,
            "href": "countries/de/events/festive-program.html",
        }], "generatedAt": BUILD_TIME.isoformat()})
        result = audit(self.root)
        self.assertIn("global-calendar-target-not-eligible",
                      {x["code"] for x in result["findings"] if x["severity"] == "blocker"})

    def test_documented_informal_organization_is_eligible_outside_reviewed_country(self):
        civic = {"id": "public-meetup", "name": "Public Meetup", "country": "de",
                 "organizationForm": "informal-public"}
        with patch("audit_dorapp_graph.has_civic_documentation", return_value=True):
            self.assertTrue(can_find_org(civic, self.de))
            self.assertFalse(can_find_org({**civic, "status": "needs-review"}, self.de))
            self.assertFalse(can_find_org({**civic, "entityClass": "activity"}, self.de))
        with patch("audit_dorapp_graph.has_civic_documentation", return_value=False):
            self.assertFalse(can_find_org(civic, self.de))
