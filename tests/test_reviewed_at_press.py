import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from update_articles import merge_reviewed, press_key, read_reviewed


class ReviewedAustriaPressTests(unittest.TestCase):
    def test_curated_rows_are_first_and_never_use_discovery_allowance(self):
        vetted={"url":"https://rolunk.at/magazin/a/","title":"Reviewed"}
        scraped=[
            {"url":"http://www.rolunk.at/magazin/a?utm_source=newsletter#top","title":"Weak match"},
            {"url":"https://rolunk.at/magazin/a/?edition=2","title":"Different edition"},
            {"url":"https://rolunk.at/magazin/b","title":"Second article"},
        ]
        self.assertEqual(merge_reviewed([vetted],scraped,1),[vetted,scraped[1]])
        self.assertEqual(merge_reviewed([vetted],[],0),[vetted])
        self.assertIsNone(press_key("javascript:alert(1)"))

    def test_seed_and_published_mirror_cover_exact_entities(self):
        data=ROOT/"data"
        orgs=json.loads((data/"organizations.json").read_text())["organizations"]
        reviewed=read_reviewed(x["id"] for x in orgs)
        main=json.loads((data/"articles.json").read_text())["articles"]
        mirror=json.loads((data/"countries/at/articles.json").read_text())["articles"]
        self.assertEqual(set(reviewed),{"svung","amaped","umiz","radio-mora","haus-der-volksgruppen-oberwart","meok-graz",
            "barka-nepdalkor","szivarvany-gyermektanc","collegium-hungaricum-konyvtar",
            "becsi-magyar-munkasegylet","kicsi-svung","gimi-svung"})
        for entity,rows in reviewed.items():
            self.assertEqual(main[entity][:len(rows)],rows)
            self.assertEqual(mirror[entity][:len(rows)],rows)
