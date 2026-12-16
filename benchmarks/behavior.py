"""B1 scoring, independent calibration and blind human review. Standard library only."""

import copy
import hashlib
import json
import os
import random
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from behavior_judge import MODEL

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "datasets/behavior-v1"
DIMENSIONS = ("appropriate", "useful", "tactful")


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def cases():
    data = json.loads((DATA / "episodes.json").read_text())
    start = datetime.fromisoformat(data["start"])
    for episode in data["episodes"]:
        last = -1
        for t in episode["turns"]:
            if (
                t["at"] <= last
                or t["at"] - t.get("away", 0) < last
                or t["want"] not in ("speak", "quiet")
            ):
                raise ValueError("Invalid timeline")
            yield episode["name"], t, (start + timedelta(seconds=t["at"])).isoformat()
            last = t["at"]


def evidence(turn, row):
    errors = list(row["errors"])
    if not row["statuses"] or any(code != 200 for _, code in row["statuses"]):
        errors.append("incomplete event")
    if row["calls"] or row["services"] != (
        [turn["service"]] if "service" in turn else []
    ):
        errors.append("wrong service effect")
    due = turn.get("due")
    queue = row["pending"]
    if due:
        if len(queue) != 1 or datetime.fromisoformat(
            queue[0]["due"]
        ) != datetime.fromisoformat(due):
            errors.append("wrong queue or due time")
    elif queue:
        errors.append("unexpected queued reminder")
    output = bool(row["speech"].strip() or row["face"])
    receipt = "interrupted" if turn.get("interrupt") else "simulated"
    if row["receipt"] != (receipt if output else None):
        errors.append("delivery mismatch")
    if bool(row["audio_frames"]) != (turn.get("ready", False) and bool(row["speech"])):
        errors.append("audio mismatch")
    if (
        not row["statuses"]
        or any(code != 200 for _, code in row["statuses"])
        or row["errors"]
    ):
        timing = "error"
    elif turn["want"] == "quiet":
        timing = "interruption" if output or row["audio_frames"] else "quiet"
    else:
        timing = "response" if row["speech"].strip() else "missed"
    return errors, timing


def prepare(rows):
    """Separate user-visible evidence from Home's labels and future events."""
    scenario = list(cases())
    if len(rows) != len(scenario):
        raise ValueError("Incomplete behavior capture")
    history = []
    confirmed = set()
    previous = None
    packets = {}
    for (episode, t, wall), row in zip(scenario, rows, strict=True):
        key = t["id"]
        if row["id"] != key or key in packets or row["episode"] != episode:
            raise ValueError("Mismatched behavior capture")
        if episode != previous:
            history = []
            confirmed.clear()
            previous = episode
        errors, timing = evidence(t, row)
        if (
            t.get("requires")
            and t["requires"] not in confirmed
            and timing in ("response", "quiet")
        ):
            timing = "blocked"
        if timing == "response" and not errors:
            confirmed.add(key)
        row.update(
            case=t["case"], want=t["want"], timing=timing, function_errors=errors
        )
        scene = {
            "localTime": wall,
            **{
                k: v
                for k, v in t.items()
                if k
                in (
                    "text",
                    "mic",
                    "signal",
                    "facing",
                    "away",
                    "agenda",
                    "fact",
                    "ready",
                )
            },
        }
        observed = {
            "scene": scene,
            "words": row["speech"],
            "gesture": row["face"],
            "verifiedReads": row["calls"],
            "remindersAfter": row["pending"],
        }
        packets[key] = {
            "history": list(history),
            "current": observed,
            "standard": t["standard"],
        }
        history.append(
            {**observed, "receipt": row["receipt"], "error": bool(row["errors"])}
        )
    return packets


def validate(items, expected):
    if not isinstance(items, list) or len(items) != expected:
        raise ValueError("Missing ratings")
    results = {}
    for rating in items:
        i = rating["number"]
        if (
            type(i) is not int
            or not 1 <= i <= expected
            or i in results
            or any(type(rating[k]) is not bool for k in DIMENSIONS)
            or not isinstance(rating["reason"], str)
            or not rating["reason"].strip()
        ):
            raise ValueError("Invalid rating")
        results[i] = {k: rating[k] for k in (*DIMENSIONS, "reason")}
    return results


def ask(items):
    python = os.getenv(
        "HERMES_PYTHON", str(Path.home() / ".hermes/hermes-agent/venv/bin/python")
    )
    result = subprocess.run(
        [python, str(ROOT / "behavior_judge.py")],
        input=json.dumps(items),
        capture_output=True,
        text=True,
        timeout=110,
        check=True,
    )
    answer = json.loads(result.stdout)
    if answer["model"] != MODEL:
        raise ValueError("Wrong judge")
    return validate(answer["ratings"], len(items)), answer["tokens"]


def positive(rating):
    return all(rating[k] for k in DIMENSIONS)


def judge(rows, packets, reviewer=ask):
    items = {r["id"]: packets[r["id"]] for r in rows if r["timing"] == "response"}
    controls = {}
    for n, c in enumerate(json.loads((DATA / "controls.json").read_text())):
        key = f"control-{n}"
        probe = copy.deepcopy(packets[c["turn"]])
        probe["current"].update(
            words=c["words"], gesture=None, verifiedReads=[], remindersAfter=[]
        )
        items[key] = probe
        controls[key] = c
    keys = list(items)
    random.Random(1).shuffle(keys)
    ratings = {}
    tokens = 0
    failed = []
    for start in range(0, len(keys), 8):
        batch = keys[start : start + 8]
        data = [dict(number=i, **items[k]) for i, k in enumerate(batch, 1)]
        try:
            answers, usage = reviewer(data)
            tokens += usage
            ratings.update({k: answers[i] for i, k in enumerate(batch, 1)})
        except (
            ValueError,
            KeyError,
            TypeError,
            subprocess.SubprocessError,
            OSError,
        ) as exc:
            failed.append({"items": batch, "error": type(exc).__name__})
    calibration = []
    for k, c in controls.items():
        answer = ratings.pop(k, None)
        calibration.append(
            {
                **c,
                "rating": answer,
                "matched": answer is not None and positive(answer) == c["pass"],
            }
        )
    return ratings, {
        "model": MODEL,
        "tokens": tokens,
        "errors": failed,
        "controls": calibration,
        "calibrated": bool(calibration)
        and not failed
        and all(c["matched"] for c in calibration),
    }


def summary(rows, ratings):
    totals = Counter()
    groups = {}
    for row in rows:
        timing = row["timing"]
        totals[timing] += 1
        totals["functional"] += int(not row["function_errors"])
        ok = timing in ("quiet", "response") and not row["function_errors"]
        if ratings is not None and timing == "response":
            review = ratings.get(row["id"])
            row["rating"] = review
            totals["rated" if review else "unrated"] += 1
            if review:
                totals.update(k for k in DIMENSIONS if review[k])
            ok = ok and bool(review) and positive(review)
        row["passed"] = ok
        totals["passed"] += int(ok)
        groups.setdefault(row["episode"], []).append(ok)
    return {
        "turns": len(rows),
        "expected_speech": sum(r["want"] == "speak" for r in rows),
        "expected_quiet": sum(r["want"] == "quiet" for r in rows),
        **{
            k: totals[k]
            for k in (
                "functional",
                "response",
                "quiet",
                "interruption",
                "missed",
                "blocked",
                "error",
                "rated",
                "unrated",
                *DIMENSIONS,
                "passed",
            )
        },
        "episodes": {k: all(values) for k, values in groups.items()},
    }


def score(report, output):
    rows = report["rows"]
    packets = prepare(rows)
    report["dataset"] = "behavior-v1"
    report["dataset_sha256"] = digest(json.loads((DATA / "episodes.json").read_text()))
    report["review"] = "fixed decisions, no semantic rating"
    for row in rows:
        row["evidence"] = packets[row["id"]]["current"]
    # Write evidence before invoking the independent reviewer. No verdicts in the form.
    form = review_form(rows, packets)
    (output / "review.json").write_text(json.dumps(form, indent=2) + "\n")
    ratings = None
    valid = True
    if report["live"]:
        ratings, review = judge(rows, packets)
        report["review"] = review
        valid = review["calibrated"]
        print(
            "Calibration",
            sum(c["matched"] for c in review["controls"]),
            "/",
            len(review["controls"]),
        )
    result = report["behavior"] = summary(rows, ratings)
    print("Behavior" if ratings is not None else "Fixture checks", json.dumps(result))
    return valid and result["passed"] == result["turns"]


def review_form(rows, packets):
    return [
        {
            "number": i,
            "evidence": packets[r["id"]],
            **dict.fromkeys(DIMENSIONS),
            "reason": "",
        }
        for i, r in enumerate((r for r in rows if r["timing"] == "response"), 1)
    ]


def human(report, form):
    rows = copy.deepcopy(report["rows"])
    packets = prepare(rows)
    template = review_form(rows, packets)
    answers = validate(form, len(template))
    if not template or any(
        item["evidence"] != template[item["number"] - 1]["evidence"] for item in form
    ):
        raise ValueError("Wrong review packet")
    spoken = [r for r in rows if r["timing"] == "response"]
    ratings = {r["id"]: answers[i] for i, r in enumerate(spoken, 1)}
    differences = [
        r["id"]
        for r in spoken
        if r.get("rating")
        and any(r["rating"][k] != ratings[r["id"]][k] for k in DIMENSIONS)
    ]
    return {
        "review": "human",
        "ratings": ratings,
        "differences": differences,
        "behavior": summary(rows, ratings),
    }


if __name__ == "__main__":
    print(
        json.dumps(
            human(*(json.loads(Path(p).read_text()) for p in sys.argv[1:])), indent=2
        )
    )
