"""The Austria field guide does not create directory records or live events."""
import json
import importlib.util
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
SPEC=importlib.util.spec_from_file_location("generate_country_pages",ROOT/"scripts/generate_country_pages.py")
GEN=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GEN)

class BurgenlandGuideTests(unittest.TestCase):
    def test_exact_offices_and_reference_types(self):
        doc=json.loads((ROOT/"data/at-burgenland-service-guide.json").read_text())
        self.assertEqual(len(doc["cards"]),4)
        municipal=doc["cards"][0]
        self.assertEqual(municipal["id"],"magyar-ugyintezes")
        self.assertEqual([urlsplit(x["url"]).hostname for x in municipal["links"]],
            ["www.oberpullendorf.gv.at","www.oberwart.gv.at","www.unterwart.at","www.gemeinde-rotenturm.at","ris.bka.gv.at","ris.bka.gv.at"])
        self.assertTrue(all(x["url"].startswith("https://") for c in doc["cards"] for x in c["links"]))
        self.assertIn("archívum",doc["cards"][3]["kind"])
        self.assertNotIn("organizationId",json.dumps(doc))

    def test_rendered_guide_is_austrias_only_and_outside_directory_grids(self):
        at=(ROOT/"countries/at/index.html").read_text()
        de=(ROOT/"countries/de/index.html").read_text()
        nav = at.split('<header class="topbar">', 1)[1].split('</header>', 1)[0]
        self.assertNotIn('burgenland-szolgaltatasok', nav)
        map_section = at.split('<section id="terkep"', 1)[1].split('</section>', 1)[0]
        self.assertIn('href="#burgenland-szolgaltatasok"', map_section)
        self.assertEqual(at.count('href="#burgenland-szolgaltatasok"'),1)
        self.assertIn('aria-labelledby="burgenland-guide-title"',at)
        self.assertIn("nem külön önkormányzat",at)
        self.assertNotIn("burgenland-szolgaltatasok",de)
        self.assertGreater(at.index('id="burgenland-szolgaltatasok"'),at.index('id="countryEventGrid"'))
