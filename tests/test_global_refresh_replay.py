import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from replay_global_refresh import AUSTRIA_COMMIT, replay


class GlobalRefreshReplayTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", *args], stderr=subprocess.PIPE).decode().strip()

    def commit(self, changes, author="Editor", email="editor@example.test", title="Update"):
        for path, data in changes.items():
            dest = Path(path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(data)
        self.git("add", ".")
        self.git("-c", f"user.name={author}", "-c", f"user.email={email}", "commit", "-m", title)
        return self.git("rev-parse", "HEAD")

    def scenario(self, concurrent, metadata, candidate=None):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1"}):
            where = os.getcwd()
            os.chdir(tmp)
            try:
                self.git("init", "-q")
                base = self.commit({"data/events.json": "at before", "data/countries/de/events.json": "de before", "adatminoseg.html": "old"})
                fresh = self.commit(candidate or {"data/countries/de/events.json": "de after", "adatminoseg.html": "old global candidate"})
                self.git("checkout", "--detach", base)
                latest = self.commit(concurrent, *metadata)
                success = replay(fresh, latest)
                result = [Path(p).read_text() for p in ("data/events.json", "data/countries/de/events.json", "adatminoseg.html")]
                return success, result, self.git("diff", "--cached", "--name-only")
            finally:
                os.chdir(where)

    def test_reuses_international_data_and_keeps_austrian_data(self):
        actual = self.scenario({"data/events.json": "at after", "adatminoseg.html": "new AT build"}, AUSTRIA_COMMIT)
        self.assertEqual(actual, (True, ["at after", "de after", "new AT build"], "data/countries/de/events.json"))

    def test_shared_source_conflict_falls_back_without_writes(self):
        actual = self.scenario({"data/events.json": "at after"}, AUSTRIA_COMMIT, {"data/events.json": "global edited AT"})
        self.assertEqual(actual, (False, ["at after", "de before", "old"], ""))

    def test_human_change_and_script_change_require_full_rebuild(self):
        for changes, meta in (
            ({"data/events.json": "manual"}, ("Editor", "editor@example.test", "Manual")),
            ({"scripts/update_country_events.py": "changed"}, AUSTRIA_COMMIT),
        ):
            with self.subTest(changes=changes):
                success, _, staged = self.scenario(changes, meta)
                self.assertFalse(success)
                self.assertEqual(staged, "")
