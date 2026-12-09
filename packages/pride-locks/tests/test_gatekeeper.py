"""Gatekeeper: holds the key, passes only allowed paths, stops at its limits.

Runs on the host against a stand-in model server on 127.0.0.1 (plain HTTP
for speed). tests/agent-invariants.sh covers the real HTTPS path in Docker.
"""

from __future__ import annotations

import http.client
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

GATEKEEPER_DIR = Path(__file__).resolve().parent.parent / "gatekeeper"
sys.path.insert(0, str(GATEKEEPER_DIR))
import gatekeeper as gk  # noqa: E402
from kintsugi import Breaker  # noqa: E402

REAL_KEY = "test-key-0123456789abcdefghij"
GOOD_POLICY = {
    "upstream": {"host": "api.example.test", "port": 443, "key_header": "x-api-key", "allowed_paths": ["/v1/messages"]},
    "limits": {"max_requests": 3, "max_request_bytes": 1000, "max_total_request_bytes": 10000, "upstream_timeout_seconds": 5},
    "redaction": {"groups": ["credentials", "card-numbers"]},
}


class FakeModel(BaseHTTPRequestHandler):
    """Echoes back what it received, as a stand-in for the model service."""

    def do_POST(self) -> None:  # noqa: N802
        body = self.rfile.read(int(self.headers["Content-Length"]))
        reply = json.dumps({
            "path": self.path,
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "body": body.decode(),
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Set-Cookie", "tracker=1")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    def log_message(self, *args: object) -> None:
        pass


def serve(handler: type, gate: gk.Gate | None = None) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    if gate is not None:
        server.gate = gate
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class PolicyAndKeyTest(unittest.TestCase):
    def policy(self, **changes: dict) -> dict:
        policy = json.loads(json.dumps(GOOD_POLICY))
        for section, values in changes.items():
            policy[section].update(values)
        return policy

    def test_good_policy_passes(self) -> None:
        self.assertEqual(gk.check_policy(self.policy()), GOOD_POLICY)

    def test_shipped_policy_file_passes(self) -> None:
        policy = gk.load_policy(GATEKEEPER_DIR / "policy.toml")
        self.assertEqual(policy["upstream"]["host"], "api.anthropic.com")

    def test_bad_policies_are_refused(self) -> None:
        bad = [
            {"upstream": {"host": "https://api.example.test"}},
            {"upstream": {"port": 0}},
            {"upstream": {"allowed_paths": []}},
            {"upstream": {"allowed_paths": ["/v1/../admin"]}},
            {"upstream": {"allowed_paths": ["v1/messages"]}},
            {"upstream": {"key_header": "X Api Key"}},
            {"upstream": {"extra": 1}},
            {"limits": {"max_requests": 0}},
            {"limits": {"max_requests": True}},
            {"limits": {"max_requests": "10"}},
        ]
        for change in bad:
            with self.subTest(change=change), self.assertRaises(gk.StartupError):
                gk.check_policy(self.policy(**change))

    def test_missing_section_and_unknown_section_are_refused(self) -> None:
        with self.assertRaises(gk.StartupError):
            gk.check_policy({"upstream": GOOD_POLICY["upstream"]})
        with self.assertRaises(gk.StartupError):
            gk.check_policy({**GOOD_POLICY, "debug": {}})

    def test_redaction_groups_are_checked(self) -> None:
        for groups in (["card-numbers"], ["credentials", "phone-numbers"], []):
            with self.subTest(groups=groups):
                with self.assertRaises(gk.StartupError):
                    gk.check_policy(self.policy(redaction={"groups": groups}))

    def test_key_checks(self) -> None:
        self.assertEqual(gk.check_key(f"  {REAL_KEY}\n"), REAL_KEY)
        for bad in ("", "   \n", gk.PLACEHOLDER_KEY, "short", "has a space in it 0123456789", "two\nlines-0123456789abcdef"):
            with self.subTest(key=bad), self.assertRaises(gk.StartupError):
                gk.check_key(bad)

    def test_missing_files_refuse_to_start(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(gk.StartupError):
                gk.build_gate(Path(tmp) / "none.toml", Path(tmp) / "key", Path(tmp))
            with self.assertRaises(gk.StartupError):
                gk.build_gate(GATEKEEPER_DIR / "policy.toml", Path(tmp) / "key", Path(tmp))

    def test_outgoing_headers_drop_agent_credentials(self) -> None:
        headers = gk.outgoing_headers(
            [("X-Api-Key", "agent-fake"), ("Authorization", "Bearer x"), ("Cookie", "a=b"),
             ("Connection", "keep-alive, X-Secret"), ("X-Secret", "s"), ("anthropic-version", "2023-06-01")],
            "api.example.test", "x-api-key", REAL_KEY, 12,
        )
        self.assertEqual(headers["x-api-key"], REAL_KEY)
        self.assertEqual(headers["anthropic-version"], "2023-06-01")
        lowered = {k.lower() for k in headers}
        for gone in ("authorization", "cookie", "connection", "x-secret"):
            self.assertNotIn(gone, lowered)
        self.assertNotIn("agent-fake", headers.values())


class GateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        journal = Path(self.tmp.name)
        self.model = serve(FakeModel)
        port = self.model.server_address[1]
        limits = GOOD_POLICY["limits"]
        self.breaker = Breaker(journal / "breaks.jsonl", limits["max_requests"], limits["max_request_bytes"], limits["max_total_request_bytes"])
        self.gate = gk.Gate(GOOD_POLICY, REAL_KEY, self.breaker, journal,
                            connect=lambda: http.client.HTTPConnection("127.0.0.1", port, timeout=5))
        self.server = serve(gk.Handler, self.gate)
        self.journal = journal

    def tearDown(self) -> None:
        for server in (self.server, self.model):
            server.shutdown()
            server.server_close()
        self.tmp.cleanup()

    def call(self, method: str, path: str, body: bytes = b"{}", headers: dict | None = None) -> tuple[int, dict, dict]:
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        connection.request(method, path, body=body if method == "POST" else None, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, {k.lower(): v for k, v in response.getheaders()}, json.loads(data or b"{}")

    def test_forwards_with_the_real_key_only(self) -> None:
        status, headers, echo = self.call("POST", "/v1/messages?beta=true", b'{"m":1}',
                                          {"X-Api-Key": "agent-fake", "Authorization": "Bearer agent"})
        self.assertEqual(status, 200)
        self.assertEqual(echo["path"], "/v1/messages?beta=true")
        self.assertEqual(echo["headers"]["x-api-key"], REAL_KEY)
        self.assertNotIn("authorization", echo["headers"])
        self.assertEqual(echo["body"], '{"m":1}')
        self.assertNotIn("set-cookie", headers)
        logged = json.loads((self.journal / "requests.jsonl").read_text().splitlines()[-1])
        self.assertEqual((logged["path"], logged["status"], logged["bytes_in"]), ("/v1/messages", 200, 7))

    def test_secrets_are_taken_out_before_the_request_leaves(self) -> None:
        secret = "AKIA" + "ABCDEFGHIJKLMNOP"
        sent = json.dumps({"content": f"key {secret} and card 4111 1111 1111 1111"}).encode()
        status, _, echo = self.call("POST", "/v1/messages", sent)
        self.assertEqual(status, 200)
        self.assertNotIn(secret, echo["body"])
        self.assertEqual(json.loads(echo["body"])["content"],
                         "key [redacted:credentials] and card [redacted:card-numbers]")
        self.assertEqual(int(echo["headers"]["content-length"]), len(echo["body"].encode()))
        logged = json.loads((self.journal / "requests.jsonl").read_text().splitlines()[-1])
        self.assertEqual(logged["redacted"], {"credentials": 1, "card-numbers": 1})
        journal = (self.journal / "requests.jsonl").read_text() + (self.journal / "breaks.jsonl").read_text()
        self.assertNotIn(secret, journal)
        self.assertNotIn("4111", journal)

    def test_a_body_that_cant_be_checked_is_not_sent(self) -> None:
        status, _, _ = self.call("POST", "/v1/messages", b'{"x": "\xff"}')
        self.assertEqual(status, 400)
        self.assertIn("redaction_refused", (self.journal / "breaks.jsonl").read_text())

    def test_refuses_paths_not_on_the_list_and_journals_them(self) -> None:
        for path in ("/v1/files", "/v1/messages/../files", "http://evil.test/v1/messages"):
            with self.subTest(path=path):
                status, _, _ = self.call("POST", path)
                self.assertEqual(status, 403)
        self.assertEqual(self.breaker.requests, 0)
        self.assertIn("refused_path", (self.journal / "breaks.jsonl").read_text())

    def test_get_is_only_for_health(self) -> None:
        self.assertEqual(self.call("GET", "/_health")[0], 200)
        self.assertEqual(self.call("GET", "/v1/messages")[0], 405)

    def test_limit_stops_everything_until_restart(self) -> None:
        for _ in range(3):
            self.assertEqual(self.call("POST", "/v1/messages")[0], 200)
        status, _, reply = self.call("POST", "/v1/messages")
        self.assertEqual(status, 503)
        self.assertIn("max_requests", reply["gatekeeper"])
        self.assertEqual(self.call("POST", "/v1/messages")[0], 503)
        self.assertEqual(self.call("GET", "/_health")[0], 503)
        breaks = [json.loads(line) for line in (self.journal / "breaks.jsonl").read_text().splitlines()]
        self.assertTrue(any(entry.get("fatal") for entry in breaks))

    def test_oversize_request_is_refused_before_it_is_read(self) -> None:
        status, _, reply = self.call("POST", "/v1/messages", b"x" * 1001)
        self.assertEqual(status, 503)
        self.assertIn("max_request_bytes", reply["gatekeeper"])

    def test_unreachable_model_gives_502_and_a_break(self) -> None:
        self.gate.connect = lambda: http.client.HTTPConnection("127.0.0.1", 1, timeout=2)
        self.assertEqual(self.call("POST", "/v1/messages")[0], 502)
        self.assertIn("upstream_error", (self.journal / "breaks.jsonl").read_text())


if __name__ == "__main__":
    unittest.main()
