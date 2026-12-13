"""Synthetic events and in-memory HTTP transports. No endpoint, Pi or paid API."""

import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx2

from postie_home.agent import INSTRUCTIONS, PROVIDERS, Question, TurnError, ask, fixture
from postie_home.visits import Visits


def line(seq, visit=1, kind="arrived", session="desk", **extra):
    return json.dumps(
        dict(v=1, session=session, seq=seq, event=kind, visit=visit, **extra)
    ).encode()


class VisitTests(unittest.TestCase):
    def test_visit_silence_and_return(self):
        v = Visits("desk")
        events = [
            (1, 1, "arrived"),
            (2, 1, "visible"),
            (3, 1, "lost"),
            (6, 1, "visible"),
            (7, 1, "lost"),
            (17, 1, "departed"),
            (19, 2, "arrived"),
        ]
        greetings = []
        for seq, (now, visit, kind) in enumerate(events, 1):
            self.assertTrue(v.receive(line(seq, visit, kind), now))
            if v.take_greeting(now):
                greetings.append(now)
        self.assertEqual(greetings, [1, 19])

    def test_reconnect_suppresses_until_observed_absence(self):
        v = Visits("new", armed=False)
        self.assertFalse(v.receive(line(1), 0))
        self.assertTrue(v.receive(line(1, session="new"), 1))
        self.assertIsNone(v.take_greeting(1))
        v.receive(line(2, kind="departed", session="new"), 12)
        v.receive(line(3, 2, session="new"), 13)
        self.assertTrue(v.take_greeting(13))

    def test_duplicate_and_out_of_order_do_not_rearm(self):
        v = Visits("desk")
        v.receive(line(1), 0)
        self.assertTrue(v.take_greeting(0))
        self.assertFalse(v.receive(line(1), 1))
        v.receive(line(2, 2), 1)
        self.assertIsNone(v.take_greeting(1))

    def test_quiet_arrival_cannot_be_replayed(self):
        v = Visits("desk", quiet=True)
        v.receive(line(1), 0)
        v.mute(False)
        self.assertIsNone(v.take_greeting(1))

    def test_pending_greeting_is_invalidated(self):
        for event in ("lost", "stopped", "mute", "expired", "gap", "disconnect"):
            with self.subTest(event=event):
                v = Visits("desk")
                v.receive(line(1), 0)
                if event == "mute":
                    v.mute(True)
                    v.mute(False)
                elif event == "disconnect":
                    v.disconnect()
                elif event == "gap":
                    v.receive(line(3, kind="visible"), 1)
                elif event == "expired":
                    v.receive(line(2, kind="visible"), 3)
                else:
                    v.receive(line(2, kind=event), 1)
                self.assertIsNone(v.take_greeting(3 if event == "expired" else 1))

    def test_no_open_ended_device_payload(self):
        for raw in (
            line(1, image="photo"),
            line(True),
            line(1, kind="drive"),
            line(1).replace(b'"v": 1', b'"v": 2'),
            b"?" * 513,
            b"not json",
        ):
            v = Visits("desk")
            self.assertFalse(v.receive(raw, 0))
            self.assertTrue(v.closed)


def response(message, finish="stop"):
    return httpx2.Response(
        200,
        json={
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "created": 1,
            "model": "synthetic",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": finish,
                    "message": {"role": "assistant", **message},
                }
            ],
        },
    )


class InferenceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        keys = {
            "GEMINI_API_KEY": "mock-google",
            "OPENAI_API_KEY": "mock-openai",
            "OPENAI_BASE_URL": "https://wrong.invalid",
            "OPENAI_PROJECT_ID": "private",
        }
        variables = patch.dict(os.environ, keys)
        variables.start()
        self.addCleanup(variables.stop)
        self.q = Question("openai", "synthetic", "Paper ideas?")

    async def test_fixture_with_keys_does_not_open_network(self):
        with patch("socket.socket.connect", side_effect=AssertionError) as connect:
            self.assertIn("paper", await fixture())
            connect.assert_not_called()

    async def test_refusal_never_reaches_transport(self):
        with self.assertRaisesRegex(TurnError, "denied"):
            await ask(
                self.q, lambda _: False, transport=httpx2.MockTransport(self.fail)
            )

    async def test_hosted_question_without_preview(self):
        requests = []

        def capture(request):
            requests.append(request)
            return response({"content": "Try origami."})

        self.assertEqual(
            await ask(self.q, transport=httpx2.MockTransport(capture)), "Try origami."
        )
        self.assertEqual(len(requests), 1)
        self.assertEqual(json.loads(requests[0].content), self.q.payload())

    async def test_request_matches_preview_for_both_providers(self):
        for provider, (base, variable) in PROVIDERS.items():
            q = Question(provider, "synthetic", "Paper ideas?")
            previews, sent = [], []

            def capture(r, sent=sent):
                sent.append(r)
                return response({"content": "Try origami."})

            def approve(preview, previews=previews):
                previews.append(preview)
                return True

            answer = await ask(q, approve, transport=httpx2.MockTransport(capture))
            self.assertEqual(answer, "Try origami.")
            self.assertEqual(len(sent), 1)
            self.assertEqual(len(previews), 1)
            r = sent[0]
            self.assertEqual(str(r.url), base + "chat/completions")
            self.assertEqual(
                r.headers["authorization"], "Bearer " + os.environ[variable]
            )
            self.assertNotIn("openai-project", r.headers)
            self.assertNotIn(os.environ[variable], previews[0])
            body = json.loads(r.content)
            self.assertEqual(json.loads(previews[0].split("\n", 1)[1]), body)
            self.assertEqual(
                body["messages"],
                [
                    {"role": "system", "content": INSTRUCTIONS},
                    {"role": "user", "content": q.text},
                ],
            )
            self.assertNotIn("tools", body)
            if provider == "openai":
                self.assertIs(body["store"], False)

    async def test_no_retry_or_secondary_provider(self):
        for status in (307, 429, 500):
            calls = []

            def fail(r, calls=calls, status=status):
                calls.append(r)
                return httpx2.Response(
                    status,
                    headers={"Location": "https://wrong.invalid"},
                    json={"error": {"message": "private example"}},
                )

            with self.assertRaises(TurnError) as caught:
                await ask(self.q, lambda _: True, transport=httpx2.MockTransport(fail))
            self.assertNotIn("private example", str(caught.exception))
            self.assertEqual(len(calls), 1)

    async def test_tool_calls_and_unsafe_terminal_text_do_not_pass(self):
        tool = {
            "type": "function",
            "id": "x",
            "function": {"name": "drive", "arguments": "{}"},
        }
        for invalid in (
            response({"content": "\x1b[2J"}),
            response({"content": "x" * 1201}),
            response({"tool_calls": [tool]}, "tool_calls"),
            response({"content": "unfinished"}, "length"),
        ):
            with self.assertRaises(TurnError):
                await ask(
                    self.q,
                    lambda _: True,
                    transport=httpx2.MockTransport(lambda r, item=invalid: item),
                )

    async def test_unapproved_context_is_blocked_before_transport(self):
        calls = []

        def capture(request):
            calls.append(request)
            return response({"content": "unexpected"})

        # Simulate an added body field in a future SDK or renderer.
        with (
            patch.object(Question, "payload", return_value={"model": "synthetic"}),
            self.assertRaises(TurnError),
        ):
            await ask(self.q, lambda _: True, transport=httpx2.MockTransport(capture))
        self.assertEqual(calls, [])

    async def test_missing_key_never_uses_other_provider(self):
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
            self.assertRaisesRegex(TurnError, "missing"),
        ):
            await ask(self.q, lambda _: True, transport=httpx2.MockTransport(self.fail))

    async def test_deadline_and_cancel(self):
        started = asyncio.Event()

        async def delayed(request):
            started.set()
            await asyncio.sleep(1)
            return response({"content": "late"})

        http = httpx2.MockTransport(delayed)
        with self.assertRaisesRegex(TurnError, "timeout"):
            await ask(self.q, lambda _: True, transport=http, budget=0.05)
        started.clear()
        task = asyncio.create_task(ask(self.q, lambda _: True, transport=http))
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

    def test_question_validation(self):
        for text in ("", "x" * 1001, "ok\x1b[2J"):
            with self.assertRaises(ValueError):
                Question("openai", "test", text)


if __name__ == "__main__":
    unittest.main()
