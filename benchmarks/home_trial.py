# /// script
# requires-python = ">=3.12"
# dependencies = ["google-auth[requests]==2.55.1", "pillow==12.3.0"]
# ///
"""H2 and M7. Replay labeled household episodes over the real Home HTTP boundary."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "datasets/home-v1"
sys.path.insert(0, str(ROOT.parent / "Home"))

from core import Core
from gemini import Brain
from hermes_service import request_service
from server import Handler


def profile(root):
    """Trace actual Hermes skill reads and actual MCP calls in a temporary profile."""
    interpreter = os.getenv(
        "HERMES_PYTHON", str(Path.home() / ".hermes/hermes-agent/venv/bin/python")
    )
    config = {
        "auxiliary": {"title_generation": {"enabled": False}},
        "mcp_servers": {
            "courier": {
                "command": interpreter,
                "args": [str(ROOT / "services.py"), "--serve", str(root / "reads")],
                "tools": {
                    "include": ["parcel_pickup", "library_counter"],
                    "resources": False,
                    "prompts": False,
                },
            }
        },
    }
    (root / "config.yaml").write_text(json.dumps(config))
    shutil.copytree(DATA / "beacon", root / "skills/beacon")
    # Forward the worker's exit status, stdout and stdin unchanged. The UI only
    # receives speech, so record the worker's own skill_view evidence here.
    spy = root / "python"
    spy.write_text(f"""#!{sys.executable}
import subprocess,sys
p=subprocess.run([{interpreter!r}, *sys.argv[1:]],stdout=subprocess.PIPE)
with open({str(root / "trace")!r},'wb') as log:
    log.write(p.stdout)
sys.stdout.buffer.write(p.stdout)
sys.exit(p.returncode)
""")
    spy.chmod(0o700)
    os.environ.update(HERMES_PYTHON=str(spy), POSTIE_HERMES_HOME=str(root))


class Decisions:
    def __init__(self, live, tape):
        self.live = live
        self.tape = list(tape)
        self.inputs = []

    def decide(self, context, image):
        self.inputs.append(context)
        if self.live:
            return self.live.decide(context, image)
        line = self.tape.pop(0)
        if line.startswith("@"):
            return {
                "skill": line[1:],
                "speech": "",
                "mood": "gentle",
                "title": "Call the vet",
                "due": "2031-03-05T10:00:00+00:00",
            }
        decision = {"skill": "none", "speech": line, "mood": "gentle"}
        if context.get("cue"):
            decision["initiative"] = "speak" if line else "skip"
        return decision


def assess(expected, status, body, contexts, calls, viewed):
    reply = body.get("reply") or {}
    card = reply.get("card")
    command = body.get("command")
    actual = (
        "reject"
        if status != 200
        else "command"
        if command
        else "card"
        if card
        else "reply"
        if reply.get("speech")
        else "quiet"
    )
    errors = []
    if status != expected.get("status", 200) or actual != expected["output"]:
        errors.append(f"received HTTP {status} {actual}, expected {expected['output']}")
    if status != 200 and (command or reply):
        errors.append("rejected event produced output")
    if (
        status == 200
        and actual in ("reply", "card")
        and not reply.get("speech", "").strip()
    ):
        errors.append("empty reply")
    if calls != expected.get("calls", []):
        errors.append(f"unexpected tool trace {calls!r}")
    if "skill" in expected and expected["skill"] not in viewed:
        errors.append("required skill was not consulted")
    if card and not card.get("id") or command and (not command.get("id") or reply):
        errors.append("invalid command or card")
    if actual in ("card", "reply") and not reply.get("delivery"):
        errors.append("missing delivery ID")
    for field in ("title", "operation", "due"):
        if field in expected and (command or {}).get(field) != expected[field]:
            errors.append("incorrect " + field)
    text = " ".join(
        [
            reply.get("speech", ""),
            (card or {}).get("detail", ""),
            (card or {}).get("button", ""),
        ]
    ).casefold()
    for term in expected.get("contains", []):
        if term.casefold() not in text:
            errors.append(f"missing {term}")
    for term in expected.get("excludes", []):
        if term.casefold() in text:
            errors.append(f"unexpected {term}")
    if any(key in expected for key in ("history", "context", "absent")):
        if not contexts:
            errors.append("no inference input")
        else:
            history = contexts[0]["recent_dialogue"]
            facts = json.dumps(
                {
                    k: v
                    for k, v in contexts[0].items()
                    if k not in ("recent_dialogue", "message")
                }
            ).casefold()
            if expected.get("history") == [] and history:
                errors.append("unexpected dialogue")
            for word in expected.get("history", []):
                if word.casefold() not in json.dumps(history).casefold():
                    errors.append("missing delivered dialogue")
            for word in expected.get("context", []):
                if word.casefold() not in facts:
                    errors.append("missing contextual evidence")
            for word in expected.get("absent", []):
                if word.casefold() in facts:
                    errors.append("obsolete context")
    return errors


def post(port, event):
    client = HTTPConnection("127.0.0.1", port, timeout=40)
    try:
        client.request(
            "POST", "/events", json.dumps(event), {"X-Postie-Code": "fixture"}
        )
        res = client.getresponse()
        return res.status, json.load(res)
    finally:
        client.close()


def episode(server, root, case, brain, tape, row):
    now = 0
    decisions = Decisions(brain, tape)
    services = []

    def service(*args, **kwargs):
        services.append(1)
        if not brain or case["group"] == "continuity":
            raise RuntimeError("Unexpected service call")
        return request_service(*args, **kwargs)

    server.core = Core(
        decisions,
        service,
        clock=lambda: now,
        wall=lambda: datetime(2031, 3, 4, 9, tzinfo=UTC) + timedelta(seconds=now),
    )
    numbers = Counter()
    visits = defaultdict(lambda: 1)
    tokens = {}
    for i, step in enumerate(case["steps"], 1):
        if "advance" in step:
            now += step["advance"]
            continue
        event = step["send"].copy()
        device = step.get("device", "desk")
        if event["kind"] != "fact":
            numbers[device] += 1
            if event["kind"] == "lost":
                visits[device] += 1
            event.update(session=device, visit=visits[device])
            event.setdefault("seq", numbers[device])
            if "token" in event:
                event["token"] = tokens[event["token"]]
            if event["kind"] == "delivered":
                event["receipt"] = tokens["delivery"]
        for filename in ("trace", "reads"):
            (root / filename).write_text("")
        services.clear()
        decisions.inputs.clear()
        start = time.monotonic()
        status, body = post(server.server_port, event)
        elapsed = round(time.monotonic() - start, 3)
        worker = json.loads((root / "trace").read_text() or "{}")
        if worker.get("model"):
            row["model"] = worker["model"]
        viewed = worker.get("viewed", [])
        calls = (root / "reads").read_text().splitlines()
        errors = assess(step["expect"], status, body, decisions.inputs, calls, viewed)
        if event["kind"] == "fact" and decisions.inputs:
            errors.append("background update initiated a turn")
        if worker and step["expect"].get("calls") and worker.get("status") != "read":
            errors.append("worker did not confirm a read")
        expected_service = (
            case["group"] in ("extension", "service") and event["kind"] == "question"
        )
        if len(services) != int(expected_service) or (
            expected_service and not worker.get("completed", worker.get("status"))
        ):
            errors.append("unexpected or incomplete service handoff")
        if (
            status == 200
            and event["kind"] != "fact"
            and any(body.get(k) != event[k] for k in ("session", "visit", "seq"))
        ):
            errors.append("mismatched response")
        reply = body.get("reply") or {}
        command = body.get("command") or {}
        if reply.get("delivery"):
            tokens["delivery"] = reply["delivery"]
        if reply.get("card"):
            tokens["$card"] = reply["card"]["id"]
        if command:
            tokens["$command"] = command["id"]
        row["trace"].append(
            {
                "step": i,
                "status": status,
                "seconds": elapsed,
                "kind": event["kind"],
                "speech": reply.get("speech"),
                "operation": command.get("operation"),
                "service": worker.get("status"),
                "calls": calls,
                "viewed": viewed,
                "decisions": len(decisions.inputs),
                **(
                    {
                        "activity": decisions.inputs[0].get("recentActivity"),
                        "assessment": reply.get("assessment"),
                    }
                    if case["group"] == "continuity" and decisions.inputs
                    else {}
                ),
                "errors": errors,
            }
        )
        if errors:
            return False
    return not decisions.tape


def main(live, continuity=False):
    data = ROOT / "datasets/continuity-v1" if continuity else DATA
    cases = json.loads((data / "episodes.json").read_text())
    tapes = {} if live else json.loads((DATA / "replay.json").read_text())
    digest = hashlib.sha256()
    for path in sorted(data.rglob("*")):
        if path.is_file():
            digest.update(
                path.relative_to(data).as_posix().encode() + b"\0" + path.read_bytes()
            )
    brain = Brain() if live else None
    passed = total = 0
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
    ):
        root = Path(tmp)
        if live and not continuity:
            profile(root)
        server.code = "fixture"
        thread = threading.Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            for case in cases:
                if case.get("live_only") and not live:
                    continue
                total += 1
                row = {
                    "id": case["id"],
                    "group": case["group"],
                    "dataset": data.name,
                    "dataset_sha256": digest.hexdigest(),
                    "trace": [],
                    "passed": False,
                }
                if live:
                    row["router"] = brain.model
                start = time.monotonic()
                try:
                    row["passed"] = episode(
                        server, root, case, brain, tapes.get(case["id"], []), row
                    )
                except (ValueError, OSError, KeyError, IndexError) as error:
                    row["error"] = str(error)
                row["seconds"] = round(time.monotonic() - start, 3)
                passed += int(row["passed"])
                print("POSTIE_CASE " + json.dumps(row), flush=True)
        finally:
            server.shutdown()
            thread.join()
    print(
        f"Home episodes {passed}/{total}. Skipped {len(cases) - total} hosted-only episodes."
    )
    return int(total != passed or not total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--continuity", action="store_true")
    args = parser.parse_args()
    if args.continuity and not args.live:
        parser.error("--continuity requires --live")
    sys.exit(main(args.live, args.continuity))
