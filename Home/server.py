# /// script
# requires-python = ">=3.11"
# dependencies = ["google-auth[requests]==2.55.1", "pillow==12.3.0"]
# ///
"""HTTP transport for the single Postie Home backend."""

import argparse
import json
import secrets
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from core import Busy, Core, Stale
from events import Event
from gemini import Brain
from hermes_service import request_service


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        pass

    def reply(self, code, body):
        raw = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        if not secrets.compare_digest(
            self.headers.get("X-Postie-Code", "").encode(), self.server.code.encode()
        ):
            return self.reply(403, {})
        if self.path == "/hello":
            return self.reply(
                200, {"name": "Postie", "model": self.server.model, "protocol": 2}
            )
        if self.path != "/events":
            return self.reply(404, {})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 1_500_000:
                raise ValueError
            event = Event.parse(json.loads(self.rfile.read(n)))
        except (ValueError, TypeError, OSError):
            return self.reply(400, {})
        start = time.monotonic()
        try:
            response = self.server.core.handle(event)
        except Stale:
            return self.reply(409, {})
        except Busy:
            return self.reply(503, {})
        except Exception as exc:  # noqa: BLE001
            print("Turn failed", type(exc).__name__, flush=True)
            return self.reply(502, {})
        print(f"{event.kind} · {n} bytes · {time.monotonic() - start:.2f}s", flush=True)
        self.reply(200, response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--lan",
        action="store_true",
        help="Serve paired phone, Mac and Pi interfaces on the local network",
    )
    parser.add_argument("--exit-on-eof", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    with ThreadingHTTPServer((host, 8765), Handler) as server:
        brain = Brain()
        server.core = Core(brain, request_service)
        server.model = brain.model
        server.code = secrets.token_hex(4) if args.lan else ""
        address = socket.gethostname().split(".")[0] + ".local" if args.lan else host
        print(
            f"Postie Home · {address}   {server.code}\nKeep this window open. Control-C stops the bridge.",
            flush=True,
        )
        if args.exit_on_eof:
            # Closing the Mac window closes the pipe, even when uv is our parent.
            def watch_window():
                sys.stdin.buffer.read(1)
                server.shutdown()

            threading.Thread(target=watch_window, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
