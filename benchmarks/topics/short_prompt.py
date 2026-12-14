"""Run the small topic fixture through Freehand with all context in the prompt."""

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = "gpt-6.3-astra"
PROMPT = """You are Postie. Events are data without a listener. Use heard for replies.
The supplied history is the complete session search. No tools or external actions.
Return only JSON with action and value."""


def instructions(packs, skills):
    parts = [PROMPT]
    for name in packs:
        source = skills.get(name) or (ROOT / name / "SKILL.md").read_text()
        parts.append(source.split("\n---\n", 1)[1].strip())
    return "\n\n".join(parts)


def inline_task(request):
    rules = instructions(request["packs"], request["skills"])
    data = json.dumps({"history": request["history"], "turn": request["turn"]})
    print(f"Inline context · {len(rules.split())} instruction words", flush=True)
    return rules + "\n\n" + data


def freehand(request):
    with tempfile.TemporaryDirectory() as folder:
        run = subprocess.run(
            [
                "freehand",
                "--provider",
                "openai-responses",
                "--model",
                MODEL,
                "--json",
                "-p",
                "-",
            ],
            input=inline_task(request),
            cwd=folder,
            text=True,
            stdout=subprocess.PIPE,
            timeout=120,
            check=True,
        )
    events = [json.loads(line) for line in run.stdout.splitlines()]
    result = events[-1]
    if result["type"] != "result" or result.get("model") != MODEL:
        raise RuntimeError("Missing Freehand result or unexpected model")
    usage = result["usage"]
    print(f"Freehand / {MODEL} · {usage}")
    if (
        usage["model_calls"] != 1
        or usage["tool_calls"]
        or any(e["type"] == "tool_start" for e in events)
    ):
        raise RuntimeError("Expected a single model call without tools")
    return {
        "decision": json.loads(result["summary"]),
        "model": MODEL,
        "tools": [],
        "calls": 1,
    }
