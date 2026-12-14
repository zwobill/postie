"""One fresh assistant process per interaction. Called only from restart_trial.py."""

import json
import os
import subprocess
import sys
from pathlib import Path

MODEL = "gpt-6.3-astra"


def hermes_worker(archive):
    from hermes_cli.runtime_provider import resolve_runtime_provider

    runtime = resolve_runtime_provider(requested="openai-codex", target_model=MODEL)
    root = Path.cwd()
    os.environ["HERMES_HOME"] = str(root)
    from hermes_constants import get_hermes_home
    from run_agent import AIAgent
    from tools.memory_tool import get_memory_dir

    if get_hermes_home() != root or get_memory_dir() != root / "memories":
        raise RuntimeError("Unexpected Hermes profile")
    db = None
    if archive:
        from hermes_state import SessionDB

        db = SessionDB(root / "trial.db")
        records = (root / "archive.txt").read_text().splitlines()
        for offset in range(0, len(records), 10):
            key = f"house-{offset}"
            db.create_session(key, "cli")
            db.append_messages_batch(
                key,
                [
                    {"role": "user", "content": text}
                    for text in records[offset : offset + 10]
                ],
            )
            db.end_session(key, "done")
    agent = AIAgent(
        **{k: runtime[k] for k in ("base_url", "api_key", "provider", "api_mode")},
        model=MODEL,
        session_db=db,
        enabled_toolsets=["session_search"] if archive else ["memory", "skills"],
        skip_context_files=True,
        skip_background_review=True,
        quiet_mode=True,
        max_iterations=7,
    )
    try:
        turn = agent.run_conversation(sys.stdin.read())
    finally:
        agent.close()
        if db:
            db.close()
    if not turn["completed"]:
        raise RuntimeError("Hermes turn incomplete")
    result = {
        "calls": turn["api_calls"],
        "tools": [m["name"] for m in turn["messages"] if m["role"] == "tool"],
        "answer": turn["final_response"],
    }
    print(json.dumps(result))


def invoke(runtime, root, task, *, archive=False):
    if runtime == "hermes":
        python = os.getenv(
            "HERMES_PYTHON", str(Path.home() / ".hermes/hermes-agent/venv/bin/python")
        )
        cmd = [
            python,
            str(Path(__file__).resolve()),
            "--archive" if archive else "--household",
        ]
        hint = "Use your memory and skills tools. Keep household facts in memory."
        if archive:
            hint = "Use session_search to search past household messages."
    else:
        cmd = [
            "freehand",
            "--provider",
            "openai-responses",
            "--model",
            MODEL,
            "--json",
            "-p",
            "-",
        ]
        hint = (
            "Use only local files in this directory via shell. Household facts "
            "live in memories/MEMORY.md or memories/USER.md. Skills are "
            "skills/*/SKILL.md. Create missing notes when asked to remember."
        )
        if archive:
            hint = "Use shell to search past household messages in archive.txt. Read only this file."
    prompt = "You are Postie in a fresh session. " + hint + "\n" + task
    run = subprocess.run(
        cmd,
        input=prompt,
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        check=True,
        timeout=120,
    )
    lines = run.stdout.splitlines()
    last = json.loads(lines[-1])
    if runtime == "hermes":
        return last
    if last["type"] != "result" or last["model"] != MODEL:
        raise RuntimeError("Unexpected Freehand result")
    events = [json.loads(line) for line in lines]
    return {
        "calls": last["usage"]["model_calls"],
        "tools": [e["name"] for e in events if e["type"] == "tool_start"],
        "answer": last["summary"],
    }


if __name__ == "__main__":
    if sys.argv[1:] not in (["--archive"], ["--household"]):
        sys.exit("Use restart_trial.py or history_trial.py.")
    hermes_worker(sys.argv[1] == "--archive")
