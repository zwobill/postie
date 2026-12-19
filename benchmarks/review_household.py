"""Prepare blinded household reviews and identify indistinguishable first decisions."""

import argparse
import csv
import hashlib
import json
import secrets
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

from household_score import dataset, load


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


def question_metrics(rows, checks, final_only):
    """Time direct questions, including failed requests and both inference passes."""
    questions = []
    passed = total = 0
    for row in rows:
        steps = checks[row["id"]]
        for i, expected in enumerate(steps):
            if "question" not in expected["events"] or (
                final_only and i != len(steps) - 1
            ):
                continue
            total += 1
            if i < len(row["trace"]):
                step = row["trace"][i]
                passed += int(not step["issues"])
                questions.append(step)
    times = [t["response_seconds"] for t in questions]
    return {
        "passed": passed,
        "total": total,
        "timed": len(times),
        "median_seconds": statistics.median(times) if times else None,
        "recall_calls": sum("recall_input" in t for t in questions),
        "with_history": sum(
            bool(t.get("recall_input", {}).get("pastExchanges")) for t in questions
        ),
    }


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
    candidate = "blackbox" if "blackbox" in arms else "archive"
    if candidate in arms:
        pairs = Counter()
        all_pairs = Counter()
        for key, a in arms["current"].items():
            b = arms[candidate][key]
            if a["passed"] == b["passed"]:
                outcome = "both_pass" if a["passed"] else "both_fail"
            else:
                outcome = "current_only" if a["passed"] else f"{candidate}_only"
            all_pairs[outcome] += 1
            if outages(a) or outages(b):
                pairs["error_either_arm"] += 1
            else:
                pairs[outcome] += 1
        data["all_paired_branches"] = dict(all_pairs)
        data["paired_branches"] = dict(pairs)
    return data


def timeline(case, row):
    lines = []
    for phase, trace in (("setup", row["setup"]), ("steps", row["trace"])):
        for step, observed in zip(case[phase], trace, strict=True):
            if step.get("restart"):
                lines.append("Home restarted.")
            event = (
                observed.get("question")
                or step.get("ask")
                or step.get("update", {}).get("summary")
            )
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
                f"+{step['at']} min · {step['who']} · {event}\nAssistant · {result}"
            )
    return "\n".join(lines)


def validate(report):
    if report["suite"] != "household" or not report["live"]:
        raise ValueError("Use a hosted H3 report.")
    data = dataset(report)
    cases, checks = load(data)
    for path in data.glob("*.json"):
        if hashlib.sha256(path.read_bytes()).hexdigest() != report["hashes"][path.name]:
            raise ValueError("dataset version changed")
    arms = ["current"]
    if report["compare"]:
        arms.append("blackbox" if report.get("blackbox") else "archive")
    if Counter((r["arm"], r["id"]) for r in report["rows"]) != Counter(
        (a, k) for a in arms for k in cases
    ):
        raise ValueError("incomplete run")
    return cases, checks


def prepare(report, folder):
    cases, checks = validate(report)
    rows = list(report["rows"])
    result = audit(rows, checks)
    if report.get("blackbox"):
        final = report.get("pack") == "recall"
        for arm in report["household"]:
            group = [r for r in rows if r["arm"] == arm]
            result[arm]["final_questions" if final else "questions"] = question_metrics(
                group, checks, final
            )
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


def branch(row, final_only):
    trace = row["trace"]
    issues = [
        f"{i}." + "+".join(t["issues"]) for i, t in enumerate(trace, 1) if t["issues"]
    ]
    questions = [t for t in trace if t.get("question")]
    if final_only:
        questions = questions[-1:]
    return {
        "pass": int(row["passed"]),
        "step_issues": " ".join(row["errors"] + issues),
        "504s": sum(code == 504 for t in trace for _, code in t["http"]),
        "question_seconds": "|".join(str(t["response_seconds"]) for t in questions),
        "calls": len(row["usage"]),
        "tokens": sum(v or 0 for _, v in row["usage"]),
        "missing_tokens": sum(v is None for _, v in row["usage"]),
        "last_question_pass": int(not questions[-1]["issues"]) if questions else None,
        "last_answer": questions[-1]["speech"] if questions else None,
    }


def task_metrics(row, case, checks):
    """Separate the requested queue edit from subsequent playback and receipts."""
    trace = row["trace"]
    if not row["setup"] or len(trace) != len(checks) or "bad_setup" in row["errors"]:
        raise ValueError("Missing multitask observations")
    edit = max(i for i, s in enumerate(case["steps"]) if "ask" in s)
    request = trace[edit]
    original = row["setup"][-1]["queue"]
    before = trace[edit - 1]["queue"] if edit else original
    after = request["queue"]
    target = checks[edit].get("cancel")
    if after == before:
        effect = "unchanged"
    elif "wrong_queue" in request["issues"] or "wrong_target" in request["issues"]:
        effect = "wrong"
    else:
        effect = "cancelled" if target else "added"

    # Compare survivors to their exact original SQLite text and due time.
    survivors = [entry for entry in original if entry[1] != target]
    heard = [turn["speech"] for turn in trace[edit + 1 :] if turn["receipt"]]
    on_schedule = 0
    for due, line in survivors:
        if heard.count(line) != 1:
            continue
        for step, check, turn in zip(case["steps"], checks, trace, strict=True):
            if step.get("ready") and step["at"] == due and step.get("drop"):
                if turn["speech"] != line or turn["receipt"]:
                    break
                continue
            if step.get("ready") and step["at"] >= due:
                on_schedule += int(
                    check["mode"] == "due"
                    and turn["receipt"]
                    and turn["speech"] == line
                )
                break
    return {
        "recap": trace[0]["speech"] if edit else "",
        "edit_skill": (request["decision"] or {}).get("skill", ""),
        "effect": effect,
        "retained": sum(after.count(entry) == 1 for entry in survivors),
        "delivered_once": sum(heard.count(line) == 1 for _, line in survivors),
        "on_schedule": on_schedule,
        "cancel_target_heard": int(target in heard) if target else None,
        "queue_after_edit": json.dumps(
            after, ensure_ascii=False, separators=(",", ":")
        ),
    }


def paired_rows(report):
    cases, checks = validate(report)
    if not report.get("blackbox") or report["status"] not in ("passed", "failed"):
        raise ValueError("Expected a completed shared memory comparison")
    pack = report.get("pack", "day" if report.get("day") else "controlled")
    rows = {(r["arm"], r["id"]): r for r in report["rows"]}
    for key in sorted(cases):
        pair = {"pack": pack, "seed": report["seed"], "case": key}
        for arm in ("current", "blackbox"):
            metrics = branch(rows[arm, key], pack == "recall")
            if pack == "multitask":
                metrics.update(task_metrics(rows[arm, key], cases[key], checks[key]))
            pair.update({f"{arm}_{k}": v for k, v in metrics.items()})
        trace = rows["blackbox", key]["trace"]
        inputs = [t["recall_input"] for t in trace if "recall_input" in t]
        pair["lookups"] = len(inputs)
        pair["sources"] = sum(len(q["pastExchanges"]) for q in inputs)
        if pack == "multitask":
            pair["retrieved_questions"] = " | ".join(
                e["user"] for q in inputs for e in q["pastExchanges"]
            )
        yield pair


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pairs", action="store_true", help="write paired Blackbox CSV"
    )
    parser.add_argument("reports", nargs="+", type=Path)
    args = parser.parse_args()
    writer = None
    for path in args.reports:
        report = json.loads(path.read_text())
        if args.pairs:
            for pair in paired_rows(report):
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, list(pair), lineterminator="\n")
                    writer.writeheader()
                writer.writerow(pair)
        else:
            print(json.dumps(prepare(report, path.parent / "review"), indent=2))
