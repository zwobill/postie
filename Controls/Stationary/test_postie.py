"""Offline tests. No hardware, Python packages, microphone, or network needed."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

import postie


class TestVisits(unittest.TestCase):
    def run_visit(self, timeline):
        v = postie.Visit()
        return [event for t, face in timeline
                if (event := v.step(t, face)) and event.startswith("Postie > ")]

    def test_pass_by_and_empty_desk(self):
        timeline = [(i / 5, i in (10, 11, 12, 40)) for i in range(100)]
        self.assertEqual(self.run_visit(timeline), [])

    def test_steady_presence(self):
        v = postie.Visit()
        greetings = []
        for i in range(300):
            event = v.step(i / 5, True)
            if event and event.startswith("Postie > "):
                greetings.append(i / 5)
        self.assertEqual(greetings, [1.0])

    def test_nine_seconds_away(self):
        timeline = [(i, not 4 <= i < 13) for i in range(20)]
        self.assertEqual(len(self.run_visit(timeline)), 1)

    def test_return_after_reset(self):
        timeline = [(i / 5, not 15 <= i < 70) for i in range(90)]
        self.assertEqual(self.run_visit(timeline), ["Postie > " + v for v in postie.HELLO[:2]])

    def test_missing_frames_do_not_cause_greeting(self):
        self.assertEqual(self.run_visit([(0, True), (.5, True), (40, True)]), [])
        seq = [(0, True), (.5, True), (1, True), (3, False), (70, False)]
        seq += [(71, True), (71.5, True), (72, True)]
        self.assertEqual(len(self.run_visit(seq)), 1)

    def test_usb_filter(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            (root / "video2").symlink_to(root / "devices" / "usb1" / "video2")
            (root / "video10").symlink_to(root / "devices" / "usb1" / "video10")
            (root / "video0").symlink_to(root / "devices" / "platform" / "video0")
            self.assertEqual(list(postie.usb_devices(root)), ["/dev/video2", "/dev/video10"])

    def test_disconnect_releases_camera(self):
        cam = Mock()
        cam.read.return_value = (False, None)
        stderr = io.StringIO()
        with patch.dict("sys.modules", cv2=Mock(error=ValueError)), patch("sys.argv", ["postie.py"]), \
                patch.object(postie, "classifier"), patch.object(postie, "open_camera", return_value=cam), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
            self.assertEqual(postie.main(), 1)
        self.assertIn("Video stopped", stderr.getvalue())
        cam.release.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
