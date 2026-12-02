#!/usr/bin/env python3
"""Test-only loopback HTTP fixture server.

Used only by the test-only `TransportTests` package entry, which exercises
the real Standard Library UrlClient and Timing contracts: /ok, /delay/<s>
(a late response), /close (connection closed without a response). It binds
to 127.0.0.1 only. The production website's outbound identities are fixed
HTTPS GitHub/GHCR URLs; the website never contacts this server, so it is not
integration coverage of the website's upstreams.

Usage: python3 tests/support/fixture_server.py --port 18181 [--fail]
"""

import argparse
import http.server
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "fixtures" / "upstream"


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    fail = False

    def do_GET(self):  # noqa: N802
        if self.path == "/ok":
            return self.reply(200, b"ok")
        if self.path.startswith("/delay/"):
            seconds = self.path[len("/delay/"):]
            if seconds.isdigit() and 0 < int(seconds) <= 30:
                time.sleep(int(seconds))
                return self.reply(200, b"late")
        if self.path == "/close":
            # Close the connection without any HTTP response.
            self.close_connection = True
            self.connection.shutdown(2)
            return None
        if self.fail:
            self.send_response(503)
            self.send_header("Retry-After", "120")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        relative = self.path.split("?", 1)[0].lstrip("/")
        candidate = (ROOT / relative).resolve()
        if ROOT not in candidate.parents or not candidate.is_file():
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = candidate.read_bytes()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Type", "application/json" if candidate.suffix == ".json" else "application/octet-stream")
        self.end_headers()
        self.wfile.write(body)

    def reply(self, status, body):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body)
        return None

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18181)
    parser.add_argument("--fail", action="store_true", help="answer 503 to every request")
    args = parser.parse_args()
    Handler.fail = args.fail
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(json.dumps({"fixtureServer": "http://127.0.0.1:%d" % args.port, "fail": args.fail}))
    server.serve_forever()


if __name__ == "__main__":
    main()
