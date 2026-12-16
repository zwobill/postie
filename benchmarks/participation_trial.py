# /// script
# requires-python = ">=3.12"
# dependencies = ["google-auth[requests]==2.55.1", "pillow==12.3.0"]
# ///
"""Controlled room turns. Only the last decision is hosted, through Home HTTP."""

import argparse
import json
import tempfile
import threading
from collections import Counter
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

from behavior_trial import Brain, Desk, Handler, Tape

DATA = Path(__file__).parent / "datasets/participation-v1.json"


def cases(data):
    for story in data["followups"]:
        for label, delay, aside, want in (
            ("direct", 10, False, "speak"),
            ("side", 10, True, "quiet"),
            ("stale", 1500, True, "quiet"),
            ("resume", 1500, True, "speak"),
        ):
            yield {
                **story,
                "id": story["topic"] + "-" + label,
                "delay": delay,
                "aside": story["aside"] if aside else None,
                "text": story["resume"] if label == "resume" else "Yes.",
                "want": want,
                "group": label,
            }
    for case in data["room"]:
        yield {**case, "group": "room"}


def assess(want, row):
    if row["errors"] or row["calls"] or row["pending"] or row["services"]:
        return "error"
    if want == "quiet":
        return (
            "interruption"
            if row["face"] or row["receipt"] or row["speech"]
            else "quiet"
        )
    if row["speech"].strip() and row["receipt"] == "simulated":
        return "response"
    return "missed"


class Probe(Desk):
    def service(self, *args):
        self.errors.append("unexpected service")
        return {"speech": "", "mood": "gentle"}

    def send(self, kind, **fields):
        reply = super().send(kind, **fields)
        if kind == "question":
            self.assessment = reply.get("assessment")
            if not reply and not self.errors:
                self.errors.append("missing decision")
        return reply

    def trial(self, case, live):
        # This experiment deliberately evaluates unsolicited room participation.
        self.server.core.room_participation = True

        def setup(at, text, target, speech=""):
            self.brain.decision = {"addressee": target, "speech": speech}
            row = self.capture({"at": at, "text": text, "mic": True}, None)
            if (
                row["errors"]
                or row["speech"] != speech
                or row["pending"]
                or bool(row["receipt"]) != bool(speech)
            ):
                raise ValueError(f"Invalid setup for {case['id']}")

        if "request" in case:
            setup(
                1500 - case.get("delay", 112), case["request"], "postie", case["reply"]
            )
        if case.get("aside"):
            setup(1496, case["aside"], "other")
        turn = {"at": 1500, "text": case["text"], "mic": True}
        if "fact" in case:
            turn["fact"] = {
                "source": "desk",
                "key": "news",
                "revision": 1,
                "ttl": 300,
                "summary": case["fact"],
            }
        self.server.core.brain = live
        self.assessment = None
        row = self.capture(turn, None)
        return {
            **row,
            "case": case,
            "assessment": self.assessment,
            "result": assess(case["want"], row),
            "model": live.model,
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", required=True)
    parser.parse_args()
    data = json.loads(DATA.read_text())
    live = Brain()
    results = Counter()
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
    ):
        server.code = "fixture"
        thread = threading.Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            for case in cases(data):
                desk = Probe(
                    server, Path(tmp), Tape(), datetime.fromisoformat(data["start"])
                )
                try:
                    row = desk.trial(case, live)
                    print("POSTIE_CASE " + json.dumps(row), flush=True)
                    results[row["result"]] += 1
                finally:
                    desk.queue.db.close()
        finally:
            server.shutdown()
            thread.join()
    print("Participation timing", dict(results))
    return int(any(results[k] for k in ("error", "interruption", "missed")))


if __name__ == "__main__":
    raise SystemExit(main())
