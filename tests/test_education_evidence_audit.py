import hashlib
import io
import ipaddress
import socket
import unittest
from email.message import Message
from unittest.mock import Mock, patch

from scripts import audit_education_sites as audit


OLD = "2026-12-11T04:41:11+00:00"
NOW = "2026-12-12T04:41:11+00:00"
DOC = "https://bildung-bgld.gv.at/program.pdf"


def dns(*args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 443))]


class Response(io.BytesIO):
    def __init__(self, body, media="application/pdf", advertised=None, status=200):
        super().__init__(body)
        self.status = status
        self.headers = Message()
        self.headers["Content-Type"] = media
        self.headers["Content-Length"] = str(len(body) if advertised is None else advertised)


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
        self.assertEqual(audit.evidence_observation(DOC, mixed, opener, {})["status"], "non-public-destination")
        opener.assert_not_called()
        for address in ("224.0.0.1", "ff02::1", "::ffff:192.168.10.8", "2002:c0a8:0a08::"):
            with self.assertRaises(ValueError):
                audit.EvidenceHTTPSConnection("bildung-bgld.gv.at", ipaddress.ip_address(address), 8)

    def test_pdf_is_hashed_without_parsing_and_large_or_incomplete_bytes_are_not_hashed(self):
        body = b"%PDF-1.6 sample"
        opener = Mock(return_value=Response(body))
        report = audit.evidence_observation(DOC, dns, opener, {})
        self.assertEqual(report, {"status": "reachable", "httpStatus": 200,
                                  "mediaType": "application/pdf", "sha256": hashlib.sha256(body).hexdigest()})
        self.assertEqual(opener.call_args.kwargs["timeout"], 8)
        self.assertNotIn("sha256", audit.evidence_observation(DOC, dns, Mock(return_value=Response(b"ok", advertised=5)), {}))
        with patch.object(audit, "MAX_EVIDENCE_BYTES", 3):
            limited = audit.evidence_observation(DOC, dns, Mock(return_value=Response(b"toolong")), {})
        self.assertEqual(limited["status"], "too-large")
        self.assertNotIn("sha256", limited)

    def test_redirect_and_rate_limit_are_distinct_and_not_retried(self):
        for code, status in ((302, "redirect"), (403, "site-blocked"), (404, "not-found"), (429, "rate-limited")):
            opener = Mock(return_value=Response(b"not read", status=code))
            self.assertEqual(audit.evidence_observation(DOC, dns, opener, {}),
                             {"status": status, "httpStatus": code, "mediaType": "application/pdf"})
            opener.assert_called_once_with(DOC, ipaddress.ip_address("1.1.1.1"), timeout=8)

    def test_actual_connect_uses_numeric_destination_and_tls_verifies_hostname(self):
        host = "bildung-bgld.gv.at"
        tls_context = Mock()
        raw = Mock()
        with patch.object(audit.socket, "socket", return_value=raw) as factory:
            connection = audit.EvidenceHTTPSConnection(host, ipaddress.ip_address("1.1.1.1"), 8, context=tls_context)
            connection.connect()
        factory.assert_called_once_with(socket.AF_INET, socket.SOCK_STREAM)
        raw.connect.assert_called_once_with(("1.1.1.1", 443))
        tls_context.wrap_socket.assert_called_once_with(raw, server_hostname=host, do_handshake_on_connect=False)
        tls_context.wrap_socket.return_value.do_handshake.assert_called_once()
        with patch.object(audit.ssl, "create_default_context") as default_context:
            default_connection = audit.EvidenceHTTPSConnection(host, ipaddress.ip_address("1.1.1.1"), 8)
            self.assertIs(default_connection._context, default_context.return_value)

    def test_configured_proxy_is_not_bypassed(self):
        observer, resolve = Mock(), Mock()
        result = audit.evidence_observation(DOC, resolve, observer, {"https": "https://proxy.example/"})
        self.assertEqual(result["status"], "proxy-pinning-unavailable")
        observer.assert_not_called()
        resolve.assert_not_called()

    def test_rate_limit_defers_rest_of_that_host_and_keeps_old_observation(self):
        first = "https://bildung-bgld.gv.at/a.pdf"
        later = "https://bildung-bgld.gv.at/b.pdf"
        other = "https://www.example.org/course"
        recent = audit.evidence_record(later, {"status": "reachable", "sha256": "old"}, {}, OLD)
        observer = Mock(side_effect=lambda u: {"status": "rate-limited", "httpStatus": 429} if u == first
                        else {"status": "reachable", "sha256": "new"})
        rows = audit.audit_evidence(
            [{"id": name, "sourceUrl": url} for name, url in (("first", first), ("next", later), ("other", other))],
            [{"id": "next", "sourceEvidence": recent}], NOW, observe=observer)
        self.assertEqual({call.args[0] for call in observer.call_args_list}, {first, other})
        self.assertEqual(rows["next"]["status"], "rate-limited-deferred")
        self.assertEqual(rows["next"]["checkedAt"], OLD)
        self.assertEqual(rows["next"]["deferredAt"], NOW)
        self.assertEqual(rows["next"]["lastSuccessfulSha256"], "old")
        self.assertEqual(rows["other"]["status"], "reachable")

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
