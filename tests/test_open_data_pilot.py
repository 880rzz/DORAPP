import csv
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class OpenDataPilotTest(unittest.TestCase):
    def test_build_replays_and_projected_files_only_have_public_fields(self):
        subprocess.run([sys.executable, "open-data/build.py", "--check"], cwd=ROOT, check=True)
        path = ROOT / "open-data/v1"
        data = json.loads((path / "austria-organizations.json").read_text(encoding="utf-8"))
        self.assertEqual(data["scope"], "curated-pilot")
        self.assertEqual(data["license"], "https://creativecommons.org/licenses/by/4.0/")
        with (path / "austria-organizations.csv").open(newline="", encoding="utf-8") as handle:
            csv_rows = list(csv.DictReader(handle))
        self.assertEqual(len(data["organizations"]), len(csv_rows))
        self.assertTrue(csv_rows)
        for obj, row in zip(data["organizations"], csv_rows):
            self.assertEqual(set(obj), {"id","country","name","city","region","sourceUrl","profileUrl"})
            self.assertEqual(set(row), set(obj) | {"releasedOn","license","attribution"})
            self.assertEqual(obj, {key:row[key] for key in obj})
            profile = obj["profileUrl"].removeprefix("https://www.diaszporaterkep.hu/")
            self.assertTrue((ROOT / profile).is_file())
