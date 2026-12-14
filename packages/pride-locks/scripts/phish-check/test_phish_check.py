"""Tests for phish-check. Run: python -I -m unittest discover -s . -p 'test_*.py'"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import phish_check as pc

FIXTURES = Path(__file__).parent / "fixtures"


def checks(report: pc.MessageReport) -> set[str]:
    return {f.check for f in report.findings}


class HelperTests(unittest.TestCase):
    def test_base_domain(self) -> None:
        self.assertEqual(pc.base_domain("login.example.net"), "example.net")
        self.assertEqual(pc.base_domain("a.b.example.co.uk"), "example.co.uk")
        self.assertEqual(pc.base_domain("Example.ORG."), "example.org")

    def test_ip_and_punycode(self) -> None:
        self.assertTrue(pc.is_ip_address("192.0.2.10"))
        self.assertTrue(pc.is_ip_address("[2001:db8::1]"))
        self.assertFalse(pc.is_ip_address("example.org"))
        self.assertTrue(pc.has_punycode("xn--exmple-cua.org"))

    def test_clean_text_strips_control_characters_and_bounds_length(self) -> None:
        self.assertEqual(pc.clean_text("a\r\nb\x1b[31m"), "a b [31m")
        self.assertEqual(len(pc.clean_text("x" * 500, limit=10)), 10)


class MessageTests(unittest.TestCase):
    def load(self, name: str) -> pc.MessageReport:
        return pc.check_message((FIXTURES / name).read_bytes(), name)

    def test_clean_message_has_no_warnings(self) -> None:
        report = self.load("01-clean.eml")
        self.assertEqual(report.findings, [])
        self.assertEqual(report.verdict, "no warning signs found")

    def test_spoofed_message_is_flagged_on_every_sign(self) -> None:
        report = self.load("02-spoofed.eml")
        self.assertEqual(report.verdict, "likely phishing")
        self.assertTrue({
            "display-name-spoof", "reply-to-mismatch", "dmarc-fail", "spf-softfail",
            "dkim-none", "link-text-mismatch", "link-to-ip", "punycode-link",
        } <= checks(report))

    def test_high_findings_sort_first(self) -> None:
        severities = [f.severity for f in self.load("02-spoofed.eml").findings]
        self.assertEqual(severities, sorted(severities, key=pc.SEVERITY_ORDER.__getitem__))

    def test_missing_auth_results_is_info_only(self) -> None:
        report = self.load("03-no-auth-plain.eml")
        self.assertEqual(checks(report), {"no-auth-results"})
        self.assertEqual(report.verdict, "no warning signs found")

    def test_unreadable_from_is_reported_not_raised(self) -> None:
        report = pc.check_message(b"Subject: hi\r\n\r\nbody\r\n", "broken.eml")
        self.assertIn("unreadable-from", checks(report))


class RunTests(unittest.TestCase):
    def test_same_inbox_gives_identical_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outputs = []
            for run in ("a", "b"):
                outbox = Path(tmp) / run
                self.assertEqual(pc.main(["--inbox", str(FIXTURES), "--outbox", str(outbox)]), 0)
                outputs.append(((outbox / "report.json").read_bytes(), (outbox / "report.md").read_bytes()))
            self.assertEqual(outputs[0], outputs[1])
            payload = json.loads(outputs[0][0])
            self.assertEqual([m["file"] for m in payload["messages"]], ["01-clean.eml", "02-spoofed.eml", "03-no-auth-plain.eml"])

    def test_missing_inbox_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(pc.main(["--inbox", str(Path(tmp) / "nope"), "--outbox", tmp]), 2)


if __name__ == "__main__":
    unittest.main()
