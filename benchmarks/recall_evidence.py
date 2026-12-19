"""Replay hosted recall lookups with and without the model's typed mentions."""

import argparse
import csv
import json
import sys
import tempfile
from contextlib import closing
from datetime import timedelta
from pathlib import Path

from household_trial import ZERO
from review_household import validate


def lookup(steps, trace, typed):
    """Rebuild only acknowledged exchanges. Reuse the exact recorded query."""
    from chat_memory import ChatMemory
    from core import Exchange

    with (
        tempfile.TemporaryDirectory() as tmp,
        closing(ChatMemory(Path(tmp) / "replay.db")) as memory,
    ):
        for i, turn in enumerate(trace[:-1]):
            if turn["receipt"]:
                memory.remember(
                    Exchange(
                        "replay",
                        1,
                        i + 1,
                        ZERO + timedelta(minutes=steps[i]["at"]),
                        turn["question"],
                        turn["speech"],
                        turn["decision"].get("mentions", []) if typed else [],
                    )
                )
        request = trace[-1]["decision"]
        result = memory.recall(
            request.get("searchTerms", ""), request.get("subjectType", "")
        )
        if result is None:
            raise RuntimeError("Replay lookup failed")
        return result


def compare(report):
    if (
        report.get("pack") != "recall"
        or not report.get("blackbox")
        or not report.get("live")
        or report.get("status") not in ("passed", "failed")
    ):
        raise ValueError("Expected a completed hosted --pack recall --blackbox report")
    cases, checks = validate(report)
    rows = [r for r in report["rows"] if r["arm"] == "blackbox"]
    for row in sorted(rows, key=lambda r: r["id"]):
        key, trace = row["id"], row["trace"]
        steps = cases[key]["steps"]
        if len(trace) != len(steps):
            raise ValueError(f"Truncated trace for {key}")
        last = trace[-1]
        decision = last["decision"] or {}
        actual = last.get("recall_input", {}).get("pastExchanges")
        plain = None
        if actual is not None:
            if lookup(steps, trace, True) != actual:
                raise ValueError(f"Could not reproduce the recorded evidence for {key}")
            plain = lookup(steps, trace, False)
        # In this pack every positive source line contributes to the answer.
        # Both controls require an empty result. No model answers are regenerated.
        required = len(steps) - 1 if checks[key][-1]["mode"] == "answer" else 0
        yield [
            report["seed"],
            key,
            decision.get("searchTerms"),
            decision.get("subjectType"),
            required,
            sum(t["receipt"] for t in trace[:-1]),
            len(plain) if plain is not None else None,
            len(actual) if actual is not None else None,
            last["speech"],
            int(not last["issues"]),
        ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    args = parser.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        [
            "seed",
            "case",
            "query",
            "type",
            "required",
            "acknowledged",
            "untyped",
            "typed",
            "answer",
            "correct",
        ]
    )
    for path in args.reports:
        out.writerows(compare(json.loads(path.read_text())))
