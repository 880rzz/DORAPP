import hashlib
import io
import socket
import unittest
import urllib.error
from email.message import Message
from unittest.mock import Mock, patch

from scripts import audit_education_sites as audit


OLD = "2026-12-11T04:41:11+00:00"
NOW = "2026-12-12T04:41:11+00:00"
DOC = "https://bildung-bgld.gv.at/program.pdf"


def dns(*args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 443))]


class Response(io.BytesIO):
    def __init__(self, body, media="application/pdf", advertised=None):
        super().__init__(body)
        self.headers = Message()
        self.headers["Content-Type"] = media
        self.headers["Content-Length"] = str(len(body) if advertised is None else advertised)

    def getcode(self):
        return 200


class EducationSourceAuditTests(unittest.TestCase):
    def test_https_is_required_and_page_anchors_are_not_requests(self):
        self.assertEqual(audit.evidence_url(DOC + "#page=7"), DOC)
        for url in (None, "http://bildung-bgld.gv.at/file", "file:///etc/hosts",
                    "https://account:secret@bildung-bgld.gv.at/file", "https://bildung-bgld.gv.at:8080/file",
                    "https://127.0.0.1/file", "https://sub.localhost/file", "https://[::1]/file"):
            self.assertIsNone(audit.evidence_url(url), url)
        observer = Mock(return_value={"status": "reachable", "sha256": "test"})
        rows = audit.audit_evidence(
            [{"id": "p1", "sourceUrl": DOC + "#page=7"},
             {"id": "p2", "sourceUrl": DOC + "#page=9"},
             {"id": "p3", "website": DOC},
             {"id": "p4", "sourceUrl": "file:///fiction"}], [], NOW, observe=observer)
        observer.assert_called_once_with(DOC)
        self.assertEqual(rows["p1"], rows["p2"])
        self.assertEqual(rows["p3"]["status"], "no-source")
        self.assertEqual(rows["p4"]["status"], "unsafe-url")

    def test_public_dns_preflight_does_not_open_non_public_destinations(self):
        mixed = Mock(return_value=dns() + [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.10.8", 443))])
        opener = Mock()
        self.assertEqual(audit.evidence_observation(DOC, mixed, opener)["status"], "non-public-destination")
        opener.assert_not_called()

    def test_pdf_is_hashed_without_parsing_and_large_or_incomplete_bytes_are_not_hashed(self):
        body = b"%PDF-1.6 sample"
        opener = Mock(return_value=Response(body))
        report = audit.evidence_observation(DOC, dns, opener)
        self.assertEqual(report, {"status": "reachable", "httpStatus": 200,
                                  "mediaType": "application/pdf", "sha256": hashlib.sha256(body).hexdigest()})
        self.assertEqual(opener.call_args.kwargs["timeout"], 8)
        self.assertNotIn("sha256", audit.evidence_observation(DOC, dns, Mock(return_value=Response(b"ok", advertised=5))))
        with patch.object(audit, "MAX_EVIDENCE_BYTES", 3):
            limited = audit.evidence_observation(DOC, dns, Mock(return_value=Response(b"toolong")))
        self.assertEqual(limited["status"], "too-large")
        self.assertNotIn("sha256", limited)

    def test_redirect_and_rate_limit_are_distinct_and_not_retried(self):
        self.assertIsNone(audit.EvidenceNoRedirect().redirect_request(None, None, 302, "", {}, "https://other.example/"))
        for code, status in ((302, "redirect"), (403, "site-blocked"), (404, "not-found"), (429, "rate-limited")):
            opener = Mock(side_effect=urllib.error.HTTPError(DOC, code, "test", {}, None))
            self.assertEqual(audit.evidence_observation(DOC, dns, opener), {"status": status, "httpStatus": code})
            self.assertEqual(opener.call_count, 1)

    def test_last_success_and_detected_change_survive_failed_and_no_change_checks(self):
        original = audit.evidence_record(DOC, {"status": "reachable", "sha256": "old"}, {}, OLD)
        self.assertEqual(original["change"], "first-observation")
        failed = audit.evidence_record(DOC, {"status": "rate-limited"}, original, NOW)
        self.assertEqual((failed["change"], failed["lastSuccessfulSha256"], failed["lastSuccessfulFetchAt"]),
                         ("unknown", "old", OLD))
        changed = audit.evidence_record(DOC, {"status": "reachable", "sha256": "new"}, failed, NOW)
        self.assertEqual((changed["change"], changed["lastChangedAt"]), ("changed", NOW))
        same = audit.evidence_record(DOC, {"status": "reachable", "sha256": "new"}, changed, "next day")
        self.assertEqual((same["change"], same["lastChangedAt"]), ("unchanged", NOW))
        replacement = audit.evidence_record(DOC + "x", {"status": "reachable", "sha256": "same"}, changed, NOW)
        self.assertEqual(replacement["change"], "first-observation")
