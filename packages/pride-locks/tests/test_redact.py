"""Redaction: secrets are taken out of model requests, and nothing else breaks.

Test secrets are built from pieces so this file never holds a whole one.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PACKAGE / "gatekeeper"))
import redact  # noqa: E402

_spec = importlib.util.spec_from_file_location("lock_run_for_redact", PACKAGE / "lock" / "run.py")
lock = importlib.util.module_from_spec(_spec)
sys.modules["lock_run_for_redact"] = lock
_spec.loader.exec_module(lock)

AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
GITHUB = "ghp_" + "a" * 36
ANTHROPIC = "sk-ant-" + "api03-" + "b" * 30
PEM = "-----BEGIN RSA PRIVATE KEY-----\\nMIIEow" + "c" * 40 + "\\n-----END RSA PRIVATE KEY-----"
VISA_TEST = "4111 1111 1111 1111"   # the standard test number; passes Luhn
NOT_A_CARD = "4111 1111 1111 1112"  # fails Luhn
TIMESTAMP_MS = "1733780000000"       # 13 digits, starts with 1


def body(text: str) -> bytes:
    return json.dumps({"messages": [{"role": "user", "content": text}]}).encode()


class PatternTests(unittest.TestCase):
    def test_credential_labels_match_the_review_list(self) -> None:
        self.assertEqual(set(redact.CREDENTIAL_PATTERNS), set(lock.SECRET_PATTERNS))

    def test_each_credential_is_taken_out(self) -> None:
        for secret in (AWS, GITHUB, ANTHROPIC, PEM):
            with self.subTest(secret=secret[:8]):
                out, counts = redact.redact(body(f"here it is: {secret} thanks"), ["credentials"])
                self.assertNotIn(secret[:20], out.decode())
                self.assertIn("[redacted:credentials]", out.decode())
                self.assertEqual(counts, {"credentials": 1})
                self.assertEqual(json.loads(out)["messages"][0]["content"], "here it is: [redacted:credentials] thanks")

    def test_escapes_and_object_keys_dont_hide_a_key(self) -> None:
        """Regression: on raw JSON, a key right after an escaped newline (\\nAKIA...)
        had no word boundary, so it slipped through."""
        sent = json.dumps({"c": f"line one\n{AWS}\tand {GITHUB}", AWS: 1}).encode()
        out, counts = redact.redact(sent, ["credentials"])
        self.assertEqual(counts, {"credentials": 3})
        parsed = json.loads(out)
        self.assertEqual(parsed["c"], "line one\n[redacted:credentials]\tand [redacted:credentials]")
        self.assertIn("[redacted:credentials]", parsed)

    def test_review_patterns_find_what_redaction_takes_out(self) -> None:
        for secret in (AWS, GITHUB, ANTHROPIC, PEM.replace("\\n", "\n")):
            with self.subTest(secret=secret[:8]):
                self.assertTrue(any(p.search(secret) for p in lock.SECRET_PATTERNS.values()))

    def test_card_numbers_need_luhn(self) -> None:
        out, counts = redact.redact(body(f"card {VISA_TEST}, typo {NOT_A_CARD}, time {TIMESTAMP_MS}"), ["credentials", "card-numbers"])
        text = json.loads(out)["messages"][0]["content"]
        self.assertEqual(text, f"card [redacted:card-numbers], typo {NOT_A_CARD}, time {TIMESTAMP_MS}")
        self.assertEqual(counts, {"card-numbers": 1})

    def test_email_addresses_only_when_chosen(self) -> None:
        text = body("from alex@example.org")
        self.assertEqual(redact.redact(text, ["credentials", "card-numbers"]), (text, {}))
        out, counts = redact.redact(text, ["credentials", "email-addresses"])
        self.assertIn("[redacted:email-addresses]", out.decode())
        self.assertEqual(counts, {"email-addresses": 1})


class FailClosedTests(unittest.TestCase):
    def test_clean_body_passes_byte_for_byte(self) -> None:
        original = body("nothing secret here, just 42 and 2026-12-09")
        self.assertEqual(redact.redact(original, ["credentials", "card-numbers"]), (original, {}))

    def test_non_utf8_body_is_refused(self) -> None:
        with self.assertRaises(redact.RedactionError):
            redact.redact(b'{"x": "\xff\xfe"}', ["credentials"])

    def test_luhn(self) -> None:
        self.assertTrue(redact.luhn_ok("4111111111111111"))
        self.assertFalse(redact.luhn_ok("4111111111111112"))


if __name__ == "__main__":
    unittest.main()
