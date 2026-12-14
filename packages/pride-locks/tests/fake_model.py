"""A stand-in model service for tests/agent-invariants.sh. Test use only.

Listens with TLS on 8443 using the throwaway certificate the test script makes,
and answers every POST with what it received, so the test can see which key,
headers and (small) body the gatekeeper passed on. Side effects: none beyond listening.
"""

import json
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Echo(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        reply = json.dumps({
            "path": self.path,
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "body_bytes": len(body),
            # Small bodies only, so step 5 can see what redaction left.
            "body": body.decode("utf-8", "replace") if len(body) <= 4096 else None,
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.minimum_version = ssl.TLSVersion.TLSv1_3
context.load_cert_chain("/test/server.pem", "/test/server.key")
server = ThreadingHTTPServer(("0.0.0.0", 8443), Echo)
server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
