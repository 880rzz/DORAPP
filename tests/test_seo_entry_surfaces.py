"""Public discovery, entity and consent leak guardrails."""
import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.diaszporaterkep.hu"
BMI = "https://programvalaszto.magyariskola.at/"
SITEMAP = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class SeoEntrySurfaces(unittest.TestCase):
    def test_sitemap_only_indexable_visitor_pages(self):
        rows = ET.parse(ROOT / "sitemap.xml").getroot().findall("s:url", SITEMAP)
        seen = set()
        for row in rows:
            url = row.findtext("s:loc", namespaces=SITEMAP)
            path = unquote(urlsplit(url).path)
            with self.subTest(path=path):
                self.assertNotIn(path, seen)
                seen.add(path)
                self.assertTrue(path.endswith(("/", ".html")))
                file = ROOT / (path.lstrip("/") + ("index.html" if path.endswith("/") else ""))
                page = file.read_text(encoding="utf-8")
                self.assertNotRegex(page, r'<meta name="robots" content="[^"]*noindex')
                canonical = re.search(r'<link rel="canonical" href="([^"]+)', page).group(1)
                self.assertEqual(unquote(canonical), unquote(url))

    def test_home_and_machine_graphs_use_the_same_dataset_and_site(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        raw = re.search(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', home, re.S).group(1)
        home_nodes = {x["@id"]: x for x in json.loads(raw)["@graph"]}
        machine = json.loads((ROOT / "entity.jsonld").read_text(encoding="utf-8"))
        machine_nodes = {x["@id"]: x for x in machine["@graph"]}
        page = home_nodes[BASE + "/#page"]
        self.assertNotIn("license", page)
        self.assertEqual(page["mainEntity"]["@id"], BASE + "/#global-dataset")
        for ident in (BASE + "/#website", BASE + "/#global-dataset", BASE + "/#publisher", BASE + "/#creator"):
            self.assertEqual(home_nodes[ident]["name"], machine_nodes[ident]["name"])
        for node in machine_nodes.values():
            for asset in node.get("distribution", []):
                self.assertEqual(asset["encodingFormat"], "application/json")
                file = ROOT / urlsplit(asset["contentUrl"]).path.lstrip("/")
                self.assertTrue(file.is_file())
                json.loads(file.read_text(encoding="utf-8"))
        self.assertIn('href="' + BMI + '"', home)
        self.assertIn(BMI, page["significantLink"])
        entry = json.loads((ROOT / "ai-entry.json").read_text(encoding="utf-8"))
        self.assertEqual(entry["relatedResources"]["viennaFamilyPrograms"]["url"], BMI)
        self.assertIn(BMI, (ROOT / "llms.txt").read_text(encoding="utf-8"))

    def test_publisher_affiliation_and_contact_match_the_public_notice(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        schema = re.search(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', home, re.S).group(1)
        graph = json.loads((ROOT / "entity.jsonld").read_text(encoding="utf-8"))
        entry = json.loads((ROOT / "ai-entry.json").read_text(encoding="utf-8"))
        home_pub, machine_pub = (
            next(n for n in source["@graph"] if n["@id"] == BASE + "/#publisher")
            for source in (json.loads(schema), graph)
        )
        self.assertEqual(home_pub["sameAs"], "https://www.ukkv.at/#ukkv")
        self.assertEqual(home_pub["sameAs"], machine_pub["sameAs"])
        self.assertEqual(home_pub["sameAs"], entry["publisher"]["entityId"])
        self.assertEqual(entry["publisher"]["organizationStatus"], "in-formation")
        self.assertNotIn("identifier", machine_pub)
        self.assertNotIn("taxID", machine_pub)
        self.assertEqual(home_pub["contactPoint"], machine_pub["contactPoint"])
        self.assertEqual(home_pub["address"], machine_pub["address"])
        self.assertEqual(home_pub["contactPoint"]["email"], entry["editorialContact"]["email"])
        self.assertEqual(home_pub["contactPoint"]["url"], entry["editorialContact"]["submissionGuide"])
        for file in ("index.html", "impresszum.html", "bekuldes/index.html"):
            html = (ROOT / file).read_text(encoding="utf-8")
            self.assertIn('href="mailto:dor@ukkv.at"', html)
            self.assertNotIn("marketing@kozpontiszovetseg.at", html)
        notice = (ROOT / "impresszum.html").read_text(encoding="utf-8")
        self.assertIn('id="adatkezelok"', notice)
        self.assertNotIn("079797621", notice)

    def test_project_identity_is_visible_and_consistent(self):
        full = "Diaszpóra Ökoszisztéma Rendszer"
        aliases = ["DÖR", "DORAPP", "Diaszpóra Térkép"]
        for file in ("index.html", "impresszum.html", "forrasok.html", "adatminoseg.html"):
            with self.subTest(file=file):
                html = (ROOT / file).read_text(encoding="utf-8")
                footer = html.split("<footer>", 1)[1].split("</footer>", 1)[0]
                self.assertIn("DÖR – " + full, footer)
        for file in ("llms.txt", "ai.txt"):
            self.assertIn(full, (ROOT / file).read_text(encoding="utf-8"))
        entry = json.loads((ROOT / "ai-entry.json").read_text(encoding="utf-8"))
        self.assertEqual(entry["projectName"], full)
        self.assertEqual(entry["alternateNames"], aliases)
        self.assertEqual(entry["privacyNotice"], BASE + "/impresszum.html#adatvedelem")
        graph = json.loads((ROOT / "entity.jsonld").read_text(encoding="utf-8"))
        site = next(n for n in graph["@graph"] if n["@id"] == BASE + "/#website")
        self.assertEqual(site["name"], full)
        self.assertEqual(site["alternateName"], aliases)
        self.assertEqual(site["publisher"]["@id"], BASE + "/#publisher")
