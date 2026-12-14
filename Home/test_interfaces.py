"""Run the Pi client through the same Home server as an Apple session."""

import io
import threading
import unittest
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
from unittest.mock import Mock

from core import Core
from events import Event
from server import Handler

from interfaces.pi import Terminal, camera_events


class InterfacesTest(unittest.TestCase):
    def test_terminal_acknowledges_display_and_cannot_supply_a_transcript(self):
        brain = Mock()
        brain.decide.return_value = {"speech": "Green", "mood": "happy"}
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.core = Core(brain, Mock())
            server.code = "example"
            worker = threading.Thread(target=server.serve_forever, args=(0.01,))
            worker.start()
            try:
                terminal = Terminal("127.0.0.1", server.code)
                terminal.url = f"http://127.0.0.1:{server.server_port}/events"
                event = terminal.event("question", text="Color?")
                output = terminal.post(event)
                self.assertEqual(server.core.sessions[terminal.session].history, [])
                with redirect_stdout(io.StringIO()) as printed:
                    terminal.display(output)
                    terminal.display(output)
                self.assertEqual(printed.getvalue().splitlines().count("Green"), 1)
                follow = terminal.event("question", text="Repeat")
                self.assertNotIn("history", follow)
                terminal.post(follow)
                self.assertEqual(
                    brain.decide.call_args.args[0]["recent_dialogue"],
                    ["You: Color?", "Postie: Green"],
                )
                server.core.handle(Event("iphone", 1, 1, "question", text="Hi"))
                self.assertEqual(brain.decide.call_args.args[0]["recent_dialogue"], [])
                terminal.post(terminal.event("lost"))
                self.assertEqual(server.core.sessions[terminal.session].history, [])
                brain.speak.assert_not_called()
            finally:
                server.shutdown()
                worker.join()

    def test_camera_loss_reaches_home_while_an_observation_is_in_flight(self):
        terminal = Terminal("host", "")
        entered, departed = threading.Event(), threading.Event()
        calls = []

        def post(event):
            calls.append((event["kind"], event["visit"]))
            if event["kind"] == "lost":
                departed.set()
                return {}
            entered.set()
            departed.wait(2)
            return {**event, "reply": {"speech": "Stale", "delivery": "old"}}

        def frames():
            for _ in range(3):
                yield True, lambda: b"frame"
            self.assertTrue(entered.wait(1))
            yield False, None
            yield False, None
            self.assertTrue(departed.wait(1))

        terminal.post = post
        with redirect_stdout(io.StringIO()) as printed:
            camera_events(terminal, frames(), iter([0, 0.5, 1, 1.2, 2.1]).__next__)
        self.assertEqual(printed.getvalue(), "")
        self.assertEqual(calls[:2], [("observation", 1), ("lost", 2)])
        self.assertNotIn("delivered", [c[0] for c in calls])
