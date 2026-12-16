"""Home decides when speech is worth the interruption and who is speaking to it."""

from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from core import Core
from events import Appointment, Event
from household import Fact, Presence
from schedule import Booking


class Attention(TestCase):
    def setUp(self):
        self.time = datetime.fromisoformat("2031-03-04T16:10:00-08:00")
        self.tick = 0
        self.seq = 0
        self.model, self.service = Mock(), Mock()
        self.home = Core(
            self.model, self.service, clock=lambda: self.tick, wall=lambda: self.time
        )
        self.addCleanup(self.home.schedule.db.close)
        self.agenda = (
            Appointment("remote", "Seminar", self.time + timedelta(hours=2), "Online"),
        )

    def send(self, kind, visit=1, **kwargs):
        self.seq += 1
        event = Event(
            "desk",
            visit,
            self.seq,
            kind,
            speak=True,
            speaker=True,
            actions=("agenda", "reminder"),
            agenda=self.agenda,
            **kwargs,
        )
        return self.home.handle(event).get("reply", {})

    def advance(self, seconds):
        self.tick += seconds
        self.time += timedelta(seconds=seconds)

    def decide(self, **kwargs):
        self.model.decide.return_value = {
            "speech": "Review the agenda?",
            "mood": "gentle",
            **kwargs,
        }

    @property
    def context(self):
        return self.model.decide.call_args.args[0]

    def arrive(self, visit=1, absence=0, facing=True):
        return self.send(
            "observation",
            signal="appeared",
            visit=visit,
            absence=absence,
            facing=facing,
        )

    def test_hello_once_across_quick_returns_and_device_reconnect(self):
        self.decide(initiative="greet", speech="Good afternoon!")
        first = self.arrive()
        self.assertTrue(self.context["arrivalHistory"]["firstToday"])
        self.assertIsNone(self.context["arrivalHistory"]["minutesSinceSeen"])
        self.assertEqual(first["audio"], self.model.speak.return_value)
        self.assertIsNone(self.home.presence.greeted)
        self.send("delivered", receipt=first["delivery"])
        delivered = self.home.presence.greeted
        self.assertEqual(delivered, self.time.timestamp())
        self.advance(20)
        self.send("delivered", receipt=first["delivery"])
        self.assertEqual(self.home.presence.greeted, delivered)
        self.send("lost", visit=2)
        self.advance(60)
        self.assertNotIn("delivery", self.arrive(visit=2, absence=60))
        self.assertNotIn("arrivalHistory", self.context)
        self.assertEqual(self.context["recentActivity"][0]["kind"], "greeting")
        self.assertEqual(self.context["recent_dialogue"], [])
        self.advance(10)
        self.home.handle(
            Event(
                "phone", 1, 1, "observation", signal="appeared", facing=True, speak=True
            )
        )
        self.assertNotIn("arrivalHistory", self.context)
        self.model.speak.assert_called_once()
        self.service.assert_not_called()

    def test_return_after_hours_and_first_next_day_survive_home_restart(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "presence.json"
            self.home.presence = Presence(path)
            self.decide(initiative="greet", speech="Hello!")
            reply = self.arrive()
            self.send("delivered", receipt=reply["delivery"])
            self.assertNotIn("Hello", path.read_text())
            self.assertNotIn("desk", path.read_text())
            for visit, gap, first_today in [
                (2, 60, False),
                (3, 10800, False),
                (4, 50400, True),
            ]:
                self.advance(gap)
                # A new process has neither session IDs nor old dialogue.
                self.home = Core(
                    self.model,
                    self.service,
                    presence=Presence(path),
                    clock=lambda: self.tick,
                    wall=lambda: self.time,
                )
                self.addCleanup(self.home.schedule.db.close)
                self.send("ready", visit=visit)
                result = self.arrive(visit=visit)
                self.assertEqual(self.context["recent_dialogue"], [])
                if visit == 2:
                    self.assertNotIn("arrivalHistory", self.context)
                    self.assertNotIn("delivery", result)
                    continue
                info = self.context["arrivalHistory"]
                self.assertEqual(info["firstToday"], first_today)
                self.assertEqual(info["minutesSinceSeen"], gap // 60)
                self.assertEqual(
                    info["minutesSinceGreeting"], 181 if visit == 3 else 840
                )
                self.send("delivered", visit=visit, receipt=result["delivery"])
            self.assertEqual(self.model.speak.call_count, 3)

    def test_midnight_and_long_continuous_presence_do_not_rearm(self):
        self.time = self.time.replace(hour=23, minute=59)
        self.decide(initiative="greet", speech="Hello!")
        first = self.arrive()
        self.send("delivered", receipt=first["delivery"])
        self.advance(120)
        self.assertNotIn("delivery", self.arrive(visit=2, absence=120))
        self.assertNotIn("arrivalHistory", self.context)
        for _ in range(12):
            self.advance(900)
            self.assertFalse(
                self.send("observation", signal="sample", visit=2, facing=True)
            )
        self.advance(60)
        self.assertNotIn("delivery", self.arrive(visit=3, absence=60))
        self.assertNotIn("arrivalHistory", self.context)
        self.model.speak.assert_called_once()

    def test_can_wait_for_attention_but_not_repeat_an_interrupted_hello(self):
        self.decide(initiative="wait", speech="")
        self.arrive(facing=False)
        self.assertIn("arrivalHistory", self.context)
        self.advance(15)
        self.decide(initiative="greet", speech="Hello!")
        result = self.send("observation", signal="lookBack", facing=True)
        self.assertEqual(result["assessment"], "greet")
        self.assertTrue(result["requiresFacing"])
        self.send("interrupt")
        self.advance(60)
        self.assertNotIn("delivery", self.arrive(visit=2, absence=60))
        self.assertIsNone(self.home.presence.greeted)
        self.assertEqual(self.context["recentActivity"], [])
        self.model.speak.assert_called_once()

    def test_arrival_timeout_needs_a_new_cue_and_never_counts_as_playback(self):
        self.model.decide.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.arrive()
        self.assertIsNone(self.home.presence.greeted)
        self.model.speak.assert_not_called()
        self.advance(15)
        self.assertFalse(self.send("observation", signal="sample", facing=True))
        self.assertFalse(self.send("ready"))
        self.model.decide.assert_called_once()

        self.model.decide.side_effect = None
        self.decide(initiative="greet", speech="Hi!")
        reply = self.send("observation", signal="lookBack", facing=True)
        self.assertEqual(reply["assessment"], "greet")
        self.send("delivered", receipt=reply["delivery"])
        self.advance(20)
        self.assertNotIn(
            "delivery", self.send("observation", signal="lookBack", facing=True)
        )
        self.assertNotIn("arrivalHistory", self.context)
        self.model.speak.assert_called_once()

    def test_due_reminder_gets_the_speaker_before_a_welcome(self):
        self.home.schedule.commit(
            Booking(self.time + timedelta(seconds=1), "Time to go.", "Done."), self.time
        )
        self.advance(2)
        self.decide(initiative="greet", speech="Welcome!")
        self.assertFalse(self.arrive())
        self.model.decide.assert_not_called()
        slot = self.send("ready")
        self.assertEqual(slot["speech"], "Time to go.")
        self.send("delivered", receipt=slot["delivery"])
        self.assertFalse(self.home.schedule.has_due(self.time))
        self.assertIsNone(self.home.presence.greeted)
        self.model.speak.assert_called_once()

    def test_greeting_does_not_compete_with_changed_information_or_direct_help(self):
        self.home.handle(Fact("oven", "alarm", 1, "Take the bread out now", 90))
        self.decide(initiative="speak", speech="The bread is ready.")
        reply = self.arrive()
        self.assertNotIn("arrivalHistory", self.context)
        self.assertEqual(reply["speech"], "The bread is ready.")
        self.send("delivered", receipt=reply["delivery"])
        self.advance(10800)
        self.decide(speech="Nine.")
        reply = self.send("question", text="What is six plus three?")
        self.assertNotIn("arrivalHistory", self.context)
        self.send("delivered", receipt=reply["delivery"])
        self.advance(20)
        self.decide(initiative="greet", speech="Hi!")
        self.assertNotIn("delivery", self.arrive(visit=2))
        self.assertNotIn("arrivalHistory", self.context)
        self.assertIsNone(self.home.presence.greeted)

    def test_attention_alone_never_reopens_the_schedule(self):
        self.decide(initiative="skip", skill="service")
        for i, signal in enumerate(("appeared", "lookBack", "parted", "appeared")):
            self.advance(30)
            reply = self.send(
                "observation",
                signal=signal,
                facing=True,
                absence=30,
                visit=1 if i < 3 else 2,
            )
            self.assertEqual(reply["speech"], "")
            self.assertNotIn("schedule", self.context)
            self.assertNotIn("invited", self.context)
            self.assertNotIn("delivery", reply)
        self.service.assert_not_called()
        self.model.speak.assert_not_called()
        self.decide()
        self.send("question", text="What is next?", visit=2)
        self.assertEqual(self.context["schedule"][0]["title"], "Seminar")

    def test_new_information_can_wait_and_then_reach_a_listener_once(self):
        self.home.handle(Fact("oven", "timer", 1, "Bread is ready", 600))
        self.decide(initiative="wait", speech="", activity="Someone is on a call")
        reply = self.send("observation", signal="sample", facing=True)
        self.assertEqual(reply["speech"], "")
        self.model.speak.assert_not_called()
        self.advance(15)
        self.assertFalse(self.send("observation", signal="sample", facing=True))
        self.decide(
            initiative="speak",
            speech="The bread is ready.",
            activity="Announced that the bread was ready",
        )
        reply = self.send("observation", signal="lookBack", facing=True)
        self.assertEqual(reply["speech"], "The bread is ready.")
        self.assertEqual(self.context["recentActivity"][0]["kind"], "observation")
        self.assertNotIn("schedule", self.context)
        self.send("delivered", receipt=reply["delivery"])
        self.advance(11)
        self.send("lost", visit=2)
        self.assertFalse(
            self.send("observation", signal="sample", facing=True, visit=2)
        )
        self.decide(initiative="skip")
        self.send("observation", signal="appeared", facing=True, visit=2, absence=11)
        self.assertEqual(
            self.context["recentActivity"][-1],
            {
                "secondsAgo": 11,
                "kind": "offer",
                "note": "Announced that the bread was ready",
            },
        )
        self.assertEqual(self.context["recent_dialogue"], [])
        self.assertNotIn("household_updates", self.context)
        self.model.speak.assert_called_once()

        self.decide(speech="Ten")
        self.send("question", visit=2, text="What is seven plus three?")
        self.assertTrue(self.context["household_updates"][0]["announced"])

    def test_no_assessment_cannot_initiate_speech(self):
        self.decide(speech="Shall we review your day?")
        reply = self.send("observation", signal="appeared", facing=True)
        self.assertEqual(reply["speech"], "")
        self.model.speak.assert_not_called()

    def test_undelivered_offer_does_not_count_as_spoken(self):
        self.decide(initiative="speak", activity="Asked about the agenda")
        reply = self.send("observation", signal="appeared", facing=True)
        self.assertIn("delivery", reply)
        self.send("lost", visit=2)
        self.advance(60)
        self.send("observation", signal="appeared", facing=True, visit=2, absence=60)
        self.assertEqual(self.context["recentActivity"], [])

    def test_activity_is_receipted_and_only_available_for_initiative(self):
        self.decide(speech="OK", activity="Ride to workshop already arranged")
        reply = self.send("question", text="Cobalt will drive me")
        self.assertNotIn("activity", reply)
        self.send("delivered", receipt=reply["delivery"])
        self.send("delivered", receipt=reply["delivery"])
        self.send("lost", visit=2)
        self.advance(35)
        self.decide(initiative="skip", speech="")
        self.send("observation", signal="appeared", facing=True, visit=2)
        self.assertEqual(self.context["recent_dialogue"], [])
        self.assertEqual(
            self.context["recentActivity"],
            [
                {
                    "kind": "exchange",
                    "note": "Ride to workshop already arranged",
                    "secondsAgo": 35,
                }
            ],
        )
        self.assertNotIn("Cobalt", str(self.context))
        self.home.handle(Event("phone", 1, 1, "observation", signal="appeared"))
        self.assertEqual(self.context["recentActivity"], [])
        self.decide(speech="Which trip?")
        self.send("question", visit=2, text="Who is driving?")
        self.assertNotIn("recentActivity", self.context)
        self.assertEqual(self.context["recent_dialogue"], [])

    def test_skip_only_applies_to_one_revision_on_this_device(self):
        self.decide(initiative="skip", speech="")
        self.home.handle(Fact("monitor", "gate", 1, "Board at A", 300))
        self.send("observation", signal="sample", facing=True)
        self.advance(15)
        self.assertFalse(self.send("observation", signal="sample", facing=True))
        self.assertFalse(self.home.household.snapshot(self.tick)[0].announced)
        self.home.handle(Fact("monitor", "gate", 2, "Board at B", 300))
        self.decide(initiative="speak", speech="Your gate is now B.")
        self.assertEqual(
            self.send("observation", signal="sample", facing=True)["speech"],
            "Your gate is now B.",
        )

    def test_old_context_is_bounded_and_does_not_authorize_anything(self):
        for i in range(16):
            self.decide(speech="OK", activity=f"Task {i}")
            reply = self.send("question", text=f"Request {i}")
            self.send("delivered", receipt=reply["delivery"])
        self.advance(6)
        self.decide(initiative="skip", speech="", skill="service")
        self.send("observation", signal="lookBack", facing=True)
        self.assertEqual(
            [row["note"] for row in self.context["recentActivity"]],
            [f"Task {i}" for i in range(4, 16)],
        )
        self.service.assert_not_called()
        self.advance(1801)
        self.send("observation", signal="appeared", facing=True)
        self.assertEqual(self.context["recentActivity"], [])

    def voice(self, text, **kwargs):
        return self.send("question", text=text, microphone=True, **kwargs)

    def test_idle_room_speech_does_no_work_and_cannot_erase_a_reply(self):
        for text in ("Remind me tomorrow", "Ask Postie", "Postiecard", "Hey Postie2"):
            self.assertEqual(self.voice(text, facing=True)["assessment"], "asleep")
        self.model.decide.assert_not_called()
        self.model.speak.assert_not_called()
        self.service.assert_not_called()
        self.decide(addressee="postie")
        reply = self.voice("Hey, POSTIE! What is next?")
        self.assertEqual(self.context["voiceEntry"], "addressed")
        self.assertNotIn("roomSpeech", self.context)
        self.assertEqual(self.voice("Yes")["assessment"], "asleep")
        self.advance(16)
        self.send("delivered", receipt=reply["delivery"])
        self.advance(11)
        self.assertIn("delivery", self.voice("Yes"))
        self.assertEqual(self.context["voiceEntry"], "followUp")
        self.assertEqual(
            self.context["recent_dialogue"][-1], "Postie: Review the agenda?"
        )

    def test_name_alone_then_follow_up_expires_even_with_duplicate_receipt(self):
        wake = self.voice("Postie!")
        self.assertEqual(wake["listenSeconds"], 12)
        self.assertFalse(wake["speech"])
        self.assertNotIn("delivery", wake)
        self.model.decide.assert_not_called()
        self.model.speak.assert_not_called()
        self.decide(initiative="wait")
        self.arrive()
        self.advance(4)
        self.decide(addressee="postie")
        reply = self.voice("What is next?")
        self.assertEqual(self.context["voiceEntry"], "addressed")
        self.assertEqual(self.context["recent_dialogue"], [])
        self.send("delivered", receipt=reply["delivery"])
        self.advance(10)
        self.send("delivered", receipt=reply["delivery"])
        self.advance(2)
        self.assertEqual(self.voice("Yes")["assessment"], "asleep")
        self.assertEqual(self.model.decide.call_count, 2)

    def test_stop_departure_and_new_visit_close_the_window_but_tap_works(self):
        for control in ("interrupt", "lost"):
            self.voice("Hey Postie")
            self.send(control)
            self.assertEqual(self.voice("Help")["assessment"], "asleep")
        self.voice("Postie")
        self.assertEqual(self.voice("Help", visit=2)["assessment"], "asleep")
        self.decide(addressee="postie")
        self.assertIn("delivery", self.voice("Help", visit=2, tapped=True))
        self.assertEqual(self.context["voiceEntry"], "addressed")
        self.assertEqual(self.model.decide.call_count, 1)
        data = {
            "session": "desk",
            "visit": 2,
            "seq": 20,
            "kind": "question",
            "text": "Help",
            "tapped": True,
        }
        with self.assertRaises(ValueError):
            Event.parse(data)
        self.assertTrue(Event.parse(dict(data, microphone=True)).tapped)

    def test_unprompted_message_can_be_answered_without_a_new_wake(self):
        for source in ("email", "sms"):
            self.advance(25)
            self.assertEqual(self.voice("Are you ready?")["assessment"], "asleep")
            self.home.handle(Fact(source, "trip", 1, "Pickup has changed.", 300))
            self.decide(initiative="speak", speech="Pickup changed. Want details?")
            offer = self.send("observation", signal="sample", facing=True)
            self.assertEqual(offer["listenSeconds"], 12)
            self.decide(addressee="postie", speech="Gate seven.")
            answer = self.voice("Yes", receipt=offer["delivery"])
            self.assertEqual(answer["speech"], "Gate seven.")
            self.send("delivered", receipt=answer["delivery"])

    def test_ambient_question_does_not_prevent_an_upcoming_meeting_alert(self):
        self.agenda = (
            Appointment("briefing", "Team briefing", self.time + timedelta(minutes=2)),
        )
        self.assertEqual(self.voice("What time is it?")["assessment"], "asleep")
        self.decide(initiative="speak", speech="Team briefing starts in two minutes.")
        alert = self.send("observation", signal="sample", facing=True)
        self.assertEqual(alert["appointment"], "briefing")
        self.assertEqual(alert["audio"], self.model.speak.return_value)
        self.send("delivered", receipt=alert["delivery"])
        self.advance(16)
        self.assertFalse(self.send("observation", signal="sample", facing=True))
        self.model.decide.assert_called_once()

    def test_no_room_contribution_even_in_a_follow_up_window(self):
        self.voice("Postie")
        self.decide(addressee="join", skill="none")
        self.assertFalse(self.voice("Anyone know the time?")["speech"])
        self.model.speak.assert_not_called()
        self.assertEqual(self.voice("Anyone?")["assessment"], "asleep")

    def test_a_side_question_competes_with_the_last_delivered_question(self):
        self.home.room_participation = True
        self.decide(addressee="postie", speech="Want the total?")
        first = self.send("question", text="Three tickets at $12.", microphone=True)
        self.send("delivered", receipt=first["delivery"])
        self.advance(6)
        self.decide(addressee="other", speech="")
        self.send("question", text="Alex, do you want tea?", microphone=True)
        self.assertNotIn("roomSpeech", self.context)
        self.send("interrupt")
        self.advance(4)
        self.send("question", text="Yes.", microphone=True)
        self.assertEqual(self.context["secondsSinceDelivery"], 10)
        self.assertEqual(
            self.context["roomSpeech"],
            [{"secondsAgo": 4, "text": "Alex, do you want tea?", "audience": "other"}],
        )
        self.assertEqual(
            self.context["recent_dialogue"],
            ["You: Three tickets at $12.", "Postie: Want the total?"],
        )
        self.decide(addressee="postie", speech="Thirty-six dollars.")
        answer = self.send("question", text="Postie, the total?", microphone=True)
        self.send("delivered", receipt=answer["delivery"])
        self.advance(5)
        self.send("question", text="Thanks.", microphone=True)
        self.assertNotIn("roomSpeech", self.context)
        self.assertEqual(self.context["secondsSinceDelivery"], 5)

    def test_room_context_is_bounded_and_visit_scoped(self):
        self.home.room_participation = True
        self.decide(addressee="uncertain", speech="")
        for i in range(6):
            self.send("question", text=str(i) * 500, microphone=True)
        self.decide(initiative="wait", speech="")
        self.send("observation", signal="lookBack", facing=True)
        self.assertEqual(
            [s["text"][0] for s in self.context["roomSpeech"]], list("2345")
        )
        self.assertLess(len(self.context["roomSpeech"][0]["text"]), 500)
        self.decide(speech="OK")
        self.send("question", text="Typed request")
        self.assertNotIn("roomSpeech", self.context)
        self.send("lost", visit=2)
        self.decide(addressee="uncertain", speech="")
        self.send("question", visit=2, text="Yes", microphone=True)
        self.assertNotIn("roomSpeech", self.context)
        self.assertNotIn("secondsSinceDelivery", self.context)

    def test_join_is_speech_only_and_only_posties_line_enters_dialogue(self):
        self.home.room_participation = True
        self.decide(
            addressee="join",
            skill="none",
            speech="Twenty-four.",
            activity="Answered the sandwich count",
        )
        answer = self.send(
            "question", text="Does anyone have the count?", microphone=True
        )
        self.assertEqual(answer["speech"], "Twenty-four.")
        self.assertEqual(answer["assessment"], "join")
        self.assertNotIn("card", answer)
        self.send("delivered", receipt=answer["delivery"])
        self.advance(10)
        self.decide(initiative="skip", speech="")
        self.send("observation", signal="lookBack", facing=True)
        self.assertEqual(self.context["recent_dialogue"], ["Postie: Twenty-four."])
        self.assertEqual(self.context["recentActivity"][-1]["kind"], "offer")
        self.assertNotIn("roomSpeech", self.context)
        self.model.speak.assert_called_once()
        self.service.assert_not_called()

    def test_interrupted_join_is_an_observation_only(self):
        self.home.room_participation = True
        self.decide(addressee="join", skill="none", speech="At Violet.")
        self.send("question", text="Where does it board?", microphone=True)
        self.send("interrupt")
        self.advance(10)
        self.decide(initiative="skip", speech="")
        self.send("observation", signal="lookBack", facing=True)
        self.assertEqual(self.context["recent_dialogue"], [])
        self.assertEqual(self.context["recentActivity"], [])
        self.assertEqual(self.context["roomSpeech"][0]["audience"], "unconfirmed")

    def test_ambient_turn_cannot_reach_services_scheduling_or_device(self):
        self.home.room_participation = True
        for target in ("other", "uncertain", "join", None):
            for skill in ("service", "announce", "reminder"):
                self.decide(
                    addressee=target,
                    skill=skill,
                    title="Salt",
                    due="2031-03-05T10:00:00-08:00",
                )
                reply = self.send(
                    "question", text="Alex, remind me about salt", microphone=True
                )
                self.assertTrue(self.context["microphone"])
                self.assertEqual(reply["speech"], "")
                self.assertNotIn("delivery", reply)
                self.assertNotIn("card", reply)
        self.assertFalse(self.home.schedule.upcoming(self.time))
        self.service.assert_not_called()
        self.model.speak.assert_not_called()
        self.decide(speech="What time?", addressee="postie")
        reply = self.send(
            "question", text="Remind me to water the plants", microphone=True
        )
        self.assertEqual(self.context["recent_dialogue"], [])
        self.decide(
            addressee="postie",
            skill="announce",
            title="Water plants",
            due="2031-03-04T16:12:00-08:00",
        )
        self.send(
            "question",
            text="In two minutes",
            receipt=reply["delivery"],
            microphone=True,
        )
        self.assertEqual(self.context["recent_dialogue"][-1], "Postie: What time?")
        self.advance(120)
        reply = self.send("ready", visit=2)
        self.assertIn("Water plants", reply["speech"])
        self.send("delivered", visit=2, receipt=reply["delivery"])
        self.assertFalse(self.home.schedule.upcoming(self.time))
