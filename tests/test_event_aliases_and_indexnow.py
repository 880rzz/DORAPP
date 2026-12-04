import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from event_aliases import RULES, normalize_event_alias
from submit_indexnow import BASE, submission_urls, to_url


class EventAliasesAndIndexNowTests(unittest.TestCase):
    def test_scoped_verified_alias(self):
        old,rule=next(iter(RULES["at"].items()))
        event={**rule,"id":old,"name":"Misprinted title"}
        self.assertEqual(normalize_event_alias(event,"at")["id"],rule["id"])
        self.assertIs(normalize_event_alias(event,"us"),event)
        with self.assertRaises(ValueError):
            normalize_event_alias({**event,"startDate":"2027-05-16"},"at")

    def test_country_urls_unicode_and_canonical_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            paths=["countries/at/index.html","countries/at/events/Tábor.html","esemenyek/Tábor.html","data/events.json"]
            for path in paths:
                p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
            country=BASE+"/countries/at/"
            event=BASE+"/countries/at/events/T%C3%A1bor.html"
            self.assertEqual(to_url(paths[0]),country)
            self.assertEqual(to_url(paths[1]),event)
            (root/"sitemap.xml").write_text(f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{country}</loc></url><url><loc>{event}</loc></url></urlset>')
            self.assertEqual(submission_urls(root,paths),[country,event])


if __name__=="__main__":
    unittest.main()
