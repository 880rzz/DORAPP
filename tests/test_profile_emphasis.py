import re
import sys
import unittest
from html import escape, unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from profile_emphasis import profile_emphasis


class ProfileEmphasisTest(unittest.TestCase):
    def test_exact_plain_content_and_semantic_priority(self):
        text = "Bécs központjában 2027. január 10-én 6–12 éveseknek szerveznek foglalkozást. Előzetes regisztráció szükséges."
        rendered = profile_emphasis(text, {"city": "Bécs"})
        self.assertIn('<strong class="profile-key">2027. január 10</strong>', rendered)
        self.assertIn('<strong class="profile-key">6–12 éveseknek</strong>', rendered)
        self.assertEqual(rendered.count('<strong class="profile-key">'), 2)
        self.assertEqual(unescape(re.sub(r'</?strong(?: class="profile-key")?>', '', rendered)), text)

    def test_metadata_remains_external_and_html_input_is_plain(self):
        text = 'Bécs & "Graz" <a href="/veszely">regisztráció</a> <script>alert(1)</script>'
        self.assertEqual(profile_emphasis(text, {"city": "Bécs"}), escape(text))

    def test_word_boundaries_and_url_protection(self):
        text = "Az álbécsiek oldalán, https://example.com/Bécs-csoport útvonalon található az adat, nem a hosszabb Bécsben szóban."
        self.assertEqual(profile_emphasis(text, {"city": "Bécs"}), escape(text))

    def test_historical_dates_and_repeated_values(self):
        text = "A működés 1956-ban kezdődött; 1956-ban tartották az első találkozót Bécs városában is."
        rendered = profile_emphasis(text, history=True)
        self.assertEqual(rendered.count('<strong class="profile-key">1956-ban</strong>'), 1)
        self.assertFalse(profile_emphasis(text).count("<strong"))

    def test_time_range_not_split(self):
        text = "A helyszín ajtaja 09:00–12:30 között lesz nyitva a jelentkező látogatóknak."
        self.assertIn(">09:00–12:30</strong>", profile_emphasis(text))

    def test_no_forced_bolding(self):
        self.assertEqual(profile_emphasis("Rövid ismertető"), "Rövid ismertető")
        self.assertEqual(profile_emphasis("Ez a szöveg nem tartalmaz olyan részletet, amelyet ki kellene emelni."),
                         "Ez a szöveg nem tartalmaz olyan részletet, amelyet ki kellene emelni.")
