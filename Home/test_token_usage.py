"""Check usage through Home with isolated storage and synthetic provider responses."""

import json
import sqlite3
import threading
import unittest
from contextlib import closing
from datetime import date, timedelta
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import token_usage as usage
from core import Core
from events import Event
from gemini import Brain
from hermes_service import request_service
from server import Handler


def response(part, metadata, finish="STOP"):
    result = Mock()
    result.json.return_value = {
        "usageMetadata": metadata,
        "candidates": [{"finishReason": finish, "content": {"parts": [part]}}],
    }
    return result


class UsageTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "usage.sqlite3"

    def start(self, *responses):
        brain = Brain.__new__(Brain)
        brain.base = "unused"
        brain.session = Mock()
        brain.session.post.side_effect = responses
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        server.usage_path = self.path
        server.code = ""
        server.core = Core(brain, request_service)
        thread = threading.Thread(
            target=server.serve_forever, args=(0.02,), daemon=True
        )
        thread.start()
        self.addCleanup(server.shutdown)
        self.address = server.server_address
        return brain.session.post

    def send(self, path="/events", **event):
        with closing(HTTPConnection(*self.address, timeout=2)) as client:
            if event:
                body = dict(session="room", visit=1, **event)
                client.request("POST", path, json.dumps(body))
            else:
                client.request("GET", path)
            result = client.getresponse()
            return result.status, result.read().decode()

    def test_quiet_turn_counts_subsets_once_and_polling_is_free(self):
        post = self.start(
            response(
                {"text": '{"speech":"","addressee":"other","mood":"gentle"}'},
                {
                    "promptTokenCount": 10,
                    "cachedContentTokenCount": 3,
                    "candidatesTokenCount": 4,
                    "thoughtsTokenCount": 2,
                    "totalTokenCount": 16,
                },
            )
        )
        self.send(kind="ready", seq=1, speaker=True, speak=True)
        self.assertFalse(self.path.exists())
        status, body = self.send(
            kind="question",
            seq=2,
            microphone=True,
            text="Postie, private transcript",
            speak=True,
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["reply"]["speech"], "")
        report = usage.summary(self.path)
        self.assertEqual(report["activities"][0]["trigger"], "microphone")
        self.assertEqual(report["outcomes"][0]["outcome"], "quiet")
        totals = report["totals"]
        self.assertEqual(
            [totals[k] for k in ("input", "output", "total", "cached", "reasoning")],
            [10, 6, 16, 3, 2],
        )
        self.assertNotIn(b"private transcript", self.path.read_bytes())
        for period in usage.PERIODS:
            status, body = self.send("/usage?period=" + period)
            self.assertEqual(status, 200)
            self.assertIn("16 reported tokens", body)
        self.assertEqual(self.send("/usage?period=invalid")[0], 400)
        self.assertEqual(post.call_count, 1)
        self.assertEqual(usage.summary(self.path), report)

    def test_service_and_synthesis_are_separate_even_if_audio_invalid(self):
        self.start(
            response(
                {"text": '{"speech":"","skill":"service","mood":"happy"}'},
                {"totalTokenCount": 20},
            ),
            response(
                {"inlineData": {"mimeType": "audio/wav", "data": "AAAA"}},
                {
                    "promptTokenCount": 7,
                    "candidatesTokenCount": 6,
                    "totalTokenCount": 13,
                    "candidatesTokensDetails": [{"modality": "AUDIO", "tokenCount": 6}],
                },
            ),
        )
        worker = {
            "speech": "Which account?",
            "model": "fixture",
            "usage": {
                "api_calls": 3,
                "prompt_tokens": 100,
                "completion_tokens": 40,
                "total_tokens": 140,
                "cache_read_tokens": 10,
                "reasoning_tokens": 20,
            },
        }
        with patch(
            "hermes_service.subprocess.run",
            return_value=Mock(stdout=json.dumps(worker)),
        ):
            status, body = self.send(
                kind="question", seq=1, text="Connect email", speak=True
            )
        self.assertEqual(status, 200)
        self.assertIn("Which account?", body)
        self.assertNotIn("usage", body)
        self.assertNotIn(
            "Which account?", self.path.read_bytes().decode(errors="ignore")
        )
        report = usage.summary(self.path)
        self.assertEqual(
            [row["stage"] for row in report["models"]],
            ["service", "decision", "speech"],
        )
        totals = report["totals"]
        self.assertEqual(
            [totals[k] for k in ("records", "calls", "total", "audio")], [3, 5, 173, 6]
        )

    def test_incomplete_result_keeps_reported_usage_and_timeout_is_unknown(self):
        self.start(response({}, {"totalTokenCount": 14}, "MAX_TOKENS"), TimeoutError())
        for seq, status in enumerate((502, 504), 1):
            self.assertEqual(self.send(kind="question", seq=seq, text="Hi")[0], status)
        row = usage.summary(self.path)["outcomes"][0]
        self.assertEqual(
            (row["outcome"], row["total"], row["missing"]), ("error", 14, 1)
        )

    def test_overlapping_turns_stale_image_and_calendar_periods(self):
        event = Event("room", 1, 1, "observation", signal="lookBack")
        with usage.capture() as old:
            with usage.capture() as new:
                usage.google(
                    "new", "decision", {"usageMetadata": {"totalTokenCount": 7}}
                )
            usage.google(
                "old",
                "decision",
                {
                    "usageMetadata": {
                        "promptTokensDetails": [
                            {"modality": "IMAGE", "tokenCount": 12}
                        ],
                        "totalTokenCount": 19,
                    }
                },
            )
        usage.save(self.path, old, event, 409, {})
        usage.save(self.path, new, event, 200, {})
        report = usage.summary(self.path)
        stale = next(row for row in report["outcomes"] if row["outcome"] == "stale")
        self.assertEqual((stale["total"], stale["image"]), (19, 12))
        with closing(sqlite3.connect(self.path)) as db, db:
            for model, offset in (("old", 7), ("new", 6)):
                day = date.today() - timedelta(days=offset)
                db.execute(
                    "UPDATE usage SET at=? WHERE model=?", (day.isoformat(), model)
                )
        self.assertEqual(usage.summary(self.path)["totals"]["total"], 0)
        self.assertEqual(usage.summary(self.path, "week")["totals"]["total"], 7)
        self.assertEqual(usage.summary(self.path, "all")["totals"]["total"], 26)

    def test_unavailable_ledger_preserves_reply(self):
        self.path.mkdir()
        self.start(response({"text": '{"speech":"Hi","mood":"happy"}'}, {}))
        status, body = self.send(kind="question", seq=1, text="Hello")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["reply"]["speech"], "Hi")
