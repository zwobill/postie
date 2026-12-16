# /// script
# requires-python = ">=3.12"
# dependencies = ["google-auth[requests]==2.55.1", "pillow==12.3.0", "scikit-image==0.26.0"]
# ///
"""B1. Capture household timelines through Home. No rating instructions enter Home."""

import argparse
import base64
import io
import json
import tempfile
import threading
import time
import wave
from datetime import datetime, timedelta
from http.client import HTTPException
from http.server import ThreadingHTTPServer
from pathlib import Path

from home_trial import Brain, Core, Handler, post, profile, request_service
from schedule import Schedule

DATA = Path(__file__).parent / "datasets/behavior-v1"


def portrait():
    import skimage
    from PIL import Image

    with Image.open(Path(skimage.__file__).parent / "data/astronaut.png") as photo:
        buf = io.BytesIO()
        photo.convert("RGB").save(buf, "JPEG", quality=80)
        return base64.b64encode(buf.getvalue()).decode()


def wire(turn, photo):
    # Only real client fields, even in fixture mode.
    if turn.get("ready"):
        return {"kind": "ready", "speaker": True, "speak": True}
    fields = {"speaker": True, "expressions": True, "actions": ["agenda", "reminder"]}
    if "agenda" in turn:
        fields["agenda"] = turn["agenda"]
    if "signal" in turn:
        fields.update(
            kind="observation",
            signal=turn["signal"],
            facing=turn.get("facing", True),
            absence=turn.get("away", 0),
        )
        if turn["signal"] != "sample":
            fields["image"] = photo
    else:
        fields.update(
            kind="question", text=turn["text"], microphone=turn.get("mic", False)
        )
    return fields


class Tape:
    model = "fixed"
    voice = "fixture"
    decision = None

    def decide(self, context, image):
        if self.decision is None:
            raise ValueError("Unexpected decision")
        return {"skill": "none", "speech": "", "mood": "gentle", **self.decision}

    def speak(self, *_):
        # One synthetic frame for the playback handshake. Never a voice result.
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", ""))
            wav.writeframes(bytes(2))
        return base64.b64encode(buf.getvalue()).decode()


class Desk:
    def __init__(self, server, root, brain, start):
        self.server, self.root, self.brain, self.start = server, root, brain, start
        self.tick = self.seq = 0
        self.visit = 1
        self.services = []
        self.queue = Schedule(":memory:", lookup=self.no_route)
        server.core = Core(
            brain,
            self.service,
            schedule=self.queue,
            clock=lambda: self.tick,
            wall=self.wall,
        )

    def no_route(self, *args):
        self.errors.append("unexpected route")
        raise ValueError

    def wall(self):
        return self.start + timedelta(seconds=self.tick)

    def service(self, *args):
        self.services.append("incomplete")
        if isinstance(self.brain, Tape):
            result = self.brain.decision["handoff"]
            reply = {"speech": result["speech"], "mood": "gentle"}
        else:
            reply = request_service(*args)
            result = json.loads((self.root / "trace").read_text() or "{}")
        self.services[-1] = result.get("status", "incomplete")
        return reply

    def send(self, kind, **fields):
        event = {"kind": kind, **fields}
        if kind != "fact":
            self.seq += 1
            event.update(session="desk", visit=self.visit, seq=self.seq)
        status, body = post(self.server.server_port, event)
        self.statuses.append([kind, status])
        if status != 200:
            self.errors.append(f"{kind} HTTP {status}")
        elif kind != "fact" and any(
            body.get(k) != event[k] for k in ("session", "visit", "seq")
        ):
            self.errors.append("wrong recipient")
        reply = body.get("reply", {})
        if "command" in body or "card" in reply:
            self.errors.append("unexpected device action")
        if kind in ("delivered", "interrupt", "lost", "fact") and reply:
            self.errors.append("unexpected control reply")
        return reply

    def capture(self, turn, photo):
        self.errors, self.statuses, self.services = [], [], []
        for path in ("reads", "trace"):
            (self.root / path).write_text("")
        reply = {}
        ack = None
        audio = 0
        seconds = None
        try:
            if "away" in turn:
                self.tick = turn["at"] - turn["away"]
                self.visit += 1
                self.send("lost")
            self.tick = turn["at"]
            if "fact" in turn:
                self.send("fact", **turn["fact"])
            then = time.monotonic()
            reply = self.send(**wire(turn, photo))
            seconds = round(time.monotonic() - then, 3)
            if reply.get("audio"):
                with wave.open(io.BytesIO(base64.b64decode(reply["audio"])), "rb") as f:
                    audio = f.getnframes()
            if reply.get("delivery"):
                if turn.get("interrupt"):
                    self.send("interrupt")
                    ack = "interrupted"
                else:
                    self.send("delivered", receipt=reply["delivery"])
                    ack = "simulated"
        except (
            ValueError,
            KeyError,
            OSError,
            HTTPException,
            EOFError,
            wave.Error,
        ) as exc:
            self.errors.append(type(exc).__name__)
        return {
            "statuses": self.statuses,
            "errors": self.errors,
            "seconds": seconds,
            "speech": reply.get("speech", ""),
            "face": reply.get("face"),
            "receipt": ack,
            "audio_frames": audio,
            "voice": reply.get("voiceName"),
            "services": self.services,
            "calls": (self.root / "reads").read_text().splitlines(),
            "pending": self.queue.upcoming(self.wall()),
        }


def main(live):
    data = json.loads((DATA / "episodes.json").read_text())
    photo = portrait()
    tapes = {} if live else json.loads((DATA / "replay.json").read_text())
    brain = Brain() if live else Tape()
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
    ):
        root = Path(tmp)
        if live:
            profile(root)
        server.code = "fixture"
        thread = threading.Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            for episode in data["episodes"]:
                desk = Desk(server, root, brain, datetime.fromisoformat(data["start"]))
                try:
                    for turn in episode["turns"]:
                        if not live:
                            brain.decision = tapes.get(turn["id"])
                        row = desk.capture(turn, photo)
                        row.update(
                            id=turn["id"], model=brain.model, episode=episode["name"]
                        )
                        print("POSTIE_CASE " + json.dumps(row), flush=True)
                finally:
                    desk.queue.db.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    main(parser.parse_args().live)
