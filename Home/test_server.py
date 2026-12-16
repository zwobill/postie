import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import MagicMock, Mock, patch

from core import Core
from events import Event
from gemini import Brain
from server import Handler


class ServerTests(unittest.TestCase):
    def test_require_sensor_evidence_and_forbid_client_state(self):
        for body in (
            {"kind": "observation", "signal": "appeared"},
            {"kind": "question", "text": "  "},
            {"kind": "question", "text": "hi", "history": ["hi"]},
            {"kind": "question", "text": "hi", "agenda": ["1pm"]},
            {"kind": "question", "text": "hi", "agenda": [{}] * 13},
            {"kind": "result", "outcome": "ok"},
            {"kind": "reminder", "text": "open"},
        ):
            with self.subTest(body=body), self.assertRaises((TypeError, ValueError)):
                Event.parse(dict(session="x", visit=1, seq=1, **body))

    def test_old_mac_arrival_never_establishes_invitation(self):
        with patch.dict("sys.modules", {"PIL": MagicMock()}):
            from PIL import Image

            image = Image.open.return_value.__enter__.return_value
            image.format = "JPEG"
            image.size = (640, 480)
            event = Event.parse(
                {
                    "session": "x",
                    "visit": 1,
                    "seq": 1,
                    "kind": "observation",
                    "signal": "appeared",
                    "speak": True,
                    "image": "YQ==",
                    "invited": True,
                }
            )
            brain = Mock()
            brain.decide.return_value = {"speech": "", "mood": "gentle"}
            Core(brain, Mock()).handle(event)
            context, photo = brain.decide.call_args.args
            self.assertNotIn("invited", context)
            self.assertEqual(photo, "YQ==")
            brain.speak.assert_not_called()

    def test_silence_is_valid_only_on_observation(self):
        brain = Mock()
        brain.decide.return_value = {"speech": "", "mood": "gentle"}
        core = Core(brain, Mock())
        self.assertEqual(
            core.handle(Event("x", 1, 1, "observation", signal="appeared", speak=True))[
                "reply"
            ]["speech"],
            "",
        )
        with self.assertRaises(ValueError):
            core.handle(Event("x", 1, 2, "question", text="Hello"))

    def test_google_request_separates_instruction_and_message(self):
        brain = Brain.__new__(Brain)
        brain.generate = Mock(
            return_value=[
                {"text": "hidden", "thought": True},
                {"text": '{"speech":"result","mood":"happy"}'},
            ]
        )
        request = {"kind": "question", "message": "Where is my book?"}
        self.assertEqual(brain.decide(request, None)["speech"], "result")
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

    def test_pairing_and_single_turn(self):
        brain = Mock()
        brain.decide.return_value = {"speech": "Hi!", "mood": "happy"}
        brain.model = "fixture"
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.code = "abc12345"
            server.model = brain.model
            server.core = Core(brain, Mock())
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
                self.assertEqual(post("/hello", {})[1]["protocol"], 2)
                body = {
                    "kind": "question",
                    "text": "hi",
                    "session": "room",
                    "visit": 1,
                    "seq": 1,
                }
                self.assertEqual(post("/events", body, "")[0], 403)
                self.assertEqual(post("/turn", body)[0], 404)
                self.assertEqual(post("/events", dict(body, history=[]))[0], 400)
                with server.core.slots, server.core.slots:
                    self.assertEqual(post("/events", body)[0], 503)
                    self.assertEqual(
                        post(
                            "/events",
                            {
                                "session": "room",
                                "visit": 1,
                                "seq": 2,
                                "kind": "interrupt",
                            },
                        )[0],
                        200,
                    )
                brain.decide.assert_not_called()
                status, result = post("/events", dict(body, seq=3))
                self.assertEqual(status, 200)
                self.assertEqual(result["reply"]["speech"], "Hi!")
                brain.speak.assert_not_called()
                brain.voice = "Sulafat"
                brain.speak.return_value = "YQ=="
                status, result = post(
                    "/events",
                    dict(body, seq=4, speak=True, receipt=result["reply"]["delivery"]),
                )
                self.assertEqual(result["reply"]["voiceName"], "Sulafat")
                self.assertEqual(
                    brain.decide.call_args.args[0]["recent_dialogue"],
                    ["You: hi", "Postie: Hi!"],
                )
                brain.speak.assert_called_once_with("Hi!", "happy")
                brain.speak.side_effect = TimeoutError()
                status, result = post("/events", dict(body, seq=5, speak=True))
                self.assertEqual(status, 200)
                self.assertNotIn("audio", result["reply"])
                self.assertEqual(post("/events", dict(body, seq=4))[0], 409)
            finally:
                server.shutdown()
                thread.join()
