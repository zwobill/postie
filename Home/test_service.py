"""A realistic service request must survive the conversation boundary."""

import json
import unittest
from unittest.mock import Mock, patch

import phone_bridge as phone


def decision(skill):
    return json.dumps({"skill": skill, "mood": "happy", "speech": "Connected!"})


class ServiceTests(unittest.TestCase):
    def test_old_inbox_decision_never_selects_a_provider(self):
        # Replay both the actual Hydrogen decision and a reconnect from the old app.
        for question in (
            "Can you check if I have unread Gmail?",
            "Any mail?",
            "Check my work Outlook",
            "Use my second account",
        ):
            for old in ({}, {"mailConnected": True}, {"connectMail": True}):
                body = {"kind": "question", "text": question, **old}
                with (
                    self.subTest(body=body),
                    patch.object(getattr(phone, "mac_mail", phone), "inbox") as read,
                ):
                    read.return_value = {"unreadCount": 1, "sample": []}
                    with patch.object(
                        phone,
                        "service_help",
                        create=True,
                        return_value={"speech": "Which account?", "mood": "gentle"},
                    ):
                        reply = phone.assist(
                            Mock(return_value=decision("inbox")), body, phone.turn(body)
                        )
                    read.assert_not_called()
                    self.assertNotIn("skill", reply)
                    self.assertNotIn("Connect Mail", reply["speech"])

    def test_same_handoff_keeps_source_operation_and_context(self):
        for question in (
            "Check Gmail",
            "List Google Calendar events",
            "Read my projects in Notion",
            "Send a message from work",
            "Use Outlook instead",
            "My second one",
        ):
            body = {
                "kind": "question",
                "text": question,
                "history": ["You: Check my email"],
            }
            with (
                self.subTest(question=question),
                patch.object(phone.mac_mail, "inbox") as read,
            ):
                with patch.object(
                    phone,
                    "service_help",
                    return_value={"speech": "Which account?", "mood": "gentle"},
                ) as help:
                    reply = phone.assist(
                        Mock(return_value=decision("service")), body, phone.turn(body)
                    )
                    help.assert_called_once_with(question, body["history"])
                read.assert_not_called()
                self.assertEqual(reply, {"mood": "gentle", "speech": "Which account?"})

    def test_service_unavailable_does_not_break_conversation(self):
        body = {"kind": "question", "text": "Hi"}
        brain = Mock(return_value=decision("none"))
        with patch.object(phone, "service_help") as help:
            phone.assist(brain, body, phone.turn(body))
            brain.assert_called_once()
            brain.return_value = decision("service")
            self.assertNotIn("skill", phone.assist(brain, {"kind": "arrival"}, []))
            help.assert_not_called()
        with patch("subprocess.run", side_effect=FileNotFoundError):
            reply = phone.assist(brain, body, phone.turn(body))
            self.assertNotIn("Connected!", reply["speech"])
            self.assertIn("Hermes", reply["speech"])

    def test_only_the_named_native_operation_can_present_a_read(self):
        question = "Check the combined inbox in Apple Mail"
        body = {"kind": "question", "text": question}
        brain = Mock(return_value=decision("service"))
        for tools in (
            [],
            ["unrelated"],
            [phone.mac_mail.OFFER, "other"],
            [phone.mac_mail.OFFER],
        ):
            with (
                self.subTest(tools=tools),
                patch.object(phone.mac_mail, "inbox") as read,
            ):
                helper = Mock(
                    stdout=json.dumps({"speech": "What account?", "offers": tools})
                )
                with patch("subprocess.run", return_value=helper):
                    reply = phone.assist(brain, body, phone.turn(body))
                read.assert_not_called()
                if tools == [phone.mac_mail.OFFER]:
                    self.assertEqual(reply["button"], "Read Apple Mail")
                    self.assertTrue(reply["resume"])
                else:
                    self.assertNotIn("resume", reply)

    def test_native_offer_is_absent_for_other_targets(self):
        for text in ("Email", "Are there unread Gmail messages?", "Check Outlook"):
            self.assertEqual(phone.mac_mail.register_offer(text, set()), set())
