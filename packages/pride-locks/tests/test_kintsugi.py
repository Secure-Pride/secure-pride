"""Kintsugi breaker: limits stop the run; breaks are journalled.

Adapted from tests/test_kintsugi.py in mazze93/ollama-vault-rag (MIT; see
gatekeeper/LICENSE-kintsugi). The claim under test is the same: a limit
stops the run, it never trims and carries on.
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gatekeeper"))
from kintsugi import Breaker, BreakerTripped  # noqa: E402


class BreakerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.log = Path(self.tmp.name) / "_kintsugi" / "breaks.jsonl"
        self.breaker = Breaker(self.log, max_requests=2, max_request_bytes=100, max_total_request_bytes=150)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def last_entry(self) -> dict:
        return json.loads(self.log.read_text().strip().splitlines()[-1])

    def test_request_count_limit_trips(self) -> None:
        self.breaker.count_request(10, "/v1/messages")
        self.breaker.count_request(10, "/v1/messages")
        with self.assertRaisesRegex(BreakerTripped, "max_requests"):
            self.breaker.count_request(10, "/v1/messages")

    def test_oversize_request_trips_and_is_not_counted(self) -> None:
        with self.assertRaisesRegex(BreakerTripped, "max_request_bytes"):
            self.breaker.count_request(101, "/v1/messages")
        self.assertEqual(self.breaker.requests, 0, "a refused request must not count as sent")

    def test_total_bytes_limit_trips(self) -> None:
        self.breaker.count_request(100, "/v1/messages")
        with self.assertRaisesRegex(BreakerTripped, "max_total_request_bytes"):
            self.breaker.count_request(51, "/v1/messages")

    def test_stays_tripped(self) -> None:
        with self.assertRaises(BreakerTripped):
            self.breaker.count_request(101, "/v1/messages")
        with self.assertRaisesRegex(BreakerTripped, "Already stopped"):
            self.breaker.count_request(1, "/v1/messages")

    def test_trip_is_journalled_before_raising(self) -> None:
        with self.assertRaises(BreakerTripped):
            self.breaker.trip("max_requests", "boom")
        self.assertIs(self.last_entry()["fatal"], True)
        self.assertTrue(self.breaker.tripped)

    def test_record_does_not_stop(self) -> None:
        for i in range(20):
            self.breaker.record("refused_path", f"POST /x{i}")
        self.assertEqual(len(self.breaker.breaks), 20)
        self.assertFalse(self.breaker.tripped)
        entry = self.last_entry()
        self.assertEqual((entry["kind"], entry["detail"]), ("refused_path", "POST /x19"))
        self.assertTrue(entry["ts"])

    def test_counting_is_safe_across_threads(self) -> None:
        breaker = Breaker(self.log, max_requests=1000, max_request_bytes=10, max_total_request_bytes=100000)
        threads = [threading.Thread(target=lambda: [breaker.count_request(1, "/p") for _ in range(100)]) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual((breaker.requests, breaker.total_request_bytes), (800, 800))

    def test_summary_counts_by_kind(self) -> None:
        self.assertEqual(self.breaker.summary(), "no breaks")
        self.breaker.record("refused_path", "a")
        self.breaker.record("refused_path", "b")
        self.breaker.record("upstream_error", "c")
        self.assertEqual(self.breaker.summary(), "3 break(s): refused_path×2, upstream_error×1")


if __name__ == "__main__":
    unittest.main()
