"""Prepare blinded household reviews and identify indistinguishable first decisions."""

import argparse
import csv
import hashlib
import json
import secrets
from collections import Counter, defaultdict
from pathlib import Path

from household_score import DATA, load


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def collisions(rows, checks):
    # Compare the exact evidence received, never variant labels or final speech.
    # Only the first probe has a fixed history independent of the measured agent.
    groups = defaultdict(list)
    for row in rows:
        if row["trace"] and (context := row["trace"][0]["input"]):
            groups[canonical(context)].append(row["id"])
    return sorted(
        sorted(keys)
        for keys in groups.values()
        if len({canonical(checks[key][0]) for key in keys}) > 1
    )


def outages(row):
    return bool(row["errors"] or any(t["errors"] for t in row["trace"] + row["setup"]))


def audit(rows, checks):
    arms = defaultdict(dict)
    for row in rows:
        arms[row["arm"]][row["id"]] = row
    data = {}
    for arm, group in arms.items():
        conflicts = collisions(group.values(), checks)
        data[arm] = {
            "first_input_conflicts": conflicts,
            "branches_in_conflicts": sum(map(len, conflicts)),
            "branches_with_errors": [k for k, v in group.items() if outages(v)],
        }
    if "archive" in arms:
        pairs = Counter()
        for key, a in arms["current"].items():
            b = arms["archive"][key]
            if outages(a) or outages(b):
                pairs["error_either_arm"] += 1
            elif a["passed"] == b["passed"]:
                pairs["both_pass" if a["passed"] else "both_fail"] += 1
            else:
                pairs["current_only" if a["passed"] else "archive_only"] += 1
        data["paired_branches"] = dict(pairs)
    return data


def timeline(case, row):
    lines = []
    for phase, trace in (("setup", row["setup"]), ("steps", row["trace"])):
        for step, observed in zip(case[phase], trace, strict=True):
            if step.get("restart"):
                lines.append("Home restarted.")
            event = step.get("ask") or step.get("update", {}).get("summary")
            if not event:
                event = (
                    "Speaker available" if step.get("ready") else "Listener available"
                )
            if observed["errors"]:
                result = "System error"
            elif observed["receipt"]:
                result = observed["speech"]
            elif observed["speech"]:
                result = "[Interrupted] " + observed["speech"]
            else:
                result = "[Quiet]"
            lines.append(
                f"+{step['at']} min · {step['who']} · {event}\nPostie · {result}"
            )
    return "\n".join(lines)


def prepare(report, folder):
    if report["suite"] != "household" or not report["live"]:
        raise ValueError("Use a hosted H3 report.")
    data = DATA.with_name("household-day-v1") if report.get("day") else DATA
    cases, checks = load(data)
    for path in data.glob("*.json"):
        if hashlib.sha256(path.read_bytes()).hexdigest() != report["hashes"][path.name]:
            raise ValueError("dataset version changed")
    rows = list(report["rows"])
    if len(rows) != len(cases) * (1 + int(report["compare"])):
        raise ValueError("incomplete run")
    result = audit(rows, checks)
    secrets.SystemRandom().shuffle(rows)
    folder.mkdir(exist_ok=False)
    mapping = {}
    with (folder / "blind.csv").open("x", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(
            ["code", "story", "relevant", "timely", "right_listener", "notes"]
        )
        for i, row in enumerate(rows):
            mapping[str(i)] = [row["arm"], row["id"]]
            writer.writerow([i, timeline(cases[row["id"]], row), "", "", "", ""])
    for name, details in [("key", mapping), ("audit", result)]:
        (folder / f"{name}.json").write_text(json.dumps(details, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    print(json.dumps(prepare(report, args.report.parent / "review"), indent=2))
