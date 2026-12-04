"""Contract tests for the DORAPP offline self-diagnosis."""
from datetime import date
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from diagnose_dorapp import diagnose, field_evidence_status

DAY = date(2026, 12, 4)
URL = "https://example.org/authority"
SITE = "https://www.diaszporaterkep.hu"


class DiagnosticsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.org = {
            "id": "test-org", "name": "Test organization", "country": "us",
            "type": "organization", "phone": "+000 000 000",
            "email": "never-report-this@example.test",
            "profileVerifiedAt": "2026-12-01",
            "evidenceSources": [{"type": "official", "url": URL}],
            "calendarSources": [
                {"url": "https://example.org/events/2026-10", "ingestEvents": True},
                {"url": "https://example.org/events/2026-09", "ingestEvents": False},
            ],
        }
        self.event = {"id": "future-event", "name": "Event", "startDate": "2026-12-12", "sourceUrl": URL}
        self.registry = {"countryUniverseSize": 1, "countries": [{
            "iso2": "us", "researchStatus": "reviewed", "route": "countries/us/",
            "countryDataPath": "data/countries/us/", "counts": {
                "entities": 1, "organizations": 1, "activities": 0, "events": 1, "education": 0,
            },
        }]}
        self.write("data/global.json", self.registry)
        self.write("data/countries/datasets.json", {"us": ["events.json", "organizations.json"]})
        self.write("data/global-search-index.json", {"items": [{"type": "country", "country": "us"}]})
        self.write("data/countries/us/organizations.json", {"organizations": [self.org]})
        self.write("data/countries/us/events.json", {"events": [self.event]})
        self.write("data/global-events.json", {"count": 1, "events": [{
            "id": "future-event", "country": "us", "startDate": self.event["startDate"], "href": "countries/us/events/future-event.html",
        }]})
        self.write("data/link-audit.json", {"externalResults": [{"url": URL, "status": "not-found"}]})
        self.write("data/countries/us/event-source-health.json", {"sources": [{
            "status": "partial", "detailCandidatesFound": 15, "detailPagesAttempted": 12,
            "detailIssues": {"detail-budget": 3},
        }]})
        self.write("countries/us/index.html", '<html lang="hu"><h1>USA</h1></html>')
        profiles = ("countries/us/organizations/test-org.html", "countries/us/events/future-event.html")
        for path in profiles:
            self.write(path, self.profile(path))
        self.write("impresszum.html", '<html lang="hu"><main id="adatvedelem"></main></html>')
        self.write("sitemap.xml", '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                   + "".join(f"<url><loc>{SITE}/{path}</loc></url>" for path in profiles) + "</urlset>")

    def profile(self, path):
        public = f"{SITE}/{path}"
        graph = {"@graph": [{"@id": public + "#page"}, {"@id": SITE + "/#publisher"}, {"@type": "BreadcrumbList"}]}
        return (
            f'<html lang="hu"><head><title>{path}</title><meta name="description" content="Description">'
            f'<link rel="canonical" href="{public}"><script type="application/ld+json">{json.dumps(graph)}</script>'
            '</head><body><h1>Title</h1><a href="/impresszum.html#adatvedelem">Privacy</a></body></html>'
        )

    def write(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value) if not isinstance(value, str) else value, encoding="utf-8")

    def test_population_does_not_equal_field_verification(self):
        r = diagnose(self.root, DAY)
        self.assertEqual(r["summary"]["blockers"], 0)
        org = next(x for x in r["recordAudit"] if x["dataset"] == "organizations")
        self.assertEqual(org["profileEvidence"], "recognized-profile-source-recorded")
        self.assertEqual(org["fields"]["email"], "present-without-field-evidence")
        self.assertEqual(org["fields"]["address"], "missing")
        event = next(x for x in r["recordAudit"] if x["dataset"] == "events")
        self.assertEqual(event["fields"]["country"], "dataset-context-only")
        self.assertNotIn(self.org["email"], json.dumps(r))
        self.assertNotIn(URL, json.dumps(r))
        self.assertEqual([x["code"] for x in r["issues"]].count("past-month-automatic-calendar"), 1)
        self.assertIn("all-citations-reported-not-found", [x["code"] for x in r["issues"]])
        self.assertEqual(r["sourceHealth"]["eventDetailIssueCounts"]["detail-budget"], 3)
        self.assertEqual(r, diagnose(self.root, DAY))

    def test_new_and_bad_field_evidence_remain_distinct(self):
        self.org["fieldEvidence"] = {
            "email": {"url": "https://independent.example.org/evidence", "checkedAt": "2026-11-30"},
            "phone": [{"url": URL, "checkedAt": "2026-05-01"}],
            "name": [{"url": "javascript:alert(1)", "checkedAt": "2026-12-01"}],
            "type": [{"url": URL, "checkedAt": "2027-01-01"}],
        }
        self.write("data/countries/us/organizations.json", {"organizations": [self.org]})
        r = diagnose(self.root, DAY)
        org = next(x for x in r["recordAudit"] if x["dataset"] == "organizations")
        self.assertEqual(org["fields"]["email"], "field-evidence-recorded")
        self.assertEqual(org["fields"]["phone"], "field-evidence-stale")
        self.assertEqual(org["fields"]["name"], "invalid-field-evidence")
        self.assertEqual(org["fields"]["type"], "invalid-field-evidence")
        self.assertEqual(field_evidence_status({"fieldEvidence": {"name": []}}, "name", DAY), "invalid-field-evidence")
        self.assertEqual(r["summary"]["blockers"], 0)

    def test_structural_conflicts_are_blockers(self):
        self.org["country"] = "ca"
        self.write("data/countries/us/organizations.json", {"organizations": [self.org, self.org]})
        (self.root / "countries/us/organizations/test-org.html").unlink()
        self.write("data/countries/datasets.json", {"us": ["events.json"]})
        self.write("data/global-search-index.json", {"items": []})
        self.write("data/global-events.json", {"count": 1, "events": [{
            "id": "future-event", "country": "us", "startDate": "2026-12-20", "href": "countries/at/events/future-event.html",
        }]})
        r = diagnose(self.root, DAY)
        codes = {x["code"] for x in r["issues"] if x["severity"] == "blocker"}
        self.assertTrue({
            "country-conflicts-with-dataset", "duplicate-record-id", "missing-page",
            "dataset-manifest-mismatch", "registry-count-mismatch", "search-country-inventory-mismatch",
            "calendar-start-contradiction", "calendar-href-contradiction",
        }.issubset(codes))

    def test_unknown_external_outcome_does_not_become_not_found(self):
        self.write("data/link-audit.json", {"externalResults": [{"url": URL, "status": "rate-limited"}]})
        r = diagnose(self.root, DAY)
        self.assertNotIn("all-citations-reported-not-found", [x["code"] for x in r["issues"]])
        self.assertIn("citation-availability-needs-review", [x["code"] for x in r["issues"]])
        self.assertEqual(r["summary"]["blockers"], 0)

    def test_countries_with_no_sources_are_not_silently_removed(self):
        no_data = {"iso2": "ca", "researchStatus": "unresearched", "route": "countries/ca/",
                   "countryDataPath": "data/countries/ca/", "counts": dict.fromkeys(
                       ("entities", "organizations", "activities", "events", "education"), 0)}
        self.registry["countries"].append(no_data)
        self.registry["countryUniverseSize"] = 2
        self.write("data/global.json", self.registry)
        self.write("data/countries/datasets.json", {"us": ["events.json", "organizations.json"], "ca": []})
        self.write("data/global-search-index.json", {"items": [{"type": "country", "country": x} for x in ("us", "ca")]})
        self.write("countries/ca/index.html", '<html lang="hu"><h1>Canada</h1></html>')
        r = diagnose(self.root, DAY)
        self.assertEqual(r["summary"]["blockers"], 0)
        self.assertIn("ca", r["byCountry"])
        self.assertTrue(any(x.get("country") == "ca" and x["code"] == "no-canonical-organization-records" for x in r["issues"]))
