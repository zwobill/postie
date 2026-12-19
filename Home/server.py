# /// script
# requires-python = ">=3.11"
# dependencies = ["google-auth[requests]==2.55.1", "pillow==12.3.0"]
# ///
"""HTTP transport for the single Postie Home backend."""

import argparse
import hashlib
import json
import os
import secrets
import socket
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import token_usage
from core import Busy, Core, Stale
from events import Event
from gemini import Brain
from hermes_service import request_service
from household import Presence
from schedule import Schedule


def trace_event(path, event, response, status, elapsed):
    """Record submitted turns and playback receipts without media or access tokens."""
    if not path or not isinstance(event, Event):
        return
    reply = response.get("reply", {})
    if status == 200 and event.kind == "ready" and not reply:
        return
    row = {
        "at": datetime.now().astimezone().isoformat(),
        "session": event.session,
        "visit": event.visit,
        "seq": event.seq,
        "kind": event.kind,
        "status": status,
        "seconds": round(elapsed, 3),
    }

    def tag(token):
        return hashlib.sha256(token.encode()).hexdigest()[:16] if token else None

    fields = {
        "user": event.text,
        "signal": event.signal,
        "input": "microphone" if event.microphone else None,
        "assessment": reply.get("assessment")
        or ("postie" if event.microphone and reply.get("speech") else None),
        "reply": reply.get("speech"),
        "face": reply.get("face"),
        "voice": reply.get("voiceName"),
        "operation": response.get("command", {}).get("operation"),
        "proposed": reply.get("card", {}).get("button"),
        "outcome": event.outcome,
        "delivery": tag(reply.get("delivery")),
        "receipt": tag(event.receipt),
    }
    row.update({k: v for k, v in fields.items() if v})
    try:
        with open(path, "a", encoding="utf-8") as log:
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as exc:
        print("Trace unavailable", type(exc).__name__, flush=True)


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

    def do_GET(self):
        target = urlsplit(self.path)
        path = getattr(self.server, "usage_path", None)
        if target.path != "/usage" or self.client_address[0] != "127.0.0.1" or not path:
            return self.reply(404, {})
        period = parse_qs(target.query).get("period", ["today"])[0]
        if period not in token_usage.PERIODS:
            return self.reply(400, {})
        raw = token_usage.page(token_usage.summary(path, period)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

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
        response, status = {}, 200
        try:
            with token_usage.capture() as usage:
                response = self.server.core.handle(event)
        except Stale:
            status = 409
        except Busy:
            status = 503
        except TimeoutError as exc:
            print("Turn timed out", type(exc.__cause__ or exc).__name__, flush=True)
            status = 504
        except Exception as exc:  # noqa: BLE001
            print("Turn failed", type(exc).__name__, flush=True)
            status = 502
        elapsed = time.monotonic() - start
        token_usage.save(
            getattr(self.server, "usage_path", None), usage, event, status, response
        )
        trace_event(
            getattr(self.server, "trace", None), event, response, status, elapsed
        )
        if event.kind != "ready" or response.get("reply") or status != 200:
            print(f"{event.kind} · {n} bytes · {elapsed:.2f}s", flush=True)
        self.reply(status, response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--lan",
        action="store_true",
        help="Serve paired phone, Mac and Pi interfaces on the local network",
    )
    parser.add_argument("--exit-on-eof", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--shared-memory",
        action="store_true",
        help="Remember delivered chats across all clients of this household (requires blackbox-memory)",
    )
    args = parser.parse_args()
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    with ThreadingHTTPServer((host, 8765), Handler) as server:
        brain = Brain()
        state = Path(
            os.environ.get("POSTIE_STATE_DIR", Path.home() / ".local/state/postie")
        )
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        server.trace = os.environ.get("POSTIE_TRACE")
        server.usage_path = state / "usage.sqlite3"
        memory = None
        if args.shared_memory:
            try:
                from chat_memory import ChatMemory
            except ModuleNotFoundError as exc:
                parser.error(
                    f"Missing {exc.name}. Run uv with --with /path/to/blackbox/memory "
                    "from the agent-storage checkout."
                )

            memory = ChatMemory(state / "chat.sqlite3")
            print(
                "Chat recall enabled · shared by all clients of this Home", flush=True
            )
        server.core = Core(
            brain,
            request_service,
            schedule=Schedule(state / "speech.sqlite3"),
            presence=Presence(state / "presence.json"),
            memory=memory,
        )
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
        finally:
            if memory:
                memory.close()


if __name__ == "__main__":
    main()
