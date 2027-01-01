import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from public_education import public_education

class EducationPublication(unittest.TestCase):
    school = dict(id="school", name="School", city="Town", verifiedAt="2026-12-10",
                  evidenceSources=[dict(type="institutional", url="https://example.org/school")])

    def test_independent_of_country(self):
        self.assertTrue(public_education(self.school, False))
        self.assertTrue(public_education(self.school, True))

    def test_held_or_malformed(self):
        for changes in (dict(status="candidate"), dict(status="needs-review"), dict(name=""), dict(id=None)):
            for reviewed in (True, False):
                self.assertFalse(public_education(dict(self.school, **changes), reviewed))

    def test_unreviewed_country_needs_dated_public_source(self):
        for changes in (dict(city=""), dict(verifiedAt="invalid"), dict(verifiedAt=None),
                        dict(evidenceSources=[]), dict(evidenceSources=[dict(type="official", url="http://localhost/")]),
                        dict(evidenceSources=[dict(type="social", url="https://example.org/")])):
            self.assertFalse(public_education(dict(self.school, **changes), False))
