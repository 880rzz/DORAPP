import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_events as calendar


class EventDetailBudgetTests(unittest.TestCase):
    root = "https://example.test/events"
    org = {"id": "test"}

    def test_fragment_variants_and_self_links_do_not_spend_slots(self):
        html = ("<a href='/events#calendar'>Self</a>"
                "<a href='/events/one#description'>One</a>"
                "<a href='/events/one#booking'>Same URL</a>"
                "<a href='https://other.example/events/'>Foreign</a>")
        self.assertEqual(calendar.links(html, self.root), [self.root + "/one"])

    def test_excess_is_counted_and_seventh_event_is_read(self):
        html = "".join(f"<a href='/events/{i}'>Event</a>" for i in range(1, 16))
        def collect(url, *_):
            if url == self.root:
                return [], calendar.links(html, url), "text/html"
            if url.endswith("/7"):
                return [{"id": "event-seven", "name": "Seven", "startDate": "2099-01-01"}], [], "text/html"
            return [], [], "text/html"
        with patch.object(calendar, "collect_page", side_effect=collect):
            row, events = calendar.audit_calendar_source(self.org, {"url": self.root})
        self.assertEqual([x["id"] for x in events], ["event-seven"])
        self.assertEqual(row["detailCandidatesFound"], 15)
        self.assertEqual(row["detailPagesAttempted"], 12)
        self.assertEqual(row["detailIssues"], {"detail-budget": 3})
        self.assertEqual(row["status"], "partial")

    def test_listing_navigation_does_not_displace_an_event_detail(self):
        candidates = [self.root + f"/page/{i}/" for i in range(1, 13)]
        detail = "https://example.test/de/event/future-program/"
        def collect(url, *_):
            if url == self.root:
                return [], candidates + [detail], "text/html"
            if url == detail:
                return [{"id": "future-detail", "name": "A program", "startDate": "2099-01-01"}], [], "text/html"
            return [], [], "text/html"
        with patch.object(calendar, "collect_page", side_effect=collect) as mocked:
            row, events = calendar.audit_calendar_source(self.org, {"url": self.root})
        self.assertEqual(mocked.call_args_list[1].args[0], detail)
        self.assertEqual([x["id"] for x in events], ["future-detail"])
        self.assertEqual(row["detailPagesAttempted"], 12)
        self.assertEqual(row["detailIssues"], {"detail-budget": 1})
        self.assertEqual(row["status"], "partial")

    def test_rate_limit_defers_rest_instead_of_hammering_same_site(self):
        def collect(url, *_):
            if url == self.root:
                return [], [self.root + f"/{i}" for i in range(4)], "text/html"
            raise HTTPError(url, 429, "Too Many Requests", {}, None)
        with patch.object(calendar, "collect_page", side_effect=collect) as mocked:
            row, _ = calendar.audit_calendar_source(self.org, {"url": self.root})
        self.assertEqual(mocked.call_count, 2)
        self.assertEqual(row["detailIssues"], {"rate-limited": 1, "rate-limited-deferred": 3})
        self.assertEqual(row["status"], "partial")

    def test_long_retry_after_is_respected_without_an_immediate_retry(self):
        from datetime import datetime, timezone
        from email.message import Message
        now = datetime(2026, 12, 4, 14, tzinfo=timezone.utc)
        self.assertEqual(calendar.retry_delay("Fri, 04 Dec 2026 14:02:00 GMT", now), 120)
        self.assertEqual(calendar.retry_delay("90", now), 90)
        self.assertEqual(calendar.retry_delay("garbage", now), 0)
        headers = Message()
        headers["Retry-After"] = "120"
        exc = HTTPError(self.root, 429, "Too Many Requests", headers, None)
        with patch.object(calendar, "HOST_MIN_INTERVAL", 0), patch.object(calendar.urllib.request, "urlopen", side_effect=exc) as urlopen:
            with self.assertRaises(HTTPError):
                calendar.fetch(self.root)
        self.assertEqual(urlopen.call_count, 1)

    def test_calendar_assets_do_not_fill_slots_and_relative_links_use_html_base(self):
        html = ("<base href='https://example.test/'>"
                "<link rel='stylesheet' href='events/calendar.css'>"
                "<link rel='alternate' type='text/calendar' href='events/feed.ics'>"
                "<a href='events/logo.png?size=2'>Image</a>"
                "<a href='events/2026-12/item#more'>Details</a>")
        self.assertEqual(calendar.links(html, self.root + "/2026-10"),
                         [self.root + "/feed.ics", self.root + "/2026-12/item"])
        self.assertEqual(calendar.links("<base href='https://other.example/'>"
                                        "<a href='events/one'>Other site</a>", self.root), [])
