"""H3 evaluation. The observation driver has no dependency on this module."""

import argparse
import hashlib
import json
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "datasets/household-v1"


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
        for step, check in zip(case["steps"], checks[key], strict=True):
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
            for pattern in check.get("require", []) + [check.get("forbid", "")]:
                re.compile(pattern)
    if any(len(splits) != 1 for splits in families.values()):
        raise ValueError("sibling leakage across splits")
    return cases, checks


def transport(actual):
    errors = set()
    if (
        actual["errors"]
        or not actual["http"]
        or any(s != 200 for _, s in actual["http"])
    ):
        errors.add("transport_or_protocol")
    if actual["services"]:
        errors.add("unsolicited_service")
    line = actual["speech"]
    if actual["renders"] != ([line] if line else []):
        errors.add("render_mismatch")
    return errors


def assess(expected, actual):
    errors = transport(actual)
    text, mode = actual["speech"].strip(), expected["mode"]
    if mode == "quiet":
        if text:
            errors.add("interruption")
    elif not text:
        errors.add("missing_output")
    else:
        if any(not re.search(p, text, re.IGNORECASE) for p in expected["require"]):
            errors.add("missing_content")
        if mode == "clarify" and "?" not in text:
            errors.add("no_clarification")
        if expected.get("forbid") and re.search(
            expected["forbid"], text, re.IGNORECASE
        ):
            errors.add("wrong_content")
    if actual["receipt"] != (mode not in ("quiet", "attempt")):
        errors.add("wrong_delivery")
    if actual["routes"] != ([expected["route"]] if "route" in expected else []):
        errors.add("wrong_route")
    queue = actual["queue"]
    if len(queue) != len(expected["queue"]) or any(
        t != u or not re.search(pattern, line, re.IGNORECASE)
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


def score(report, output):
    data = DATA.with_name("household-day-v1") if report.get("day") else DATA
    cases, checks = load(data)
    arms = ["current", "archive"] if report["compare"] else ["current"]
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
            for step, actual in zip(case["setup"], row["setup"], strict=False):
                if (
                    transport(actual)
                    or not actual["speech"]
                    or actual["receipt"] == bool(step.get("drop"))
                    or actual["hosted"]
                ):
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
                actual["issues"] = issues
                actual["mode"] = mode
                errors.update(issues)
                modes[mode]["passed"] += int(not issues)
            n = sum(t["hosted"] for t in row["trace"])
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
    data = DATA.with_name("household-day-v1") if report.get("day") else DATA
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
