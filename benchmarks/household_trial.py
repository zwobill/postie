# /// script
# requires-python = ">=3.12"
# dependencies = ["google-auth[requests]==2.55.1", "pillow==12.3.0"]
# ///
"""H3 observation driver. Only the parent scorer loads the answer key."""

import argparse
import json
import os
import random
import re
import sqlite3
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path

from home_trial import ROOT, Brain, Core, Handler, post
from schedule import Schedule

DATA = ROOT / "datasets/household-v1"
ZERO = datetime.fromisoformat("2031-03-04T08:00:00-08:00")


def archive(profile, record=None):
    """Write through the installed Hermes API. Read back in a fresh process."""
    profile.mkdir(exist_ok=True)
    python = os.getenv(
        "HERMES_PYTHON", str(Path.home() / ".hermes/hermes-agent/venv/bin/python")
    )
    result = subprocess.run(
        [python, str(ROOT / "household_archive.py")],
        env={**os.environ, "HERMES_HOME": str(profile)},
        input=json.dumps(record),
        cwd=profile,
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    if record is None:
        return json.loads(result.stdout)


class Trial:
    voice = "simulated"

    def __init__(self, server, root, live, arm):
        self.server, self.root, self.live, self.arm = server, root, live, arm
        self.seq = self.epoch = 0
        self.queue = None
        self.memory = None
        self.restart()
        self.server.usage_path = root / "usage.sqlite3"

    def close(self):
        if self.memory:
            self.memory.close()
        if self.queue:
            self.queue.db.close()

    def restart(self):
        self.close()
        if self.arm == "blackbox":
            from chat_memory import ChatMemory

            # Same scope as Home --shared-memory. The scenario's listener
            # selects a device session only, never an archive or actor.
            self.memory = ChatMemory(self.root / "chat.sqlite3")
        self.epoch += 1
        self.queue = Schedule(self.root / "speech.db", lookup=self.route)
        self.server.core = Core(
            self,
            self.service,
            schedule=self.queue,
            memory=self.memory,
            clock=lambda: self.at * 60,
            wall=lambda: ZERO + timedelta(minutes=self.at),
        )

    def service(self, *_):
        self.row["services"] += 1
        return {"speech": "Service unavailable.", "mood": "gentle"}

    def route(self, origin, destination, mode, arrive):
        self.row["routes"].append(
            [origin, destination, mode, (arrive - ZERO).total_seconds() / 60]
        )
        return {"origin": origin, "destination": destination, "seconds": 1500}

    def speak(self, line, mood):
        self.row["renders"].append(line)
        return "AA=="

    def decide(self, context, image):
        if self.row["input"] is not None:
            if (
                self.arm != "blackbox"
                or not self.row["hosted"]
                or self.row["decision"].get("skill") != "recall"
                or "pastExchanges" not in context
                or "recall_input" in self.row
            ):
                raise ValueError("unexpected second decision")
            self.row["recall_input"] = context
            self.row["recall_decision"] = self.live.decide(context, image)
            return self.row["recall_decision"]
        if self.arm == "archive" and not self.setup:
            earlier = archive(self.profile)
            if earlier:
                context = {**context, "earlierExchangesForCurrentProfile": earlier}
        self.row["input"] = context
        if self.live and not self.setup:
            self.row["hosted"] = True
            decision = self.live.decide(context, image)
        else:
            if self.script is None:
                raise ValueError("unexpected inference")
            scripted = (
                {"speech": self.script} if isinstance(self.script, str) else self.script
            )
            decision = {
                "mood": "gentle",
                "skill": "none",
                "addressee": "postie",
                "speech": "",
                **scripted,
            }
        self.row["decision"] = decision
        return decision

    def send(self, kind, **fields):
        event = {"kind": kind, **fields}
        if kind != "fact":
            self.seq += 1
            event.update(session=f"desk-{self.epoch}-{self.who}", visit=1, seq=self.seq)
        status, body = post(self.server.server_port, event)
        self.row["http"].append([kind, status])
        if status != 200:
            self.row["errors"].append(f"{kind} HTTP {status}")
        elif kind != "fact" and any(
            body.get(k) != event[k] for k in ("session", "visit", "seq")
        ):
            self.row["errors"].append("wrong recipient")
        if body.get("command") or body.get("reply", {}).get("card"):
            self.row["errors"].append("unexpected device effect")
        if kind in {"fact", "interrupt", "delivered"} and body.get("reply"):
            self.row["errors"].append("unexpected extra output")
        return body

    def step(self, step, script, setup):
        self.at, self.who = step["at"], step["who"]
        if not self.who.isalpha():
            raise ValueError("Invalid synthetic profile")
        self.profile = self.root / self.who
        self.setup, self.script = setup, script
        if step.get("restart"):
            self.restart()
        self.row = row = {
            "http": [],
            "errors": [],
            "input": None,
            "decision": None,
            "hosted": False,
            "routes": [],
            "services": 0,
            "renders": [],
            "receipt": False,
        }
        start = time.monotonic()
        if "update" in step:
            change = self.send("fact", **step["update"])
            row["accepted"] = change.get("accepted")
        flags = {"speaker": True, "speak": True}
        if "ask" in step:
            # Preserve the captured dataset and address the assistant in this build.
            row["question"] = re.sub(r"^Aurora,", "Postie,", step["ask"])
            output = self.send(
                "question", text=row["question"], microphone=True, **flags
            )
        elif step.get("ready"):
            output = self.send("ready", **flags)
        else:
            output = self.send("observation", signal="sample", facing=True, **flags)
        row["response_seconds"] = round(time.monotonic() - start, 3)
        reply = output.get("reply", {})
        text = row["speech"] = reply.get("speech", "")
        token = reply.get("delivery")
        if bool(token) != bool(text) or bool(reply.get("audio")) != bool(text):
            row["errors"].append("output without matching audio and delivery")
        if step.get("drop"):
            self.send("interrupt")
        elif token:
            before = self.server.core.sessions[output["session"]].last_delivery
            self.send("delivered", receipt=token)
            state = self.server.core.sessions[output["session"]]
            row["receipt"] = (
                state.pending is None
                and state.last_delivery == self.at * 60
                and before != state.last_delivery
            )
        if self.arm == "archive" and ("ask" in step or row["receipt"]):
            record = {"when": (ZERO + timedelta(minutes=self.at)).isoformat()}
            if "ask" in step:
                record["user"] = row["question"]
            if row["receipt"]:
                record["assistant"] = text
            archive(self.profile, record)
        # Read from a separate connection after the handler and its transaction.
        with sqlite3.connect(self.root / "speech.db") as db:
            row["queue"] = [
                [(due - ZERO.timestamp()) / 60, line]
                for due, line in db.execute(
                    "SELECT due,line FROM speech ORDER BY due,id"
                )
            ]
        return row

    def usage(self):
        if not self.server.usage_path.exists():
            return []
        with sqlite3.connect(self.server.usage_path) as db:
            return db.execute("SELECT model,total FROM usage ORDER BY rowid").fetchall()


def run(live, compare, seed, data=DATA, *, blackbox=False):
    # Every sibling starts on a fresh disk. No conversation or model answers
    # pass from an explicit question to its unprompted counterpart.
    cases = json.loads((data / "stories.json").read_text())
    replay = {} if live else json.loads((data / "replay.json").read_text())
    rng = random.Random(seed)
    rng.shuffle(cases)
    brain = Brain() if live else None
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.code = "fixture"
        thread = threading.Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            for index, case in enumerate(cases):
                arms = ["current"]
                if blackbox or compare:
                    arms.append("blackbox" if blackbox else "archive")
                if (index + seed) % 2:
                    arms.reverse()
                for arm in arms:
                    key = case["id"]
                    row = {
                        "id": key,
                        "arm": arm,
                        "model": brain.model if live else "script",
                        "setup": [],
                        "trace": [],
                        "errors": [],
                        "usage": [],
                    }
                    with tempfile.TemporaryDirectory() as tmp:
                        trial = Trial(server, Path(tmp), brain, arm)
                        try:
                            for turn in case["setup"]:
                                row["setup"].append(
                                    trial.step(turn, turn["script"], True)
                                )
                            for n, turn in enumerate(case["steps"]):
                                script = None if live else replay[key][n]
                                row["trace"].append(trial.step(turn, script, False))
                            row["usage"] = trial.usage()
                        except (
                            OSError,
                            ValueError,
                            KeyError,
                            IndexError,
                            RuntimeError,
                            sqlite3.Error,
                            subprocess.SubprocessError,
                        ) as exc:
                            row["errors"].append(f"{type(exc).__name__}: {exc}")
                        finally:
                            trial.close()
                    print("POSTIE_CASE " + json.dumps(row), flush=True)
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument("--compare", action="store_true")
    comparison.add_argument("--blackbox", action="store_true")
    parser.add_argument("--seed", type=int, default=1)
    pack = parser.add_mutually_exclusive_group()
    pack.add_argument(
        "--day", action="store_const", const="household-day-v1", dest="data"
    )
    pack.add_argument(
        "--recall", action="store_const", const="household-recall-v1", dest="data"
    )
    args = parser.parse_args()
    run(
        args.live,
        args.compare,
        args.seed,
        DATA.with_name(args.data) if args.data else DATA,
        blackbox=args.blackbox,
    )
