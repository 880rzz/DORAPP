import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from global_profile_schema import profile_title, profile_snippet


class SnippetTests(unittest.TestCase):
    def test_returning_events(self):
        titles = [profile_title("Foglalkozás – Wien", "Wien", d) for d in ("2027-01-03", "2027-01-10")]
        self.assertNotEqual(*titles)
        self.assertEqual(titles[0].count("Wien"), 1)
        self.assertNotEqual(*[profile_snippet("Foglalkozás", "Ismétlődő", "Wien", d) for d in ("2027-01-03", "2027-01-10")])

    def test_different_schools(self):
        self.assertNotEqual(*[profile_snippet(s, "Heti oktatás.", "Wien") for s in ("Első", "Második")])

    def test_summary_is_word_bounded(self):
        value = profile_snippet("Iskola", "szöveg " * 100)
        self.assertLessEqual(len(value), 160)
        self.assertTrue(value.endswith("szöveg…"))
