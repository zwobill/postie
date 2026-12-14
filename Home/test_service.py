"""Exercise service turns at the same boundary used by the app."""

import json
import unittest
from unittest.mock import Mock, patch

from core import Core
from events import Event
from hermes_service import request_service


def decision(skill):
    return {"skill": skill, "mood": "happy", "speech": "Connected!"}


class ServiceTests(unittest.TestCase):
    def test_one_handoff_without_device_callbacks(self):
        for question in ("Check Gmail", "Read my projects in Notion", "My second one"):
            brain = Mock()
            brain.decide.side_effect = [decision("none"), decision("service")]
            core = Core(brain, request_service)
            previous = core.handle(
                Event("room", 1, 1, "question", text="Check my email")
            )["reply"]
            result = {
                "speech": "Which account?",
                "offers": ["offer_combined_apple_mail_inbox"],
            }
            with self.subTest(question=question), patch("subprocess.run") as worker:
                worker.return_value.stdout = json.dumps(result)
                reply = core.handle(
                    Event(
                        "room",
                        1,
                        2,
                        "question",
                        text=question,
                        receipt=previous["delivery"],
                    )
                )["reply"]
                worker.assert_called_once()
                self.assertEqual(
                    json.loads(worker.call_args.kwargs["input"]),
                    {
                        "question": question,
                        "history": ["You: Check my email", "Postie: Connected!"],
                    },
                )
                self.assertEqual(reply["speech"], "Which account?")
                self.assertNotIn("card", reply)

    def test_stale_callback_cannot_bypass_the_new_question(self):
        with self.assertRaises(ValueError):
            Event.parse(
                {
                    "session": "x",
                    "visit": 1,
                    "seq": 1,
                    "kind": "question",
                    "text": "Hello",
                    "resume": "expired",
                }
            )
        brain = Mock()
        brain.decide.return_value = decision("service")
        with patch("subprocess.run") as worker:
            Core(brain, request_service).handle(
                Event("x", 1, 1, "observation", signal="appeared", speak=True)
            )
            worker.assert_not_called()

    def test_service_unavailable_does_not_break_conversation(self):
        brain = Mock()
        brain.decide.return_value = decision("service")
        with patch("subprocess.run", side_effect=FileNotFoundError):
            reply = Core(brain, request_service).handle(
                Event("x", 1, 1, "question", text="Check my account")
            )["reply"]
            self.assertNotIn("Connected!", reply["speech"])
            self.assertIn("Hermes", reply["speech"])

    def test_only_configured_and_discovered_operations_are_selected(self):
        from hermes_service import selected_tools

        servers = {"one": {"tools": {"include": ["get", "missing"]}}, "two": {}}
        discovered = ["one.get", "one.delete", "two.get"]
        self.assertEqual(
            selected_tools(servers, discovered, "{}.{}".format), {"one.get"}
        )

    def test_tool_result_required_for_a_read(self):
        from hermes_service import report

        result = {
            "completed": True,
            "final_response": '{"status":"read","speech":"Five."}',
        }
        for trace in (
            [],
            [("skill_view", '{"success":true,"name":"list"}')],
            [("other", '{"result":5}')],
            [("list", '{"error":"offline"}')],
            [("list", '{"isError":true,"result":"error"}')],
        ):
            with self.subTest(trace=trace):
                answer = report(result, {"list"}, trace)
                self.assertEqual(answer["status"], "unavailable")
                self.assertNotIn("Five", answer["speech"])
        answer = report(result, {"list"}, [("list", '{"result":5}')])
        self.assertEqual(answer["calls"], ["list"])
        self.assertEqual(answer["speech"], "Five.")
