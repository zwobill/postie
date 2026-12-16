"""Test background updates against device activity, including concurrent calls."""

import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

from core import Core, Stale
from events import Event
from gemini import Brain
from hermes_service import request_service


class HouseholdTest(unittest.TestCase):
    def setUp(self):
        self.now = 1
        self.seq = 0
        self.brain = Mock()
        self.answer = {
            "speech": "Your collection is ready.",
            "mood": "happy",
            "initiative": "speak",
        }
        self.brain.decide.return_value = self.answer
        self.core = Core(self.brain, request_service, clock=lambda: self.now)

    def publish(self, revision=1, summary="Kiln is cool", **changes):
        payload = {
            "kind": "fact",
            "source": "studio",
            "key": "A",
            "revision": revision,
            "ttl": 90,
            "summary": summary,
        }
        return self.core.handle(Event.parse({**payload, **changes}))

    def send(self, kind="observation", session="phone", **fields):
        self.seq += 1
        if kind == "observation":
            fields.update(signal="sample", facing=True)
        return self.core.handle(
            Event.parse(
                {
                    "kind": kind,
                    "session": session,
                    "visit": 1,
                    "seq": self.seq,
                    **fields,
                }
            )
        )

    def test_invalid_updates_never_enter_a_session(self):
        for change in [
            {"revision": True},
            {"key": ""},
            {"source": " "},
            {"summary": {}},
            {"summary": " " * 4},
            {"ttl": 0},
            {"ttl": 2.5},
            {"actions": ["agenda"]},
            {"session": "desk"},
            {"token": "execute"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.publish(**change)
        self.assertFalse(self.core.sessions)
        self.assertFalse(self.core.household.entries)

    def test_withdrawal_and_reordered_updates_are_idempotent(self):
        with self.core.slots, self.core.slots:
            self.assertTrue(self.publish()["accepted"])
            self.assertFalse(self.publish(summary="Changed")["accepted"])
            self.assertTrue(self.publish(3, None)["accepted"])
            self.assertEqual(self.publish(2), {"accepted": False, "revision": 3})
        self.assertNotIn("reply", self.send())
        self.brain.decide.assert_not_called()

    def test_source_keys_are_independent_and_reach_service_as_data(self):
        self.publish()
        self.publish(source="other", summary="Another event")
        self.brain.decide.return_value = {**self.answer, "skill": "service"}
        with patch("hermes_service.subprocess.run") as worker:
            worker.return_value.stdout = json.dumps(self.answer)
            self.send("question", text="Use my configured procedure.")
        request = json.loads(worker.call_args.kwargs["input"])
        self.assertEqual(request["history"], [])
        self.assertEqual(request["question"], "Use my configured procedure.")
        self.assertEqual(
            {e["source"] for e in request["household_updates"]}, {"studio", "other"}
        )

    def test_update_during_question_does_not_take_the_floor(self):
        started, release = threading.Event(), threading.Event()

        def wait(context, image):
            started.set()
            if not release.wait(3):
                raise TimeoutError
            return self.answer

        self.brain.decide.side_effect = wait
        with ThreadPoolExecutor() as pool:
            turn = pool.submit(self.send, "question", text="Wait")
            self.assertTrue(started.wait(1))
            try:
                self.publish()
                self.assertNotIn("reply", self.send())
            finally:
                release.set()
            self.assertEqual(turn.result()["reply"]["speech"], self.answer["speech"])
        self.brain.decide.assert_called_once()

    def test_simultaneous_interfaces_release_after_cancel_and_consume_on_receipt(self):
        self.publish()

        def simultaneous(context, image):
            self.assertNotIn("reply", self.send(session="mac"))
            return self.answer

        self.brain.decide.side_effect = simultaneous
        self.send()
        self.brain.decide.side_effect = None
        self.assertNotIn("reply", self.send(session="mac"))
        self.send("interrupt")
        token = self.send(session="mac")["reply"]["delivery"]
        self.send("delivered", session="mac", receipt=token)
        self.now += 20
        self.assertNotIn("reply", self.send())
        self.publish(revision=2)
        self.assertIn("reply", self.send())

    def test_replaced_during_inference_prevents_synthesis(self):
        self.publish()

        def replace(context, image):
            self.publish(2, None)
            return self.answer

        self.brain.decide.side_effect = replace
        self.assertNotIn("reply", self.send(speak=True))
        self.brain.speak.assert_not_called()

    def test_expired_during_speech_generation_prevents_output(self):
        self.publish(ttl=10)

        def slow(*args):
            self.now += 10
            return "audio"

        self.brain.speak.side_effect = slow
        self.assertNotIn("reply", self.send(speak=True))
        self.assertIsNone(self.core.sessions["phone"].pending)

    def test_loss_during_generation_invalidates_offer(self):
        self.publish()

        def leave(context, image):
            self.send("lost")
            return self.answer

        self.brain.decide.side_effect = leave
        with self.assertRaises(Stale):
            self.send()

    def test_no_implicit_device_capability(self):
        brain = Brain.__new__(Brain)
        brain.generate = Mock(return_value=[{"text": json.dumps(self.answer)}])
        for actions, expected in [
            ([], ["none", "service"]),
            (["unregistered", "agenda"], ["none", "service", "agenda"]),
        ]:
            brain.decide({"deviceActions": actions}, None)
            schema = brain.generate.call_args.args[1]["generationConfig"][
                "responseSchema"
            ]
            self.assertEqual(schema["properties"]["skill"]["enum"], expected)
            self.assertNotIn("due", schema["properties"])
