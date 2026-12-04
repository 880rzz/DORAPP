import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from event_time import archived, upcoming
from update_events import keep_published_archive, partition_events


class EventTimeTests(unittest.TestCase):
    def test_expiry_and_date_only(self):
        now=datetime(2026,12,4,12,tzinfo=timezone.utc)
        self.assertTrue(upcoming("2026-12-04",now=now))
        self.assertFalse(upcoming("2026-12-03",now=now))
        self.assertFalse(upcoming("2026-12-04T12:30:00+01:00",now=now))
        self.assertTrue(upcoming("2026-12-04T12:30:00+01:00","2026-12-04T13:30:00+01:00",now=now))
        self.assertFalse(upcoming("2026-02-31",now=now))
        self.assertFalse(archived("not a date",now=now))

    def test_previously_published_archive_remains_even_when_not_reimported(self):
        previous=[{"id":"archive","startDate":"2001-01-01"},{"id":"not-imported-future","startDate":"2099-01-01"}]
        new=[{"id":"new","startDate":"2099-01-01"}]
        retained=keep_published_archive(new,previous)
        self.assertEqual([x["id"] for x in retained],["new","archive"])
        active, archive=partition_events(retained)
        self.assertEqual([x["id"] for x in active],["new"])
        self.assertEqual([x["id"] for x in archive],["archive"])
        self.assertEqual(partition_events(active,archive),(active,archive))


if __name__ == "__main__":
    unittest.main()
