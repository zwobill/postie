import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import Mock, patch

from phone_bridge import Brain, Handler, assist, respond, turn


class PhoneTests(unittest.TestCase):
    def test_requires_evidence_for_arrival_and_words_for_question(self):
        for body in (
            {"kind": "arrival"},
            {"kind": "question", "text": "  "},
            {"kind": "question", "text": "hi", "history": ["hi"] * 9},
            {"kind": "action", "text": "open"},
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                turn(body)

    def test_invitation_is_specific_to_requested_arrivals(self):
        with patch.dict("sys.modules", {"PIL": Mock()}):
            from PIL import Image

            Image.open.return_value.format = "JPEG"
            Image.open.return_value.size = (640, 480)
            body = {"kind": "arrival", "image": "YQ=="}
            phrase = "explicitly invited"
            self.assertNotIn(phrase, turn(body)[0]["text"])
            self.assertIn(phrase, turn(dict(body, invited=True))[0]["text"])
            self.assertNotIn(
                phrase,
                turn({"kind": "question", "text": "hi", "invited": True})[0]["text"],
            )

    def test_silence_is_valid_only_on_arrival(self):
        reply = '{"mood":"gentle","speech":""}'
        self.assertEqual(respond(reply, "arrival")["speech"], "")
        for invalid in [reply, "Something went wrong", '{"speech":"hi","mood":"new"}']:
            with self.assertRaises(ValueError):
                respond(invalid, "question")

    def test_google_request_separates_instruction_and_message(self):
        brain = Brain.__new__(Brain)
        brain.generate = Mock(
            return_value=[{"text": "hidden", "thought": True}, {"text": "result"}]
        )
        request = turn({"kind": "question", "text": "Where is my book?"})
        self.assertEqual(brain(request), "result")
        model, body = brain.generate.call_args.args
        self.assertEqual(model, "gemini-4-hydrogen")
        self.assertEqual(
            body["generationConfig"]["thinkingConfig"]["thinkingLevel"], "LOW"
        )
        self.assertNotIn("Where is my book?", str(body["systemInstruction"]))
        self.assertIn("Where is my book?", str(body["contents"]))

    def test_voice_only_gets_line_and_style(self):
        brain = Brain.__new__(Brain)
        brain.generate = Mock(
            return_value=[{"inlineData": {"mimeType": "audio/wav", "data": "YWJj"}}]
        )
        with self.assertRaises(ValueError):
            brain.speak("Good morning!", "happy")
        model, body = brain.generate.call_args.args
        self.assertEqual(model, "gemini-3.8-flash-tts")
        self.assertEqual(
            body["generationConfig"]["speechConfig"]["voiceConfig"]["voice"], "Sulafat"
        )
        part = body["contents"][0]["parts"][0]
        self.assertEqual(part["text"], "Good morning!")
        self.assertEqual(set(part), {"text", "speechMetadata"})

    def test_no_mail_access_on_arrival_or_before_connect(self):
        decision = '{"skill":"inbox","mood":"happy","speech":"Check mail"}'
        with patch("phone_bridge.inbox") as read:
            brain = Mock(return_value=decision)
            body = {"kind": "question", "text": "Who emailed me?"}
            setup = assist(brain, body, turn(body))
            self.assertEqual(setup["skill"], "inbox")
            self.assertIn("Connect Mail", setup["speech"])
            arrival = assist(
                brain,
                {"kind": "arrival", "connectMail": True, "mailConnected": True},
                [],
            )
            self.assertNotIn("skill", arrival)
            read.assert_not_called()

    def test_connect_resumes_request_and_uses_bounded_mail_readback(self):
        question = {"kind": "question", "text": "Any mail?", "connectMail": True}
        result = {"unreadCount": 1, "sample": [{"subject": "New appointment"}]}
        brain = Mock(
            return_value='{"speech":"An appointment","mood":"happy","skill":"none"}'
        )
        with patch("phone_bridge.inbox", return_value=result) as read:
            reply = assist(brain, question, turn(question))
            self.assertEqual(reply["speech"], "An appointment")
            read.assert_called_once()
            self.assertIn("Any mail?", brain.call_args.args[0][1]["text"])
            self.assertIn("New appointment", brain.call_args.args[0][-1]["text"])
            brain.side_effect = [
                '{"skill":"inbox","mood":"happy","speech":""}',
                brain.return_value,
            ]
            repeat = {"kind": "question", "text": "Check again", "mailConnected": True}
            self.assertEqual(assist(brain, repeat, turn(repeat)), reply)
            self.assertEqual(read.call_count, 2)

    def test_mail_errors_offer_recovery_without_fabricated_data(self):
        body = {"kind": "question", "text": "Email?", "connectMail": True}
        for reason, step in [
            ("permission", "Automation"),
            ("account", "Add Account"),
            ("unavailable", "retry"),
        ]:
            brain = Mock()
            with patch("phone_bridge.inbox", return_value={"issue": reason}):
                result = assist(brain, body, turn(body))
                self.assertEqual(result["mailIssue"], reason)
                self.assertIn(step, result["speech"])
                brain.assert_not_called()

    def test_validate_reminder_and_calendar(self):
        request = {"kind": "question", "text": "Plan today", "agenda": ["9am routine"]}
        self.assertIn("9am routine", turn(request)[1]["text"])
        with self.assertRaises(ValueError):
            turn(dict(request, agenda=["event"] * 13))
        draft = {
            "mood": "happy",
            "speech": "OK",
            "skill": "reminder",
            "title": "Call the vet",
        }
        for due in ("", "2000-01-01T00:00:00Z", "2099-01-01T09:00:00"):
            self.assertNotIn(
                "skill", respond(json.dumps(dict(draft, due=due)), "question")
            )
        result = respond(
            json.dumps(dict(draft, due="2099-01-01T09:00:00-08:00")), "question"
        )
        self.assertEqual(result["title"], "Call the vet")
        self.assertIn("Save", result["speech"])

    def test_pairing_and_single_turn(self):
        brain = Mock(return_value='{"speech":"Hi!","mood":"happy"}')
        brain.model = "fixture"
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.code = "abc12345"
            server.brain = brain
            server.slot = threading.BoundedSemaphore(1)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def post(path, body, code="abc12345"):
                client = HTTPConnection(*server.server_address, timeout=2)
                try:
                    client.request(
                        "POST", path, json.dumps(body), {"X-Postie-Code": code}
                    )
                    response = client.getresponse()
                    return response.status, json.load(response)
                finally:
                    client.close()

            try:
                self.assertEqual(post("/hello", {}, "bad")[0], 403)
                self.assertEqual(post("/hello", {})[1]["model"], "fixture")
                body = {"kind": "question", "text": "hi", "history": ["Postie: hello"]}
                self.assertEqual(post("/turn", body, "")[0], 403)
                self.assertEqual(post("/turn", {"kind": "arrival"})[0], 400)
                with server.slot:
                    self.assertEqual(post("/turn", body)[0], 503)
                brain.assert_not_called()
                self.assertEqual(
                    post("/turn", body), (200, {"mood": "happy", "speech": "Hi!"})
                )
                brain.assert_called_once()
                self.assertIn("Postie: hello", brain.call_args.args[0][1]["text"])
                brain.speak.assert_not_called()
                brain.voice = "Sulafat"
                brain.speak.return_value = "YQ=="
                status, result = post("/turn", dict(body, speak=True))
                self.assertEqual(status, 200)
                self.assertEqual(result["voiceName"], "Sulafat")
                self.assertEqual(result["audio"], "YQ==")
                brain.speak.assert_called_once_with("Hi!", "happy")
                brain.speak.side_effect = TimeoutError()
                self.assertEqual(
                    post("/turn", dict(body, speak=True)),
                    (200, {"mood": "happy", "speech": "Hi!"}),
                )
            finally:
                server.shutdown()
                thread.join()
