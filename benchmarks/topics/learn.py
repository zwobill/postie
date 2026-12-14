"""One bounded round of skill improvement, with a separate test of the editor."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check_skill(original, candidate):
    """The experiment can change instructions, never the skill's interface."""
    header, separator, body = candidate.partition("\n---\n")
    if (
        not separator
        or header != original.partition("\n---\n")[0]
        or not body.strip()
        or len(candidate) > 4000
    ):
        raise ValueError("Expected a short revision with unchanged metadata")


def improves(before, after):
    """Fix the lesson, improve on unseen cases and preserve every prior pass."""
    return (
        len(before) == len(after)
        and len(before) > 1
        and after[0]
        and sum(after[1:]) > sum(before[1:])
        and all(not old or new for old, new in zip(before, after))
    )


def load_selected(folder, names):
    if folder is None:
        return {}
    skills = json.loads((folder / "selected.json").read_text())
    result = {}
    for name in names:
        if name in skills:
            check_skill((ROOT / name / "SKILL.md").read_text(), skills[name])
            result[name] = skills[name]
    return result


def learn(directory, lessons, histories, decide, previous=None):
    # Keep all edits in fresh Hermes profiles. Publish only complete comparisons.
    for lesson in lessons.values():
        cases = [lesson["lesson"], *lesson["unseen"]]
        events = {json.dumps(case["event"], sort_keys=True) for case in cases}
        if len(events) != len(cases) or len(events) < 2:
            raise ValueError("Supply distinct teaching and held-out events")
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    names = [*lessons, "improve"]
    original = {n: (ROOT / n / "SKILL.md").read_text() for n in names}
    installed = [p.parent.name for p in ROOT.glob("*/SKILL.md")]
    original.update(load_selected(previous, installed))
    inputs = {"lessons": lessons, "history": histories, "skills": original}
    (directory / "inputs.json").write_text(json.dumps(inputs, indent=2))
    selected = original.copy()
    model = None

    def call(label, request):
        nonlocal model
        result = decide(request)
        model = model or result["model"]
        if result["model"] != model:
            raise RuntimeError("Model changed during the comparison")
        (directory / f"{label}.json").write_text(json.dumps(result, indent=2))
        return result

    def score(name, version, skill):
        lesson = lessons[name]
        results = []
        cases = [lesson["lesson"], *lesson["unseen"]]
        for i, case in enumerate(cases):
            result = call(
                f"{name}-{version}-{i}",
                {
                    "packs": [name],
                    "skills": {name: skill},
                    "history": histories[name],
                    "turn": {"event": case["event"]},
                },
            )
            if name not in result["viewed"]:
                raise RuntimeError("Task skill was not read")
            decision = result["decision"]
            results.append(decision)
        passed = [
            [d["action"], d["value"]] == c["expected"]
            for d, c in zip(results, cases, strict=True)
        ]
        for i, ok in enumerate(passed):
            print(
                "POSTIE_CASE "
                + json.dumps(
                    {
                        "pack": name,
                        "version": version,
                        "case": i,
                        "split": "held_out" if i else "lesson",
                        "model": model,
                        "decision": results[i],
                        "expected": cases[i]["expected"],
                        "passed": ok,
                    }
                ),
                flush=True,
            )
        return passed, results[0]

    def revise(name, editor, feedback, label):
        skills = {"improve": editor, name: original[name]}
        result = call(
            label,
            {
                "packs": list(skills),
                "skills": skills,
                "history": [],
                "edit": name,
                "turn": {"target": name, "feedback": feedback},
            },
        )
        candidate = result["candidate"]
        check_skill(original[name], candidate)
        return candidate

    # The first task supplies experience. The next task compares editors on
    # identical starting text and feedback, with no validation answers exposed.
    editor = original["improve"]
    challenger = None
    report = {}
    for name, lesson in lessons.items():
        baseline, observed = score(name, "baseline", original[name])
        entry = report[name] = {"baseline": baseline, "winner": "baseline"}
        if baseline[0]:
            continue
        feedback = {
            "event": lesson["lesson"]["event"],
            "observed": observed,
            "correction": lesson["correction"],
        }
        candidate = revise(name, editor, feedback, f"{name}-proposal")
        current, changed = score(name, "current", candidate)
        entry["current"] = current
        if candidate != original[name] and improves(baseline, current):
            selected[name] = candidate
            entry["winner"] = "current"
        if challenger is None:
            challenger = revise(
                "improve",
                editor,
                {
                    "editing_example": feedback,
                    "original_task": original[name],
                    "edited_task": candidate,
                    "replayed_decision": changed,
                    "goal": "Improve how you revise other skills using this experience.",
                },
                "editor-proposal",
            )
            continue
        alternative = revise(name, challenger, feedback, f"{name}-alternative")
        trial, _ = score(name, "alternative", alternative)
        entry["alternative"] = trial
        if (
            challenger != editor
            and alternative not in (original[name], candidate)
            and improves(baseline, trial)
            and improves(current, trial)
        ):
            selected[name] = alternative
            selected["improve"] = challenger
            entry["winner"] = "alternative"
        break

    report["editor_changed"] = selected["improve"] != editor
    (directory / "report.json").write_text(json.dumps(report, indent=2))
    pending = directory / "selected.tmp"
    pending.write_text(json.dumps(selected, indent=2))
    pending.replace(directory / "selected.json")
    print(json.dumps(report, indent=2))
    print("Selected skills", directory / "selected.json")
    return report
