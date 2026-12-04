import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_country_events
import update_events


class EventSourceDetailTests(unittest.TestCase):
    root = "https://example.test/events"
    org = {"id": "test", "_entityType": "organization"}

    def fetch(self, url, *_):
        if url == self.root:
            return [], [self.root + "/busy", self.root + "/document.pdf"], "text/html"
        if url.endswith("/busy"):
            raise HTTPError(url, 429, "Too Many Requests", {}, None)
        return [], [], "application/pdf"

    def test_partial_not_reported_as_empty_calendar(self):
        with patch.object(update_events, "collect_page", side_effect=self.fetch):
            row, events = update_country_events.audit_source(self.org, {"url": self.root})
        self.assertEqual(events, [])
        self.assertEqual(row["status"], "partial")
        self.assertEqual(row["pagesChecked"], 2)
        self.assertEqual(row["detailPagesAttempted"], 2)
        self.assertEqual(row["detailIssues"], {"parser-gap": 1, "rate-limited": 1})

    def test_successful_details_still_supply_events(self):
        event = {"id": "example", "name": "Example", "startDate": "2099-01-01"}
        def collect(url, *args):
            if url == self.root:
                return [], [self.root + "/busy", self.root + "/ok"], "text/html"
            if url.endswith("/ok"):
                return [event], [], "text/html"
            return self.fetch(url, *args)
        with patch.object(update_events, "collect_page", side_effect=collect):
            row, events = update_events.audit_calendar_source(self.org, {"url": self.root}, country="at")
        self.assertEqual([e["id"] for e in events], ["example"])
        self.assertEqual(row["status"], "partial")
        self.assertEqual(row["eventsFound"], 1)

    def test_complete_source_is_not_flagged(self):
        with patch.object(update_events, "collect_page", return_value=([], [], "text/calendar")):
            row, _ = update_events.audit_calendar_source(self.org, {"url": self.root})
        self.assertEqual(row["status"], "ok-no-structured-event")
        self.assertEqual(row["detailIssues"], {})
