"""Run a versioned Postie benchmark and keep a fresh evidence directory per run."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = 1
# Each row names the acceptance cases and the scope of the result.
SUITES = {
    "household": (
        "H3",
        "task switching, long-term recall, proactive follow-through and verified effects",
    ),
    "participation": (
        "M6",
        "timing on matched follow-ups, side conversations and openings to help",
    ),
    "behavior": (
        "B1",
        "household timelines, interruption and omission counts, independent review with --live",
    ),
    "home": (
        "H2",
        "Home HTTP episodes, actual coordinator, optional hosted decisions and skill/tool checks",
    ),
    "continuity": ("M7", "recent exchanges, changed circumstances and repeat offers"),
    "attention": (
        "M6 M11",
        "first and repeat arrivals, a timely update and directed speech",
    ),
    "replay": (
        "C1 C2",
        "locked regression tests, simulated visits and mock transports",
    ),
    "services": ("M4", "shipped conversation bridge with synthetic MCP services"),
    "cooldown": ("E1", "installed Hermes event filter with a fake clock"),
    "events": ("E2", "temporary Core, delayed and duplicate deliveries"),
    "shopping": ("A1 A2", "temporary Core, two note images and simulated visit"),
    "topics": ("A6 A8", "event mappings, then topic decisions with --live"),
    "restart": ("A9", "correct, restart and transfer between runtimes"),
    "history": (
        "A10",
        "correction, paraphrase and absent record across 1,000 messages",
    ),
    "rsi": ("R1 R2", "task revision and matched comparison of editors"),
    "reuse": (
        "R3",
        "replay selected procedures, check list effects and repeat lessons",
    ),
}
LIVE_ONLY = {
    "participation",
    "continuity",
    "attention",
    "services",
    "restart",
    "history",
    "rsi",
    "reuse",
}
LOCAL_ONLY = {"replay", "cooldown"}


def digest(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(p.relative_to(ROOT).as_posix().encode() + b"\0")
        h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def commands(args, output):
    live = ["--live"] if args.live else []
    core = ["uv", "run", "--no-project", "--python", "3.14", "--script"]
    if args.suite == "household":
        yield [
            "uv",
            "run",
            "--no-project",
            *(
                ["--python", "3.12", "--with", str(args.blackbox)]
                if args.blackbox
                else []
            ),
            "--script",
            "household_trial.py",
            "--seed",
            str(args.seed),
            *live,
            *(["--compare"] if args.compare else []),
            *(["--blackbox"] if args.blackbox else []),
            *([f"--{args.pack[0]}"] if args.pack else []),
        ]
    elif args.suite == "continuity":
        yield [
            "uv",
            "run",
            "--no-project",
            "--script",
            "home_trial.py",
            "--continuity",
            *live,
        ]
    elif args.suite in ("home", "attention", "behavior", "participation"):
        yield ["uv", "run", "--no-project", "--script", f"{args.suite}_trial.py", *live]
    elif args.suite == "replay":
        yield [
            "uv",
            "run",
            "--locked",
            "--python",
            "3.12",
            "python",
            "-m",
            "unittest",
            "-v",
        ]
    elif args.suite == "services":
        yield ["uv", "run", "--no-project", "--script", "services.py", *live]
    elif args.suite == "cooldown":
        yield [
            os.getenv(
                "HERMES_PYTHON",
                str(Path.home() / ".hermes/hermes-agent/venv/bin/python"),
            ),
            "check_cooldown.py",
        ]
    elif args.suite == "history":
        yield [sys.executable, "history_trial.py", *live, "--seed", str(args.seed)]
    elif args.suite == "restart":
        yield [
            *core,
            "restart_trial.py",
            *live,
            "--writer",
            args.writer,
            "--seed",
            str(args.seed),
        ]
    elif args.suite in ("shopping", "events"):
        script = "visit_events.py" if args.suite == "events" else "assist_trial.py"
        yield [*core, script, *live]
    else:
        base = [*core, "topics/run.py", *live]
        for pack in args.pack or []:
            base.extend(["--pack", pack])
        if args.use:
            base.extend(["--use", str(args.use / "selection")])
        if args.runtime:
            base.extend(["--runtime", args.runtime])
        if args.suite in ("topics", "reuse"):
            yield base
        if args.suite in ("rsi", "reuse"):
            yield [
                *base,
                "--learn",
                str(output / "selection"),
                "--lessons",
                str(output / "lessons.yaml"),
            ]


def retained(previous, replay):
    """A replay must keep every prior pass, including near misses."""
    for name, row in previous.items():
        if name == "editor_changed":
            continue
        old = row[row["winner"]]
        current = replay[name]
        new = current["baseline"]
        if "current" in current or not new[0] or len(old) != len(new):
            return False
        if any(a and not b for a, b in zip(old, new)):
            return False
    return True


def execute(args, output):
    source = [
        p
        for item in ROOT.iterdir()
        if item.name != "results" and not item.name.startswith(".")
        for p in ([item] if item.is_file() else item.rglob("*"))
        if p.suffix in {".py", ".yaml", ".toml", ".lock", ".json"}
        or p.name == "SKILL.md"
    ]
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        check=False,
        text=True,
        capture_output=True,
    ).stdout.strip()
    report = {
        "version": VERSION,
        "suite": args.suite,
        "related_cases": SUITES[args.suite][0].split(),
        "mode": "hosted" if args.live else "fixture",
        "live": args.live,
        "git": revision,
        "benchmark_sha256": digest(source),
        "started": datetime.now(UTC).isoformat(),
        "commands": [],
        "rows": [],
        "status": "incomplete",
    }
    start = time.monotonic()
    if args.suite in (
        "services",
        "household",
        "home",
        "attention",
        "continuity",
        "behavior",
        "participation",
    ):
        report["bridge_sha256"] = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT.parent / "Home").glob("*.py")
            if not p.name.startswith("test_")
        }
    if args.suite == "household":
        report["scorer_version"] = 2
        report["compare"] = bool(args.compare or args.blackbox)
        if args.blackbox:
            report["blackbox"] = {
                "scope": "household",
                "git": subprocess.run(
                    ["git", "rev-parse", "HEAD"],
                    cwd=args.blackbox,
                    check=False,
                    capture_output=True,
                    text=True,
                ).stdout.strip(),
                "sources": {
                    str(p.relative_to(args.blackbox)): hashlib.sha256(
                        p.read_bytes()
                    ).hexdigest()
                    for p in sorted((args.blackbox / "src/blackbox_memory").rglob("*"))
                    if p.suffix in {".py", ".sql", ".yaml"}
                },
            }
        report["day"] = args.pack == ["day"]
        report["pack"] = args.pack[0] if args.pack else "controlled"
    if args.suite in ("history", "restart", "household"):
        report["seed"] = args.seed
    if args.live:
        report["provider"] = {
            "household": "Google",
            "behavior": "Google + OpenAI",
            "attention": "Google",
            "participation": "Google",
            "continuity": "Google",
            "services": "Google + OpenAI",
            "home": "Google + OpenAI",
        }.get(args.suite, "OpenAI")
    try:
        if args.use:
            selected = args.use / "selection/selected.json"
            report["selection_sha256"] = hashlib.sha256(
                selected.read_bytes()
            ).hexdigest()
        if args.suite in ("rsi", "reuse"):
            lessons = (
                args.lessons
                or (args.use if args.suite == "reuse" else ROOT / "topics")
                / "lessons.yaml"
            )
            data = lessons.read_bytes()
            (output / "lessons.yaml").write_bytes(data)
            report["lessons_sha256"] = hashlib.sha256(data).hexdigest()
        with (output / "run.log").open("x") as log:
            for command in commands(args, output):
                report["commands"].append(command)
                with subprocess.Popen(
                    command,
                    cwd=ROOT,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                ) as proc:
                    for line in proc.stdout:
                        log.write(line)
                        print(line, end="", flush=True)
                        if line.startswith("POSTIE_CASE "):
                            report["rows"].append(json.loads(line.split(" ", 1)[1]))
                    code = proc.wait()
                    report["exit_code"] = code
                if code:
                    report["status"] = "failed"
                    return code
        if args.suite not in LOCAL_ONLY and not report["rows"]:
            raise ValueError("Benchmark exited without recording any cases")
        if args.suite == "household":
            import household_score

            if not household_score.score(report, output):
                report["status"] = "failed"
                return 1
        if args.suite == "behavior":
            import behavior

            if not behavior.score(report, output):
                report["status"] = "failed"
                return 1
        if args.suite in ("rsi", "reuse"):
            selection = output / "selection"
            scores = json.loads((selection / "report.json").read_text())
            report["scores"] = scores
            comparisons = [
                row for key, row in scores.items() if key != "editor_changed"
            ]
            report["task_gains"] = sum(
                row["winner"] != "baseline" for row in comparisons
            )
            report["editor_result"] = (
                "improved"
                if scores["editor_changed"]
                else "no_gain"
                if any("alternative" in row for row in comparisons)
                else "not_compared"
            )
            if args.suite == "reuse" and (
                (selection / "selected.json").read_bytes() != selected.read_bytes()
                or not retained(
                    json.loads((args.use / "selection/report.json").read_text()), scores
                )
            ):
                report["status"] = "failed"
                return 1
        report["status"] = "completed" if args.suite == "rsi" else "passed"
        return 0
    except (OSError, ValueError, KeyError) as error:
        report["error"] = str(error)
        print(error, file=sys.stderr)
        return 1
    finally:
        if args.suite in ("home", "continuity"):
            groups = {}
            for row in report["rows"]:
                bucket = groups.setdefault(row["group"], {"passed": 0, "total": 0})
                bucket["total"] += 1
                bucket["passed"] += int(row["passed"])
            report["groups"] = groups
            report["passed"] = sum(v["passed"] for v in groups.values())
            report["total"] = len(report["rows"])
        report["models"] = sorted(
            {r[key] for r in report["rows"] for key in ("model", "router") if key in r}
        )
        report["seconds"] = round(time.monotonic() - start, 2)
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(report["status"], output / "report.json", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=["list", *SUITES])
    parser.add_argument("--live", action="store_true", help="allow hosted inference")
    parser.add_argument(
        "--blackbox",
        type=Path,
        help="H3 paired Home --shared-memory trial, path to blackbox/memory",
    )
    parser.add_argument(
        "--compare",
        action="store_true",
        help="H3 paired scoped Hermes archive diagnostic",
    )
    parser.add_argument("--runtime", choices=("hermes", "hermes-inline", "freehand"))
    parser.add_argument(
        "--pack",
        action="append",
        help="restrict topics or select household day, recall or multitask",
    )
    parser.add_argument("--writer", choices=("hermes", "freehand"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--use", type=Path, help="prior RSI result directory")
    parser.add_argument("--lessons", type=Path)
    a = parser.parse_args()
    if a.suite == "list":
        for name, (ids, description) in SUITES.items():
            print(
                f"{name:10} {ids:7} {description}",
                "(requires --live)" if name in LIVE_ONLY else "",
            )
        return 0
    if a.suite in LIVE_ONLY and not a.live or a.suite in LOCAL_ONLY and a.live:
        parser.error(
            "This suite requires --live" if not a.live else "Local checks only"
        )
    if a.compare and a.suite != "household":
        parser.error("--compare applies only to household")
    if a.blackbox:
        a.blackbox = a.blackbox.resolve()
        if a.suite != "household" or a.compare:
            parser.error("Use --blackbox with household alone, without --compare")
        if not (a.blackbox / "src/blackbox_memory/messages.yaml").is_file():
            parser.error("Expected the memory directory from Blackbox agent-storage")
    if (
        a.pack
        and a.suite != "topics"
        and not (
            a.suite == "household" and a.pack in (["day"], ["recall"], ["multitask"])
        )
    ):
        parser.error("Use --pack with topics or household (day, recall or multitask)")
    if a.runtime and (a.suite != "topics" or not a.live):
        parser.error("--runtime applies only to topics --live")
    if (
        a.writer
        and a.suite != "restart"
        or a.seed is not None
        and a.suite not in ("history", "restart", "household")
    ):
        parser.error(
            "--writer is for restart, --seed is for restart, history and household"
        )
    if a.lessons and a.suite != "rsi":
        parser.error("--lessons applies only to rsi")
    if a.suite == "reuse" and not a.use:
        parser.error("reuse requires --use RUN")
    if a.use:
        a.use = a.use.resolve()
        if (
            not a.live
            or a.suite not in ("topics", "rsi", "reuse")
            or not (a.use / "selection/selected.json").is_file()
        ):
            parser.error(
                "--use requires a previous selection and a live topics, rsi or reuse run"
            )
    a.seed = a.seed if a.seed is not None else 1
    a.writer = a.writer or "hermes"
    root = ROOT / "results"
    root.mkdir(exist_ok=True)
    return execute(a, Path(tempfile.mkdtemp(prefix=a.suite + "-", dir=root)))


if __name__ == "__main__":
    sys.exit(main())
