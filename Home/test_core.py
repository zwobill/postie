"""Exercise the same Home event path with observable model and OS boundaries."""

import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

from core import Core, Stale
from events import Appointment, Event

ANSWER = {"speech": "Answer", "mood": "happy"}
DRAFT = {
    **ANSWER,
    "skill": "reminder",
    "title": "Call the vet",
    "due": "2099-12-14T10:00:00-08:00",
}


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.now = 1.0
        self.wall = datetime(2026, 12, 14, 9, tzinfo=UTC)
        self.brain, self.service = Mock(), Mock()
        self.brain.decide.return_value = ANSWER
        self.brain.speak.return_value = "audio"
        self.service.return_value = {"speech": "Service answer", "mood": "gentle"}
        self.core = Core(
            self.brain, self.service, clock=lambda: self.now, wall=lambda: self.wall
        )
        self.seq = 0

    def send(self, kind, session="phone", visit=1, **fields):
        self.seq += 1
        return self.core.handle(Event(session, visit, self.seq, kind, **fields))

    @property
    def context(self):
        return self.brain.decide.call_args.args[0]

    def test_silent_face_is_one_decision_and_only_delivered_faces_enter_history(self):
        face = {
            "left": "wink",
            "right": "star",
            "brows": "oneUp",
            "mouth": "grin",
            "accent": "blush",
            "tilt": 6,
        }
        self.brain.decide.return_value = {
            **ANSWER,
            "speech": "",
            "face": face,
            "addressee": "postie",
        }

        def ask(text, receipt=""):
            return self.send(
                "question",
                text=text,
                speak=True,
                expressions=True,
                microphone=True,
                receipt=receipt,
            )["reply"]

        first = ask("Postie, give me a wink")
        self.assertEqual(first["face"], face)
        self.assertTrue(self.context["expressions"])
        self.assertEqual(self.brain.decide.call_count, 1)
        second = ask("Hey Postie, make a face silently")
        self.assertEqual(self.context["recent_dialogue"], [])
        ask("Another one", second["delivery"])
        history = self.context["recent_dialogue"]
        self.assertEqual(history[0], "You: Hey Postie, make a face silently")
        self.assertIn("left=wink", history[1])
        self.assertNotIn("give me a wink", str(history))
        self.brain.speak.assert_not_called()
        self.service.assert_not_called()

    def test_face_never_overrides_quiet_or_a_client_without_expressions(self):
        face = {
            "left": "star",
            "right": "joy",
            "brows": "soft",
            "mouth": "flat",
            "accent": "tears",
            "tilt": 20,
            "extra": "ignore",
        }
        self.brain.decide.return_value = {
            **ANSWER,
            "face": face,
            "addressee": "other",
            "initiative": "wait",
        }
        for reply in [
            self.send(
                "question",
                text="Alex, wait",
                microphone=True,
                tapped=True,
                expressions=True,
            ),
            self.send("observation", signal="appeared", expressions=True),
        ]:
            self.assertNotIn("face", reply["reply"])
            self.assertNotIn("delivery", reply["reply"])
        old = self.send("question", text="Hi")["reply"]
        self.assertNotIn("face", old)
        self.assertNotIn("expressions", self.context)
        display = self.send("question", text="Hi", expressions=True)["reply"]
        self.assertEqual(display["face"]["tilt"], 10)
        self.assertNotIn("extra", display["face"])
        face["mouth"] = "unknown"
        fallback = self.send("question", text="One more", expressions=True)["reply"]
        self.assertNotIn("face", fallback)
        self.assertEqual(fallback["speech"], ANSWER["speech"])

    def test_reordered_receipt_commits_only_delivered_words_once(self):
        token = self.send("question", text="First")["reply"]["delivery"]
        self.send("question", text="Second", receipt=token)
        expected = ["You: First", "Postie: Answer"]
        self.assertEqual(self.context["recent_dialogue"], expected)
        self.send("delivered", receipt=token)
        self.send("interrupt")
        self.send("question", text="Third", receipt=token)
        self.assertEqual(self.context["recent_dialogue"], expected)
        self.send("question", session="pi", text="Hi")
        self.assertEqual(self.context["recent_dialogue"], [])
        self.send("question", visit=2, text="New listener", receipt=token)
        self.assertEqual(self.context["recent_dialogue"], [])
        with self.assertRaises(Stale):
            self.send("question", visit=1, text="Late")

    def test_loss_during_model_discards_handoff_without_blocking_other_sessions(self):
        started, resume = threading.Event(), threading.Event()

        def slow(context, image):
            if context["message"] == "Wait":
                started.set()
                if not resume.wait(3):
                    raise TimeoutError()
                return {**ANSWER, "skill": "service"}
            return ANSWER

        self.brain.decide.side_effect = slow
        with ThreadPoolExecutor() as pool:
            future = pool.submit(self.send, "question", text="Wait", speak=True)
            self.assertTrue(started.wait(1))
            try:
                self.send("lost", visit=2)
                live = self.send("question", session="mac", text="Hi")
                self.assertEqual(live["reply"]["speech"], "Answer")
            finally:
                resume.set()
            with self.assertRaises(Stale):
                future.result()
        self.service.assert_not_called()
        self.brain.speak.assert_not_called()

    def test_interruption_during_synthesis_discards_output(self):
        self.brain.speak.side_effect = lambda *args: self.send("interrupt")
        with self.assertRaises(Stale):
            self.send("question", text="Hello", speak=True)
        self.send("question", text="What did you hear?")
        self.assertEqual(self.context["recent_dialogue"], [])

    def test_history_limited_and_expired(self):
        for i in range(6):
            reply = self.send("question", text=str(i))["reply"]
            self.send("delivered", receipt=reply["delivery"])
        self.send("question", text="Next")
        self.assertEqual(len(self.context["recent_dialogue"]), 8)
        self.assertEqual(self.context["recent_dialogue"][0], "You: 2")
        self.now += 1801
        self.send("question", text="New")
        self.assertEqual(self.context["recent_dialogue"], [])

    def draft(self):
        self.brain.decide.return_value = DRAFT
        reply = self.send("question", text="Ask the vet", actions=("reminder",))[
            "reply"
        ]
        self.assertEqual(set(reply["card"]), {"button", "detail", "id"})
        self.assertNotIn("Saved", reply["speech"])
        return reply["card"]["id"]

    def test_exactly_one_command_and_no_unverified_completion(self):
        token = self.draft()
        with self.assertRaises(Stale):
            self.send("approve", session="pi", token=token)
        cmd = self.send("approve", token=token)["command"]
        self.assertEqual(cmd["title"], DRAFT["title"])
        self.assertEqual(cmd["due"], DRAFT["due"])
        self.assertNotEqual(cmd["id"], token)
        for kind in ("approve", "result"):
            with self.assertRaises(Stale):
                self.send(kind, token=token)
        response = self.send("result", token=cmd["id"], outcome="ok", record="id-1")
        self.assertIn("Saved", response["reply"]["speech"])
        self.assertNotIn("command", response)
        with self.assertRaises(Stale):
            self.send("result", token=cmd["id"], outcome="ok", record="id-1")
        self.brain.decide.assert_called_once()

    def test_control_and_suppressed_events_advance_the_sequence(self):
        self.send("observation", signal="sample", facing=True)
        with self.assertRaises(Stale):
            self.core.handle(Event("phone", 1, 1, "question", text="Late"))
        token = self.send("question", text="First")["reply"]["delivery"]
        self.send("delivered", receipt=token)
        with self.assertRaises(Stale):
            self.core.handle(Event("phone", 1, 3, "question", text="Repeated"))
        self.brain.decide.assert_called_once()

    def test_missing_readback_and_failure_never_repeat_or_claim_save(self):
        for outcome in ("ok", "failed", "unknown"):
            cmd = self.send("approve", token=self.draft())["command"]
            result = self.send("result", token=cmd["id"], outcome=outcome)
            self.assertNotIn("command", result)
            self.assertNotIn("Saved", result["reply"]["speech"])

    def test_decline_supersession_departure_and_expiry_retire_cards(self):
        for reason in ("interrupt", "question", "lost", "expiry"):
            token = self.draft()
            if reason == "expiry":
                self.now += 1801
            else:
                self.send(reason, text="New request" if reason == "question" else "")
            with self.assertRaises(Stale):
                self.send("approve", token=token)

    def test_unavailable_or_invalid_task_never_produces_a_card(self):
        self.brain.decide.return_value = DRAFT
        self.assertNotIn(
            "card", self.send("question", session="pi", text="My task")["reply"]
        )
        for due in ("", "2000-01-01T00:00:00Z", "2099-01-01T09:00:00"):
            self.brain.decide.return_value = dict(DRAFT, due=due)
            reply = self.send("question", text="My task", actions=("reminder",))[
                "reply"
            ]
            self.assertNotIn("card", reply)

    def test_calendar_grant_resumes_original_request_with_actual_snapshot(self):
        self.brain.decide.side_effect = [{**ANSWER, "skill": "agenda"}, ANSWER]
        question = "Am I free tomorrow?"
        card = self.send("question", text=question, actions=("agenda",))["reply"][
            "card"
        ]
        cmd = self.send("approve", token=card["id"])["command"]
        self.assertEqual(cmd["operation"], "agenda")
        result = self.send("result", token=cmd["id"], outcome="ok", agenda=())
        self.assertEqual(result["reply"]["speech"], "Answer")
        self.assertEqual(self.context["message"], question)
        self.assertEqual(self.context["schedule"], [])

    def test_announcement_requires_delivery_and_current_meeting(self):
        agenda = tuple(
            Appointment(str(n), "Meeting", self.wall + timedelta(seconds=n))
            for n in (5, 420, 720)
        )

        def observe():
            return self.send(
                "observation", signal="sample", agenda=agenda, speak=True, facing=True
            )

        self.brain.decide.return_value = {
            **ANSWER,
            "initiative": "speak",
        }
        reply = observe()["reply"]
        self.assertEqual(reply["appointment"], "420")
        self.assertEqual(self.context["cue"], "upcomingEvent")
        self.assertNotIn("reply", observe())
        self.now += 20
        token = observe()["reply"]["delivery"]
        self.send("delivered", receipt=token)
        self.now += 20
        self.assertNotIn("reply", observe())
        self.assertEqual(self.brain.decide.call_count, 2)

    def test_sensors_report_edges_and_home_selects_when_to_speak(self):
        self.send("observation", signal="appeared", speak=True)
        self.assertEqual(self.context["cue"], "arrival")
        self.send("observation", signal="parted", speak=True, facing=True)
        self.brain.decide.assert_called_once()
        self.now += 5
        self.send("observation", signal="parted", speak=True, facing=True)
        self.assertEqual(self.context["cue"], "aboutToSpeak")
        self.send("lost", visit=2)
        self.now += 5
        self.send(
            "observation",
            visit=2,
            signal="appeared",
            absence=2,
            speak=True,
            facing=True,
        )
        self.assertEqual(self.context["cue"], "lookBack")
        self.send("lost", visit=3)
        self.now += 12
        self.send("observation", visit=3, signal="appeared", absence=11, speak=True)
        self.assertEqual(self.context["cue"], "arrival")
