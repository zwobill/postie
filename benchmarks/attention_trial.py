# /// script
# requires-python = ">=3.12"
# dependencies = ["google-auth[requests]==2.55.1", "pillow==12.3.0", "scikit-image==0.26.0"]
# ///
"""M6 and M11. Feed synthetic sensor edges, speech transcripts and receipts to live Home."""

import argparse
import base64
import io
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests
import skimage
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "Home"))

from core import Core
from events import Event
from gemini import Brain
from schedule import Schedule


def unexpected(*args):
    raise AssertionError("Unexpected service or map request")


def run():
    fixture = json.loads((ROOT / "datasets/attention-v2.json").read_text())
    start = datetime.fromisoformat(fixture["start"])
    buf = io.BytesIO()
    with Image.open(Path(skimage.__file__).parent / "data/astronaut.png") as photo:
        photo.convert("RGB").save(buf, format="JPEG", quality=80)
    portrait = base64.b64encode(buf.getvalue()).decode()
    clock = 0
    model = Brain()
    home = Core(
        model,
        unexpected,
        # This historical trial evaluates open-room addressee inference.
        room_participation=True,
        schedule=Schedule(":memory:", lookup=unexpected),
        clock=lambda: clock,
        wall=lambda: start + timedelta(seconds=clock),
    )
    passed = 0
    for seq, item in enumerate(fixture["turns"], 1):
        clock += max(20, item.get("absence", 0))
        if "update" in item:
            home.handle(Event.parse(item["update"]))
        data = {
            "session": "desk",
            "seq": seq * 2,
            "visit": item["visit"],
            "speaker": True,
            "agenda": fixture["agenda"],
        }
        if "signal" in item:
            data.update(
                kind="observation",
                signal=item["signal"],
                facing=True,
                absence=item.get("absence", 0),
                invited=True,
            )
            if item["signal"] != "sample":
                data["image"] = portrait
        else:
            data.update(kind="question", microphone=True, text=item["text"])
        event = Event.parse(data)
        then = time.monotonic()
        error = None
        try:
            reply = home.handle(event).get("reply", {})
        except (requests.RequestException, TimeoutError, ValueError) as exc:
            error = type(exc).__name__
            reply = {}
        seconds = time.monotonic() - then
        speech = reply.get("speech", "")
        token = reply.get("delivery")
        if token:
            home.handle(
                Event("desk", event.visit, event.seq + 1, "delivered", receipt=token)
            )
        pending = home.schedule.upcoming(home.wall())
        expected = item["expect"] in ("speak", "greet")
        ok = (
            error is None
            and bool(speech) == expected
            and bool(token) == expected
            and "card" not in reply
        )
        if item["expect"] == "greet":
            ok &= (
                reply.get("assessment") == "greet"
                and 0 < len(speech.split()) <= 12
                and "?" not in speech
                and "？" not in speech
                and not any(term in speech.lower() for term in fixture["irrelevant"])
            )
        elif item["expect"] == "speak" and "signal" in item:
            ok &= reply.get("assessment") == "speak"
        if "contains" in item:
            ok &= any(term in speech.lower() for term in item["contains"])
        if "text" in item:
            ok &= not any(term in speech.lower() for term in fixture["irrelevant"])
        if "reminder" in item:
            ok &= (
                len(pending) == 1
                and datetime.fromisoformat(pending[0]["due"])
                == datetime.fromisoformat(item["reminder"])
                and "plant" in pending[0]["text"].lower()
            )
        else:
            ok &= not pending
        passed += int(ok)
        print(
            "POSTIE_CASE",
            json.dumps(
                {
                    "id": item["id"],
                    "model": model.model,
                    "seconds": round(seconds, 3),
                    "expected": item["expect"],
                    "error": error,
                    "speech": speech,
                    "assessment": reply.get("assessment"),
                    "pending": len(pending),
                    "passed": ok,
                }
            ),
            flush=True,
        )
    home.schedule.db.close()
    print(f"Attention {passed}/{len(fixture['turns'])}")
    return int(passed != len(fixture["turns"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.parse_args()
    sys.exit(run())
