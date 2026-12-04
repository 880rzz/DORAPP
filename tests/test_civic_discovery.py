import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0,str(SCRIPTS))
from discover_civic_initiatives import discover, parse_rss, query_plan


class CivicDiscoveryTests(unittest.TestCase):
    def test_candidate_remains_lead_and_multiple_lanes_dedupe(self):
        xml = b'<rss><channel><item><title>Hungarian community meetup</title><link>https://news.google.com/rss/articles/ABC</link><source>Local Library</source></item></channel></rss>'
        def reader(query, lang, market):
            if lang=="de":
                raise TimeoutError()
            return xml
        result=discover({"countries":[{"iso2":"at","name":{"en":"Austria","hu":"Ausztria"}}]},["at","at","xx"],"2026-12-04",reader)
        self.assertEqual(result["countriesAttempted"],["at"])
        self.assertEqual(len(result["candidates"]),1)
        self.assertEqual(result["candidates"][0]["lanes"],["formal","civic"])
        self.assertEqual(result["candidates"][0]["status"],"lead-only")
        self.assertEqual(result["queryChecks"][-1]["status"],"source-unavailable")
        self.assertNotIn("organizations",result)

    def test_non_matches_and_non_provider_redirects_are_not_collected(self):
        xml = b'<rss><channel><item><title>Hungarian group</title><link>https://other.invalid/private</link></item><item><title>Generic sports headline</title><link>https://news.google.com/rss/articles/DEF</link></item></channel></rss>'
        self.assertEqual(parse_rss(xml),[])
        self.assertEqual(len(query_plan({"iso2":"gb","name":{"en":"United Kingdom"}})),3)

    def test_output_inside_publish_tree_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable,str(SCRIPTS/"discover_civic_initiatives.py"),
                                     "--root",tmp,"--output",tmp+"/candidate.json"],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("external output path",result.stderr)

    def test_typed_records_with_same_id_both_get_search_routes(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"scripts").mkdir()
            data=root/"data"
            country_dir=data/"countries"/"us"
            country_dir.mkdir(parents=True)
            (data/"global.json").write_text(json.dumps({"countries":[{"iso2":"us","researchStatus":"reviewed"}]}))
            row={"id":"same","name":"Same","city":"Test"}
            (country_dir/"organizations.json").write_text(json.dumps({"organizations":[row]}))
            (country_dir/"education.json").write_text(json.dumps({"institutions":[row]}))
            script=root/"scripts"/"generate_global_search_index.py"
            shutil.copyfile(SCRIPTS/script.name,script)
            subprocess.run([sys.executable,str(script)],env={**os.environ,"PYTHONPATH":str(SCRIPTS)},check=True,capture_output=True)
            index=json.loads((data/"global-search-index.json").read_text())
            self.assertEqual({i["href"] for i in index["items"] if i["id"]=="same"},
                             {"countries/us/organizations/same.html","countries/us/education/same.html"})
