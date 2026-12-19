"""Home owns eligibility and effects. Run with blackbox-memory for the real RDF checks."""

import tempfile
import unittest
from datetime import UTC, datetime
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock

from core import Core, Exchange, Stale
from events import Event
from gemini import Brain

NOW = datetime(2031, 3, 4, 8, tzinfo=UTC)
ANSWER = {"skill": "none", "speech": "Understood.", "mood": "gentle"}
LOOKUP = {**ANSWER, "skill": "recall", "searchTerms": "pottery", "subjectType": "City"}


class RecallTests(unittest.TestCase):
    def setUp(self):
        self.memory = Mock(types=["City"])
        self.brain, self.service = Mock(), Mock()
        self.brain.decide.return_value = ANSWER
        self.core = Core(self.brain, self.service, memory=self.memory, wall=lambda: NOW)
        self.seq = 0

    def send(self, kind, visit=1, **kw):
        self.seq += 1
        return self.core.handle(Event("desk", visit, self.seq, kind, **kw))

    def test_only_confirmed_direct_exchanges_once_even_on_piggyback(self):
        self.send("question", text="Idle room speech", microphone=True)
        self.brain.decide.assert_not_called()
        self.brain.decide.return_value = {**LOOKUP, "addressee": "other"}
        self.send("question", text="Postie, noise", microphone=True)
        self.memory.recall.assert_not_called()
        self.brain.decide.return_value = ANSWER
        first = self.send("question", text="Discard")["reply"]
        self.send("interrupt")
        self.send("delivered", receipt=first["delivery"])
        old = self.send("question", text="Old visit")["reply"]
        self.send("delivered", visit=2, receipt=old["delivery"])
        reply = self.send("question", visit=2, text="New topic")["reply"]
        submitted_seq = self.seq
        self.memory.remember.assert_not_called()
        self.send("question", visit=2, text="Next", receipt=reply["delivery"])
        self.send("delivered", visit=2, receipt=reply["delivery"])
        self.memory.remember.assert_called_once_with(
            Exchange("desk", 2, submitted_seq, NOW, "New topic", "Understood.")
        )

    def test_recall_cannot_execute_an_old_request_or_displace_live_task(self):
        task = {
            **ANSWER,
            "skill": "announce",
            "title": "Pack flute",
            "due": "2031-03-04T09:00:00Z",
        }
        self.memory.recall.return_value = [{"user": "Remind me to pack the flute."}]
        self.brain.decide.side_effect = [LOOKUP, task, task]
        reply = self.send(
            "question", text="What did we discuss?", speaker=True, actions=("reminder",)
        )["reply"]
        self.assertNotIn("card", reply)
        second = self.brain.decide.call_args.args[0]
        self.assertEqual(second["pastExchanges"], self.memory.recall.return_value)
        self.assertFalse({"chatTypes", "deviceActions", "homeActions"} & second.keys())
        self.assertEqual(self.core.schedule.upcoming(NOW), [])
        self.send("question", text="Remind me to pack the flute at nine", speaker=True)
        self.assertNotIn("pastExchanges", self.brain.decide.call_args.args[0])
        self.assertEqual(len(self.core.schedule.upcoming(NOW)), 1)
        self.service.assert_not_called()

    def test_no_lookup_or_chat_index_for_initiative(self):
        self.brain.decide.return_value = {**ANSWER, "initiative": "speak"}
        reply = self.send("observation", signal="appeared")["reply"]
        self.assertNotIn("chatTypes", self.brain.decide.call_args.args[0])
        self.send("delivered", receipt=reply["delivery"])
        self.assertEqual(self.memory.method_calls, [])

    def test_loss_during_lookup_prevents_final_call(self):
        self.brain.decide.return_value = LOOKUP
        self.memory.recall.side_effect = lambda *_: self.send("lost", visit=2)
        with self.assertRaises(Stale):
            self.send("question", text="Where did we decide?", speak=True)
        self.brain.decide.assert_called_once()
        self.brain.speak.assert_not_called()
        self.memory.remember.assert_not_called()

    def test_lookup_failure_does_not_claim_absence(self):
        self.brain.decide.return_value = LOOKUP
        self.memory.recall.return_value = None
        reply = self.send("question", text="Pottery?")["reply"]
        self.assertIn("couldn’t check", reply["speech"])
        self.brain.decide.assert_called_once()

    def test_model_contract_only_enables_lookup_on_the_first_question(self):
        brain = Brain.__new__(Brain)
        brain.generate = Mock(return_value=[{"text": '{"speech":"Ok","mood":"happy"}'}])

        def fields(**context):
            brain.decide(context, None)
            body = brain.generate.call_args.args[1]
            return body["generationConfig"]["responseSchema"]["properties"]

        self.assertNotIn("mentions", fields())
        query = fields(chatTypes=["Place", "City"])
        self.assertIn("recall", query["skill"]["enum"])
        self.assertNotIn("", query["subjectType"]["enum"])
        self.assertEqual(fields(pastExchanges=[])["skill"]["enum"], ["none"])


@unittest.skipUnless(find_spec("blackbox_memory"), "requires optional blackbox-memory")
class BlackboxTests(unittest.TestCase):
    def setUp(self):
        from chat_memory import ChatMemory

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "chat.sqlite3"
        self.memory = ChatMemory(self.path)
        self.addCleanup(lambda: self.memory.close())

    def test_typed_search_after_restart_exact_sources_and_retraction(self):
        from chat_memory import ChatMemory

        memory = self.memory
        city = Exchange(
            "s",
            1,
            1,
            NOW,
            "Pottery in Delft.",
            "Yes.",
            [
                {"type": "City", "name": "Delft"},
                {"type": "City", "name": "Rome"},
                {"type": "Untrusted", "name": "Pottery"},
            ],
        )
        memory.remember(city)
        memory.remember(city)
        memory.remember(
            Exchange(
                "s",
                1,
                3,
                NOW,
                "What product?",
                "I suggest Fjord.",
                [
                    {"type": "Product", "name": "Fjord"},
                ],
            )
        )
        self.assertEqual(
            memory.recall("thermos", "Product")[0]["assistant"], "I suggest Fjord."
        )
        self.assertFalse(memory.store.rejections(memory.build))
        memory.close()
        self.memory = memory = ChatMemory(self.path)
        self.assertEqual(
            memory.recall("destination", "Place"),
            [
                {
                    "when": NOW.isoformat(),
                    "user": city.question,
                    "assistant": city.answer,
                }
            ],
        )
        self.assertEqual(memory.recall("", "Person"), [])
        self.assertEqual(memory.recall("", "CreativeWork"), [])
        page = memory.reader.recall(memory.actor, types=["https://schema.org/Place"])
        self.assertEqual(page["commit"], 6)
        (hit,) = page["items"]
        data = memory.reader.get(hit["id"], memory.actor, ["graph", "evidence"])
        self.assertIn("Delft", data["graph"])
        self.assertNotIn("Rome", data["graph"])
        self.assertIn("wasDerivedFrom", data["graph"])
        self.assertEqual(data["sources"][0]["content"], city.question)
        memory.close()
        self.memory = other = ChatMemory(self.path, actor="other")
        self.assertEqual(other.recall("Pottery", "Place"), [])
        other.close()
        self.memory = memory = ChatMemory(self.path)
        source = data["sources"][0]
        memory.store.append(
            [
                {
                    **source,
                    "event_id": "withdraw",
                    "ref": source["event_id"],
                    "event_type": "source.retracted",
                }
            ]
        )
        self.assertEqual(memory.recall("Pottery", "Place"), [])

    def test_relevant_older_exchange_correction_and_budget(self):
        for n, text in enumerate(
            ["Pottery trip Delft", "Correction: pottery trip Leiden"]
            + ["Orchestra trip Bruges"] * 6
        ):
            self.memory.remember(
                Exchange(
                    "s",
                    1,
                    n + 1,
                    NOW,
                    text,
                    "Thanks.",
                    [{"type": "City", "name": text.split()[-1]}],
                )
            )
        evidence = self.memory.recall("pottery", "City")
        self.assertEqual(
            [row["user"] for row in evidence],
            ["Pottery trip Delft", "Correction: pottery trip Leiden"],
        )
        self.assertEqual(len(self.memory.recall("trip", "any")), 4)
        self.assertEqual(self.memory.recall("nothing", "any"), [])
