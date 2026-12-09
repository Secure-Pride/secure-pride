"""pride-locks gatekeeper: the one way out of the agent's box.

The agent's box has no route to the internet. Its only neighbour is this
gatekeeper, which:
- holds the model API key, so the agent never sees it;
- forwards only the paths the policy allows, to the one host the policy names,
  over HTTPS with TLS 1.3;
- counts every request against hard limits (the kintsugi Breaker). Once a
  limit trips, it refuses everything until a person restarts it;
- takes secrets out of every request body before it leaves (redact.py), as
  the policy's [redaction] section says, and journals how many by group;
- writes every request to requests.jsonl and every break to breaks.jsonl.

Fails closed: it refuses to start if the policy or the key is missing or wrong.

Side effects: listens on PORT; appends to files in JOURNAL_DIR; opens HTTPS
connections to the policy's host. Standard library only.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import ssl
import sys
import threading
import tomllib
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

# The script runs with python -I, which leaves its own folder off the import
# path. That folder is root-owned and read-only in the image, so adding it
# back is safe.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kintsugi import Breaker, BreakerTripped, now  # noqa: E402
from redact import GROUPS, RedactionError, redact  # noqa: E402

POLICY_PATH = Path(os.environ.get("PRIDE_LOCKS_POLICY", "/opt/pride-locks/gatekeeper/policy.toml"))
KEY_PATH = Path("/run/secrets/model_api_key")
JOURNAL_DIR = Path("/journal")
PORT = 8080
PLACEHOLDER_KEY = "pride-locks-placeholder-not-a-real-key"
CHUNK_BYTES = 64 * 1024

POLICY_SCHEMA: dict[str, dict[str, type]] = {
    "upstream": {"host": str, "port": int, "key_header": str, "allowed_paths": list},
    "limits": {
        "max_requests": int,
        "max_request_bytes": int,
        "max_total_request_bytes": int,
        "upstream_timeout_seconds": int,
    },
    "redaction": {"groups": list},
}
HOST_NAME = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$")
HEADER_NAME = re.compile(r"^[a-z0-9-]{1,64}$")
KEY_SHAPE = re.compile(r"^[\x21-\x7e]{20,512}$")  # printable, no spaces

# Never passed on, in either direction: credentials, cookies, hop-by-hop
# headers, and lengths the gatekeeper sets itself.
HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-connection", "te", "trailer",
    "transfer-encoding", "upgrade", "content-length",
}
DROP_FROM_AGENT = HOP_BY_HOP | {
    "host", "x-api-key", "authorization", "proxy-authorization", "cookie",
    "accept-encoding", "forwarded", "x-forwarded-for", "x-forwarded-host",
}
DROP_FROM_UPSTREAM = HOP_BY_HOP | {"set-cookie"}


class StartupError(RuntimeError):
    """The gatekeeper can't start safely. The message says why, in plain words."""


# ── Policy and key (pure checks; raise StartupError) ────────────────────────
def check_policy(policy: dict) -> dict:
    """Return the policy if every section, key and value is as expected."""
    unknown = set(policy) - set(POLICY_SCHEMA)
    if unknown:
        raise StartupError(f"policy has unknown section(s): {', '.join(sorted(unknown))}")
    for section, keys in POLICY_SCHEMA.items():
        values = policy.get(section)
        if not isinstance(values, dict):
            raise StartupError(f"policy is missing the [{section}] section")
        extra = set(values) - set(keys)
        if extra:
            raise StartupError(f"policy [{section}] has unknown key(s): {', '.join(sorted(extra))}")
        for key, kind in keys.items():
            value = values.get(key)
            # bool is a kind of int in Python; a limit of `true` is a mistake.
            if not isinstance(value, kind) or isinstance(value, bool):
                raise StartupError(f"policy [{section}] {key} must be a {kind.__name__}")

    upstream, limits = policy["upstream"], policy["limits"]
    if not HOST_NAME.match(upstream["host"]):
        raise StartupError("policy upstream host must be a plain host name, like api.anthropic.com")
    if not 1 <= upstream["port"] <= 65535:
        raise StartupError("policy upstream port must be between 1 and 65535")
    if not HEADER_NAME.match(upstream["key_header"]):
        raise StartupError("policy key_header must be a lower-case header name")
    paths = upstream["allowed_paths"]
    if not paths:
        raise StartupError("policy allowed_paths is empty, so nothing could pass")
    for path in paths:
        if not isinstance(path, str) or not path.startswith("/") or "?" in path or "#" in path or ".." in path:
            raise StartupError(f"policy allowed path {path!r} must be a plain path starting with /")
    for key, value in limits.items():
        if value < 1:
            raise StartupError(f"policy [limits] {key} must be 1 or more")
    groups = policy["redaction"]["groups"]
    for group in groups:
        if group not in GROUPS:
            raise StartupError(f"policy [redaction] group {group!r} isn't one of: {', '.join(GROUPS)}")
    if "credentials" not in groups:
        raise StartupError("policy [redaction] groups must include \"credentials\"")
    return policy


def load_policy(path: Path) -> dict:
    if not path.is_file():
        raise StartupError(f"no policy file at {path}")
    try:
        policy = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise StartupError(f"policy file can't be read: {error}") from error
    return check_policy(policy)


def check_key(raw: str) -> str:
    key = raw.strip()
    if not key:
        raise StartupError("the model key file is empty")
    if key == PLACEHOLDER_KEY:
        raise StartupError("the model key file holds the placeholder, not a real key")
    if not KEY_SHAPE.match(key):
        raise StartupError("the model key has spaces, line breaks or odd characters; it must be one line")
    return key


def load_key(path: Path) -> str:
    if not path.is_file():
        raise StartupError(f"no model key at {path}; see README.md, 'Give the gatekeeper your key'")
    return check_key(path.read_text(encoding="utf-8"))


# ── Forwarding ──────────────────────────────────────────────────────────────
def https_connector(host: str, port: int, timeout: int) -> Callable[[], http.client.HTTPConnection]:
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_3

    def connect() -> http.client.HTTPConnection:
        return http.client.HTTPSConnection(host, port, timeout=timeout, context=context)

    return connect


def outgoing_headers(incoming: list[tuple[str, str]], host: str, key_header: str, key: str, length: int) -> dict[str, str]:
    """The headers sent upstream: the agent's own, minus anything risky, plus the real key."""
    named_in_connection = {
        token.strip().lower()
        for name, value in incoming if name.lower() == "connection"
        for token in value.split(",")
    }
    headers = {
        name: value for name, value in incoming
        if name.lower() not in DROP_FROM_AGENT and name.lower() not in named_in_connection
    }
    headers["Host"] = host
    headers[key_header] = key
    headers["Content-Length"] = str(length)
    headers["Accept-Encoding"] = "identity"
    return headers


class Gate:
    """Everything the request handler needs. Built once at startup."""

    def __init__(self, policy: dict, key: str, breaker: Breaker, journal_dir: Path,
                 connect: Callable[[], http.client.HTTPConnection] | None = None) -> None:
        self.upstream = policy["upstream"]
        self.allowed = set(self.upstream["allowed_paths"])
        self.redact_groups = tuple(policy["redaction"]["groups"])
        self.key = key
        self.breaker = breaker
        self.requests_log = journal_dir / "requests.jsonl"
        self._log_lock = threading.Lock()
        self.connect = connect or https_connector(
            self.upstream["host"], self.upstream["port"], policy["limits"]["upstream_timeout_seconds"],
        )

    def log_request(self, **entry: object) -> None:
        line = json.dumps({"ts": now(), **entry}) + "\n"
        with self._log_lock, self.requests_log.open("a", encoding="utf-8") as fh:
            fh.write(line)

    def handle(self, request: "Handler") -> None:
        target = request.path
        path = urlsplit(target).path
        if self.breaker.tripped:
            request.refuse(503, "The gatekeeper stopped because a limit was reached. Read journal/breaks.jsonl.")
            return
        if not target.startswith("/") or path not in self.allowed:
            self.breaker.record("refused_path", f"POST {path}")
            request.refuse(403, f"{path} is not on the gatekeeper's list.")
            return
        if "transfer-encoding" in {k.lower() for k in request.headers}:
            request.refuse(411, "Send a Content-Length; streamed request bodies are not accepted.")
            return
        try:
            length = int(request.headers.get("Content-Length", ""))
        except ValueError:
            request.refuse(411, "Send a Content-Length.")
            return
        if length < 0:
            request.refuse(400, "Content-Length can't be negative.")
            return
        try:
            self.breaker.count_request(length, path)
        except BreakerTripped as error:
            request.refuse(503, str(error))
            return
        body = request.rfile.read(length)
        try:
            body, redacted = redact(body, self.redact_groups)
        except RedactionError as error:
            self.breaker.record("redaction_refused", str(error), path=path)
            self.log_request(path=path, bytes_in=length, status=0, bytes_out=0, refused="redaction")
            request.refuse(400, f"The gatekeeper didn't send this request: {error}.")
            return
        if redacted:
            # Counts only. The values taken out are never written anywhere.
            self.breaker.record("redacted", ", ".join(f"{g}×{n}" for g, n in sorted(redacted.items())), path=path)
        self.forward(request, target, path, body, redacted)

    def forward(self, request: "Handler", target: str, path: str, body: bytes,
                redacted: dict[str, int] | None = None) -> None:
        headers = outgoing_headers(
            list(request.headers.items()), self.upstream["host"], self.upstream["key_header"], self.key, len(body),
        )
        connection = self.connect()
        status, sent = 0, 0
        try:
            connection.request("POST", target, body=body, headers=headers)
            response = connection.getresponse()
            status = response.status
            request.send_response(response.status, response.reason)
            for name, value in response.getheaders():
                if name.lower() not in DROP_FROM_UPSTREAM:
                    request.send_header(name, value)
            request.send_header("Connection", "close")
            request.end_headers()
            while chunk := response.read1(CHUNK_BYTES):
                request.wfile.write(chunk)
                request.wfile.flush()
                sent += len(chunk)
        except (OSError, http.client.HTTPException) as error:
            # Name the kind of failure only; the message could echo request data.
            self.breaker.record("upstream_error", type(error).__name__, path=path)
            if not status:
                request.refuse(502, "The gatekeeper couldn't reach the model service.")
        finally:
            connection.close()
            self.log_request(path=path, bytes_in=len(body), status=status, bytes_out=sent, redacted=redacted or {})


class Handler(BaseHTTPRequestHandler):
    server_version = "pride-locks-gatekeeper"
    sys_version = ""

    def do_POST(self) -> None:  # noqa: N802 (name set by http.server)
        self.server.gate.handle(self)

    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/_health":
            self.refuse(405, "Only POST to the allowed paths, or GET /_health.")
            return
        if self.server.gate.breaker.tripped:
            self.refuse(503, "stopped: a limit was reached")
            return
        self.refuse(200, "ok")

    def refuse(self, status: int, message: str) -> None:
        body = (json.dumps({"gatekeeper": message}) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        sys.stderr.write(f"gatekeeper: {self.address_string()} {format % args}\n")


def build_gate(policy_path: Path, key_path: Path, journal_dir: Path) -> Gate:
    policy = load_policy(policy_path)
    key = load_key(key_path)
    if not journal_dir.is_dir() or not os.access(journal_dir, os.W_OK):
        raise StartupError(f"the journal folder {journal_dir} is missing or not writable")
    limits = policy["limits"]
    breaker = Breaker(
        log_path=journal_dir / "breaks.jsonl",
        max_requests=limits["max_requests"],
        max_request_bytes=limits["max_request_bytes"],
        max_total_request_bytes=limits["max_total_request_bytes"],
    )
    return Gate(policy, key, breaker, journal_dir)


def main() -> int:
    try:
        gate = build_gate(POLICY_PATH, KEY_PATH, JOURNAL_DIR)
    except StartupError as error:
        print(f"gatekeeper: not starting: {error}", file=sys.stderr)
        return 1
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.daemon_threads = True
    server.gate = gate
    upstream = gate.upstream
    print(f"gatekeeper: forwarding {', '.join(sorted(gate.allowed))} to https://{upstream['host']}:{upstream['port']}", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        print(f"gatekeeper: stopping; {gate.breaker.summary()}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
