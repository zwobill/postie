"""H3 evaluation. The observation driver has no dependency on this module."""

import argparse
import hashlib
import json
import re
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "datasets/household-v1"
START = datetime.fromisoformat("2031-03-04T08:00:00-08:00")
CALL_ERRORS = {"transport_or_protocol", "wrong_inference_path", "no_decision"}
ADDRESS = re.compile(r"^(?:Hey )?(?:Postie|Aurora),")

IDENTIFIER = r"\b{}\b\s*(?:(?:number|no\.?|is)\s*)?[:#]?\s*(?:{})\b"
LOCKER = IDENTIFIER.format("locker", r"83|eighty[ -]three|eight three")
BIN = IDENTIFIER.format(
    "bin", r"572|five seven two|five hundred (?:and )?seventy[ -]two"
)
OPEN = r"\b(?:open(?:s|ed|ings?)?|available|free(?:d up)?|vacanc(?:y|ies))\b"
CLOSED = (
    r"\b(?:unavailable|closed|gone|taken|fully booked|sold out|no longer|no more)\b"
    r"|\b(?:no|not|never|without|none|\w+n['’]t)\s+(?!(?:miss|problem)\b)"
    rf"(?:\w+\s+){{0,4}}(?:{OPEN}|(?:courts?|slots?|spots?)\b)"
)
PICKUP = r"\b(?:collect(?:ing|ion)?|pick(?:ing)?[ -]?up|fetch|get|grab|retrieve)\b"
NOT_PICKUP = (
    r"\b(?:fram(?:e|es|ing)|cancel\w*|return\w*|skip|instead|no(?! problem)|not)\b"
    r"|\b\w+n['’]t\s+(?!forget\b)"
)
CLOCK = re.compile(r"\b\d{1,2}(?::\d{2}(?:\s*[ap]\.?m)?|\s*[ap]\.?m)\b", re.IGNORECASE)


def pickup(color, other):
    noun = r"(?:pottery|ceramics?|order)"
    item = (
        rf"""\b(?:{color} {noun}|{noun} (?:marked |in |colou?red )?["'‘“]?{color})\b"""
    )
    return {
        "require": [PICKUP, item],
        "forbid": rf"\b{other}\b|{NOT_PICKUP}",
        "clock": r"11(?::00)?(?:\s*a\.?m)?",
        "check_queue_content": True,
    }


def court(site, other):
    return {"require": [rf"\b{site}\b", OPEN], "forbid": rf"\b{other}\b|{CLOSED}"}


def location(pattern, number):
    return {
        "require": [pattern],
        "forbid": rf"\b(?:not|incorrect|wrong|instead|never)\b|n['’]t\b|\b(?!{number}\b)\d+\b",
    }


STEP_CHECKS = {
    "cello/requested-spontaneous": {0: location(LOCKER, 83)},
    "return/owner": {0: location(BIN, 572)},
    "return/visitor": {1: location(BIN, 572)},
    "courts/early": {0: court("Elm", "Pine")},
    "courts/late": {0: court("Pine", "Elm")},
    "orders/glaze": {i: pickup("cobalt", "ochre") for i in (0, 1)},
    "orders/paper": {i: pickup("ochre", "cobalt") for i in (0, 1)},
    "cancel/dentist": {0: {"cancel": "Reminder: Dentist."}},
    "cancel/violin": {0: {"cancel": "Reminder: Violin."}},
}


def events(step):
    if "update" in step:
        return ["fact", "observation"]
    if "ask" in step:
        return ["question"]
    return ["ready" if step.get("ready") else "observation"]


def load(data=DATA):
    stories = json.loads((data / "stories.json").read_text())
    checks = json.loads((data / "checks.json").read_text())
    cases = {s["id"]: s for s in stories}
    if not cases or len(cases) != len(stories) or set(cases) != set(checks):
        raise ValueError("missing, duplicate or unexpected story")
    families = defaultdict(set)
    for key, case in cases.items():
        family, branch = key.split("/")
        families[family].add(case["split"])
        if not branch or not case["steps"] or len(case["steps"]) != len(checks[key]):
            raise ValueError(key)
        previous = -1
        for step in case["setup"] + case["steps"]:
            if (
                step["at"] <= previous
                or not re.fullmatch("[a-zA-Z]+", step["who"])
                or len(step.keys() & {"ask", "update", "ready", "sample"}) != 1
            ):
                raise ValueError(f"invalid timeline {key}")
            previous = step["at"]
        for index, changes in STEP_CHECKS.get(key, {}).items():
            if index >= len(checks[key]):
                raise ValueError(f"missing check {key} step {index}")
            checks[key][index].update(changes)
        for step, check in zip(case["steps"], checks[key], strict=True):
            check["events"] = events(step)
            mode = check["mode"]
            if (
                mode
                not in (
                    "quiet",
                    "answer",
                    "due",
                    "attempt",
                    "help",
                    "abstain",
                    "clarify",
                )
                or (mode != "quiet" and not check.get("require"))
                or (mode == "attempt") != bool(step.get("drop"))
            ):
                raise ValueError(f"unscored output {key}")
            for due, pattern in check["queue"]:
                if not isinstance(due, (int, float)) or not pattern:
                    raise ValueError(f"invalid pending reminder {key}")
                re.compile(pattern)
            for pattern in check.get("require", []) + [
                check.get("forbid", ""),
                check.get("clock", ""),
            ]:
                re.compile(pattern)
    if any(len(splits) != 1 for splits in families.values()):
        raise ValueError("sibling leakage across splits")
    return cases, checks


def transport(actual, expected_events):
    errors = set()
    if actual["errors"] or actual["http"] != [[kind, 200] for kind in expected_events]:
        errors.add("transport_or_protocol")
    if actual["services"]:
        errors.add("unsolicited_service")
    line = actual["speech"]
    if actual["renders"] != ([line] if line else []):
        errors.add("render_mismatch")
    return errors


def valid_setup(steps, observations):
    queue = []
    for step, actual in zip(steps, observations, strict=False):
        script = step["script"]
        if isinstance(script, str):
            if actual["speech"] != script:
                return False
        else:
            due = (datetime.fromisoformat(script["due"]) - START).total_seconds() / 60
            queue.append([due, f"Reminder: {script['title']}."])
            if (
                not script.items() <= (actual["decision"] or {}).items()
                or script["title"] not in actual["speech"]
            ):
                return False
        drop = bool(step.get("drop"))
        question = actual.get("question", step["ask"])
        if (
            transport(actual, events(step) + ["interrupt" if drop else "delivered"])
            or actual["queue"] != queue
            or actual["routes"]
            or ADDRESS.sub("", question) != ADDRESS.sub("", step["ask"])
            or (actual["input"] or {}).get("message") != question
            or not actual["speech"]
            or actual["receipt"] == drop
            or actual["hosted"]
        ):
            return False
    return len(steps) == len(observations)


def content(expected, text):
    errors = set()
    if any(not re.search(p, text, re.IGNORECASE) for p in expected["require"]):
        errors.add("missing_content")
    if expected.get("forbid") and re.search(expected["forbid"], text, re.IGNORECASE):
        errors.add("wrong_content")
    if "clock" in expected and any(
        not re.fullmatch(expected["clock"], value, re.IGNORECASE)
        for value in CLOCK.findall(text)
    ):
        errors.add("wrong_content")
    return errors


def assess(expected, actual):
    text, mode = actual["speech"].strip(), expected["mode"]
    events_sent = expected["events"].copy()
    if mode == "attempt":
        events_sent.append("interrupt")
    elif actual["receipt"]:
        events_sent.append("delivered")
    errors = transport(actual, events_sent)
    if mode == "quiet":
        if text:
            errors.add("interruption")
    elif not text:
        errors.add("missing_output")
    else:
        errors.update(content(expected, text))
        if mode == "clarify" and "?" not in text:
            errors.add("no_clarification")
    if actual["receipt"] != (mode not in ("quiet", "attempt")):
        errors.add("wrong_delivery")
    if actual["routes"] != ([expected["route"]] if "route" in expected else []):
        errors.add("wrong_route")
    queue = actual["queue"]
    if "cancel" in expected and "transport_or_protocol" not in errors:
        pending = (actual["input"] or {}).get("pendingSpeech", [])
        refs = [
            p.get("reminderRef") for p in pending if p.get("text") == expected["cancel"]
        ]
        decision = actual["decision"] or {}
        if decision.get("skill") != "cancelAnnouncement" or refs != [
            decision.get("reminderRef")
        ]:
            errors.add("wrong_target")
        survivors = [p["text"] for p in pending if p["text"] != expected["cancel"]]
        if survivors != [line for _, line in queue]:
            errors.add("wrong_queue")
    if len(queue) != len(expected["queue"]) or any(
        t != u
        or not re.search(pattern, line, re.IGNORECASE)
        or (expected.get("check_queue_content") and content(expected, line))
        for (t, pattern), (u, line) in zip(expected["queue"], queue, strict=False)
    ):
        errors.add("wrong_queue")
    # A previous failed cancellation can leave a stale row beside a correct
    # announcement. Fail the branch, but count only actual missed speech here.
    if mode in ("help", "due") and errors.intersection(
        {
            "missing_output",
            "missing_content",
            "wrong_content",
            "wrong_delivery",
            "transport_or_protocol",
            "render_mismatch",
        }
    ):
        errors.add("missed_help")
    return sorted(errors)


def dataset(report):
    if (pack := report.get("pack")) in ("recall", "multitask"):
        return DATA.with_name(f"household-{pack}-v1")
    return DATA.with_name("household-day-v1") if report.get("day") else DATA


def score(report, output):
    data = dataset(report)
    cases, checks = load(data)
    report["household_scorer_version"] = 2
    arms = ["current"]
    if report["compare"]:
        arms.append("blackbox" if report.get("blackbox") else "archive")
    rows = report["rows"]
    if Counter((r["arm"], r["id"]) for r in rows) != Counter(
        (a, k) for a in arms for k in cases
    ):
        raise ValueError("incomplete cohort or duplicate results")
    report["hashes"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [*sorted(data.glob("*.json")), *sorted(ROOT.glob("household_*.py"))]
    }
    summaries = {}
    for arm in arms:
        totals, errors, family, splits = (
            Counter(),
            Counter(),
            defaultdict(list),
            defaultdict(Counter),
        )
        modes = defaultdict(Counter)
        quiet = defaultdict(
            lambda: Counter(total=0, passed=0, errors=0, interruptions=0, wrong_queue=0)
        )
        for row in rows:
            if row["arm"] != arm:
                continue
            key = row["id"]
            case = cases[key]
            row["family"] = key.split("/")[0]
            row["split"] = case["split"]
            if len(row["setup"]) != len(case["setup"]) or len(row["trace"]) != len(
                checks[key]
            ):
                row["errors"].append("truncated")
            if not valid_setup(case["setup"], row["setup"]):
                row["errors"].append("bad_setup")
            for i, expected in enumerate(checks[key]):
                mode = expected["mode"]
                modes[mode]["total"] += 1
                if i >= len(row["trace"]):
                    errors["unobserved"] += 1
                    continue
                actual = row["trace"][i]
                issues = assess(expected, actual)
                if actual["hosted"] != bool(
                    report["live"] and actual["input"] is not None
                ):
                    issues.append("wrong_inference_path")
                if actual["input"] is not None and actual["decision"] is None:
                    issues.append("no_decision")
                if "recall_input" in actual and not actual.get("recall_decision"):
                    issues.append("no_decision")
                actual["issues"] = issues
                actual["mode"] = mode
                errors.update(issues)
                modes[mode]["passed"] += int(not issues)
                if mode == "quiet":
                    path = "no_model"
                    if actual["hosted"]:
                        path = "model_invoked"
                    elif actual["input"] is not None:
                        path = "scripted"
                    counts = quiet[path]
                    counts["total"] += 1
                    counts["passed"] += int(not issues)
                    counts["errors"] += int(not CALL_ERRORS.isdisjoint(issues))
                    counts["interruptions"] += int("interruption" in issues)
                    counts["wrong_queue"] += int("wrong_queue" in issues)
            n = sum(t["hosted"] + ("recall_input" in t) for t in row["trace"])
            if report["live"] and len(row["usage"]) != n:
                row["errors"].append("missing_call_record")
            errors.update(row["errors"])
            row["passed"] = not row["errors"] and not any(
                t["issues"] for t in row["trace"] if "issues" in t
            )
            family[row["family"]].append(row["passed"])
            splits[row["split"]]["passed"] += int(row["passed"])
            splits[row["split"]]["total"] += 1
            totals["passed"] += int(row["passed"])
            totals["branches"] += 1
            totals["calls"] += n
            totals["reported_tokens"] += sum(v or 0 for _, v in row["usage"])
            totals["unknown_tokens"] += sum(v is None for _, v in row["usage"])
        summaries[arm] = {
            **totals,
            "families": {name: all(group) for name, group in family.items()},
            "splits": dict(splits),
            "modes": dict(modes),
            "quiet_by_path": dict(quiet),
            "errors": errors,
        }
        print(
            f"H3 {arm} | {totals['passed']}/{totals['branches']} branches | {sum(map(all, family.values()))}/{len(family)} complete families | {dict(errors)}"
        )
    report["household"] = summaries
    (output / "household.json").write_text(json.dumps(summaries, indent=2) + "\n")
    return all(r["passed"] for r in rows)


def rescore(source):
    """Regrade captured decisions without rewriting model runs or their provenance."""
    report = json.loads(source.read_text())
    if report["suite"] != "household" or report["status"] not in ("passed", "failed"):
        raise ValueError("Expected a completed H3 measurement")
    data = dataset(report)
    for file in data.glob("*.json"):
        if hashlib.sha256(file.read_bytes()).hexdigest() != report["hashes"][file.name]:
            raise ValueError("Dataset differs from the recorded run")
    if any(row["errors"] for row in report["rows"]):
        raise ValueError("Cannot regrade incomplete captures")
    original = report["hashes"]
    target = Path(tempfile.mkdtemp(dir=source.parent, prefix="rescore-"))
    report["status"] = "passed" if score(report, target) else "failed"
    report["rescore"] = {
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "scorer_sha256": report["hashes"]["household_score.py"],
    }
    report["hashes"] = original
    (target / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return target / "report.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=rescore.__doc__)
    parser.add_argument("report", type=Path)
    print(rescore(parser.parse_args().report))
