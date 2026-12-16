"""Exercise Home scheduling independently of calendar ownership and speaker availability."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from core import Core, Stale
from events import Event
from schedule import Schedule
from server import trace_event

BASE = datetime.fromisoformat("2031-03-04T08:00:00-08:00")
MEETING = {
    "id": "m",
    "title": "Lunch",
    "start": "2031-03-05T12:00:00-08:00",
    "location": "San Jose City Hall, CA",
}
ACTIONS = ["agenda", "reminder"]
TRIP = {
    "skill": "directions",
    "eventRef": "1",
    "origin": "Oakland City Hall, CA",
    "mode": "driving",
    "leadMinutes": "15",
    "wantReminder": "yes",
}
ETA = {
    "seconds": 2701,
    "origin": "Oakland City Hall",
    "destination": "San Jose City Hall",
}


class Planning(TestCase):
    def setUp(self):
        self.time = BASE
        self.clock = 1
        self.seq = 0
        self.model = Mock()
        self.service = Mock()
        self.agenda = [MEETING]
        self.lookup = Mock(return_value=ETA)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.restart()

    def restart(self):
        schedule = Schedule(self.root / "speech.sqlite3", lookup=self.lookup)
        self.addCleanup(schedule.db.close)
        self.home = Core(
            self.model,
            self.service,
            clock=lambda: self.clock,
            wall=lambda: self.time,
            schedule=schedule,
        )

    def advance(self, seconds):
        self.time += timedelta(seconds=seconds)
        self.clock += seconds

    def ready(self, **fields):
        return self.send("ready", **{"speak": True, **fields})

    def pending(self):
        return self.home.schedule.upcoming(self.time)

    def send(self, kind, **fields):
        self.seq += 1
        payload = {
            "session": "desk",
            "visit": 1,
            "seq": self.seq,
            "kind": kind,
            "actions": ACTIONS,
            "speaker": True,
        }
        if self.agenda is not None:
            payload["agenda"] = self.agenda
        return self.home.handle(Event.parse({**payload, **fields}))

    def approve(self, response):
        return self.send("approve", token=response["reply"]["card"]["id"])["command"]

    def test_calendar_read_resumes_spoken_request_without_alarm(self):
        self.agenda = None
        self.model.decide.side_effect = [
            {"skill": "agenda"},
            {"skill": "announce", "eventRef": "1", "leadMinutes": "30"},
        ]
        question = "Remind me half an hour before tomorrow’s lunch."
        read = self.approve(self.send("question", text=question))
        self.agenda = [MEETING]
        answer = self.send("result", outcome="ok", token=read["id"])
        context = self.model.decide.call_args.args[0]
        self.assertEqual(context["message"], question)
        self.assertIn("reminder", context["deviceActions"])
        self.assertNotIn("agenda", context["deviceActions"])
        self.assertIn(MEETING["location"], str(context))
        self.assertIn("announce", context["homeActions"])
        self.assertNotIn("card", answer["reply"])
        self.assertIn("11:30", answer["reply"]["speech"])
        self.assertEqual(len(self.pending()), 1)

    def schedule(self, **decision):
        self.model.decide.return_value = {**TRIP, **decision}
        result = self.send("question", text="Remind me before my trip")
        self.assertNotIn("command", result)
        self.assertNotIn("card", result["reply"])
        self.send("delivered", receipt=result["reply"]["delivery"])
        return result["reply"]["speech"]

    def test_drive_persists_and_one_available_speaker_receipts_after_restart(self):
        answer = self.schedule()
        self.assertIn("46 minutes", answer)
        self.assertIn("10:59", answer)
        self.lookup.assert_called_once_with(
            TRIP["origin"],
            MEETING["location"],
            "driving",
            datetime.fromisoformat("2031-03-05T11:45:00-08:00"),
        )
        self.schedule()
        self.assertEqual(len(self.pending()), 1)
        self.restart()
        self.advance(27 * 3600 - 61)
        self.assertNotIn("reply", self.ready())
        self.advance(1)
        self.assertNotIn("reply", self.ready(speak=False))
        self.assertNotIn("reply", self.ready(speaker=False))
        self.model.speak.return_value = "test"
        reply = self.ready()["reply"]
        self.assertIn("Lunch", reply["speech"])
        self.assertIn("10:59", reply["speech"])
        self.model.speak.assert_called_once()
        self.assertNotIn("reply", self.ready(session="another"))
        self.send("delivered", receipt=reply["delivery"])
        self.restart()
        self.advance(65)
        self.assertNotIn("reply", self.ready())
        self.assertEqual(self.pending(), [])
        self.service.assert_not_called()

    def test_speaker_without_device_tools_can_schedule_and_lose_its_visit(self):
        self.agenda = None
        self.model.decide.return_value = {
            "skill": "announce",
            "title": "Check the kiln",
            "due": (self.time + timedelta(minutes=3)).isoformat(),
        }
        direct = self.send(
            "question", text="Remind me in three minutes to check the kiln", actions=[]
        )
        self.assertNotIn("card", direct["reply"])
        self.assertNotIn("command", direct)
        self.send("lost", visit=2)
        self.advance(180)
        self.model.speak.return_value = "sound"
        reply = self.ready(actions=[], visit=2)["reply"]
        self.assertIn("kiln", reply["speech"])
        self.assertEqual(self.model.decide.call_count, 1)
        self.lookup.assert_not_called()
        self.assertNotIn(
            "reply", self.ready(visit=2, actions=[], receipt=reply["delivery"])
        )
        self.assertFalse(self.pending())

    def test_calendar_offer_cannot_schedule_and_planned_event_does_not_interrupt(self):
        self.advance(8 * 3600)
        self.model.decide.return_value = {
            **TRIP,
            "speech": "Where will you start?",
            "initiative": "speak",
            "mood": "curious",
        }
        reply = self.send("observation", signal="sample", facing=True)["reply"]
        self.assertEqual(reply["speech"], "Where will you start?")
        self.lookup.assert_not_called()
        self.assertFalse(self.pending())
        self.schedule()
        self.restart()
        self.advance(100)
        self.assertNotIn(
            "reply", self.send("observation", signal="sample", facing=True)
        )

    def test_route_only_walking_and_different_task_across_midnight(self):
        self.agenda = [dict(MEETING, title="Train", start="2031-03-05T00:30:00-08:00")]
        self.assertIn("11:29 PM", self.schedule(mode="walking", wantReminder="no"))
        self.assertEqual(self.lookup.call_args.args[2], "walking")
        self.assertFalse(self.pending())
        self.assertIn("11:09 PM", self.schedule(prepMinutes="20"))
        self.assertIn("Train", self.pending()[0]["text"])

    def test_failed_lookup_missing_input_and_past_departure_do_not_schedule(self):
        for change in (
            {"origin": ""},
            {"eventRef": "2"},
            {"mode": "flying"},
            {"leadMinutes": "-3"},
        ):
            self.schedule(**change)
        self.lookup.assert_not_called()
        for seconds in [True, -10, 0, "99", 999999999]:
            self.lookup.return_value = dict(ETA, seconds=seconds)
            self.assertIn("couldn’t verify", self.schedule())
        self.lookup.return_value = ETA
        self.time = datetime.fromisoformat("2031-03-05T11:05:00-08:00")
        self.assertIn("passed", self.schedule())
        self.assertFalse(self.pending())

    def test_interrupted_delivery_retries_missing_meeting_never_prompts_departure(self):
        self.schedule()
        self.advance(27 * 3600 - 60)
        self.agenda = []
        reply = self.ready()["reply"]
        self.assertIn("changed", reply["speech"])
        self.assertNotIn("leave", reply["speech"])
        self.send("interrupt")
        self.advance(5)
        self.assertNotIn("reply", self.ready())
        self.advance(56)
        retry = self.ready()["reply"]
        self.assertNotEqual(retry["delivery"], reply["delivery"])
        self.send("delivered", receipt=reply["delivery"])
        self.assertTrue(self.pending())
        self.send("delivered", receipt=retry["delivery"])
        self.assertFalse(self.pending())

    def test_cancel_and_expiry(self):
        self.schedule()
        self.model.decide.return_value = {
            "skill": "cancelAnnouncement",
            "reminderRef": self.pending()[0]["reminderRef"],
        }
        self.send("question", text="Cancel my reminder")
        self.assertFalse(self.pending())
        self.schedule()
        self.advance(30 * 3600)
        self.assertNotIn("reply", self.ready())
        self.assertFalse(self.pending())

    def test_late_lookup_on_loss_must_not_schedule(self):
        def lose(*args):
            self.send("lost", visit=2)
            return ETA

        self.lookup.side_effect = lose
        with self.assertRaises(Stale):
            self.schedule()
        self.assertFalse(self.pending())

    def test_trace_links_delivery_to_reply_and_reports_failure_without_media(self):
        path = self.root / "turns.jsonl"
        event = Event("s", 1, 1, "question", text="What time?", image="image-secret")
        trace_event(
            path,
            event,
            {
                "reply": {
                    "speech": "noon",
                    "audio": "sound-secret",
                    "delivery": "secret",
                }
            },
            200,
            1.2,
        )
        trace_event(path, Event("s", 1, 2, "delivered", receipt="secret"), {}, 200, 0.1)
        trace_event(path, event, {}, 502, 12)
        trace_event(path, Event("s", 1, 3, "ready"), {}, 200, 0.1)
        first, ack, failed = map(json.loads, path.read_text().splitlines())
        self.assertEqual(first["user"], "What time?")
        self.assertEqual(first["reply"], "noon")
        self.assertEqual(first["delivery"], ack["receipt"])
        self.assertNotIn("secret", path.read_text())
        self.assertEqual(failed["status"], 502)

    def test_early_opportunity_is_separate_from_imminent_and_requires_delivery(self):
        self.time += timedelta(hours=8)
        self.model.decide.return_value = {
            "speech": "Will you be driving?",
            "initiative": "speak",
            "mood": "curious",
        }

        def observe():
            self.clock += 65
            return self.send("observation", signal="sample", facing=True)

        for location in ("", "https://meet.example/meeting", "Zoom"):
            self.agenda = [dict(MEETING, location=location)]
            self.assertNotIn("reply", observe())
        self.agenda = [MEETING]
        first = observe()["reply"]
        self.assertEqual(first["appointment"], "m")
        self.assertEqual(self.model.decide.call_args.args[0]["cue"], "travelPlanning")
        self.send("delivered", receipt=first["delivery"])
        self.assertNotIn("reply", observe())
        self.time = datetime.fromisoformat(MEETING["start"]) - timedelta(minutes=8)
        self.assertEqual(observe()["reply"]["appointment"], "m")
        self.assertEqual(self.model.decide.call_args.args[0]["cue"], "upcomingEvent")
