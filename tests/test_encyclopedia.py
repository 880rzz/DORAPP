import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from encyclopedia import encyclopedia_badge, load_registry, lookup_organization, person_link, validate_registry, wiki_article

class EncyclopediaTest(unittest.TestCase):
    def test_published_registry_has_verified_articles(self):
        registry = load_registry()
        validate_registry(registry)
        self.assertEqual({row["status"] for row in registry["people"]}, {"living", "deceased"})
        self.assertTrue(lookup_organization(registry, "at", "becsi-magyar-iskola"))
        self.assertFalse(lookup_organization(registry, "de", "becsi-magyar-iskola"))
        self.assertIn("B%C3%A1nhalmi_Norbert", person_link(registry, "at", "becsi-magyar-iskola", "Banhalmi Norbert"))
        self.assertFalse(person_link(registry, "us", "kmcssz", "Bánhalmi Norbert"))

    def test_only_exact_article_forms_get_badges(self):
        self.assertTrue(wiki_article("https://hu.wikipedia.org/wiki/B%C3%A9csi_Magyar_Iskola"))
        for bad in ("https://hu.wikipedia.org.evil.example/wiki/Foo",
                    "https://hu.wikipedia.org/wiki/Hungarians#Mention",
                    "https://hu.wikipedia.org/wiki/Category:People",
                    "https://hu.wikipedia.org/w/index.php?search=Foo",
                    "https://www.wikidata.org/wiki/Q102",
                    "https://evil@hu.wikipedia.org/wiki/Foo"):
            self.assertFalse(wiki_article(bad))
            self.assertFalse(encyclopedia_badge([bad]))
