import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import pages_release


class PagesReleaseTests(unittest.TestCase):
    def snapshots(self, comparison):
        def fake(repo,path):
            if path.startswith("deployments?"):
                return [{"id":4,"sha":"pending"},{"id":3,"sha":"published"},{"id":2,"sha":"published"},{"id":1,"sha":"older"}]
            if path.startswith("deployments/4/"):
                return [{"state":"in_progress"}]
            if path.startswith("deployments/"):
                return [{"state":"success"}]
            if path=="compare/expected...published":
                return {"status":comparison}
            raise AssertionError(path)
        return fake

    def test_waits_until_requested_build_is_in_a_successful_deployment(self):
        with patch.object(pages_release,"api",self.snapshots("behind")):
            self.assertIsNone(pages_release.published_pair("owner/repo","expected"))
        with patch.object(pages_release,"api",self.snapshots("ahead")):
            self.assertEqual(pages_release.published_pair("owner/repo","expected"),("published","older"))


if __name__=="__main__":
    unittest.main()
