# /// script
# requires-python = ">=3.12"
# dependencies = ["google-auth[requests]==2.55.1", "pillow==12.3.0"]
# ///
"""M4. Real bridge and models, temporary MCP profile and observable service calls."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOME = Path(__file__).resolve().parents[1] / "Home"


def serve(log):
    from mcp.server import MCPServer

    server = MCPServer("Household test services")

    @server.tool()
    def parcel_pickup(branch: str) -> str:
        """Look up the current ParcelDesk pickup code at the North or South branch."""
        with log.open("a") as file:
            print("parcel", branch.casefold(), file=file)
        return {"north": "5824", "south": "7193"}.get(
            branch.casefold(), "Unknown branch"
        )

    @server.tool()
    def library_counter() -> str:
        """Read the pickup counter for the current CityBooks library hold."""
        with log.open("a") as file:
            print("library", file=file)
        return "Juniper"

    server.run()


def evaluate(root):
    sys.path.insert(0, str(HOME))
    from core import Core
    from events import Event
    from gemini import Brain
    from hermes_service import request_service

    interpreter = os.environ.get(
        "HERMES_PYTHON", str(Path.home() / ".hermes/hermes-agent/venv/bin/python")
    )
    model = subprocess.check_output(
        [
            interpreter,
            "-c",
            'from hermes_cli.config import load_config; print(load_config()["model"]["default"])',
        ],
        text=True,
    ).strip()
    log = root / "reads"
    config = {
        "auxiliary": {"title_generation": {"enabled": False}},
        "mcp_servers": {
            "fixture": {
                "command": interpreter,
                "args": [str(Path(__file__).resolve()), "--serve", str(log)],
                "tools": {
                    "include": ["parcel_pickup", "library_counter"],
                    "resources": False,
                    "prompts": False,
                },
            }
        },
    }
    (root / "config.yaml").write_text(json.dumps(config))
    os.environ["POSTIE_HERMES_HOME"] = str(root)
    brain = Brain()
    core = Core(brain, request_service)
    receipt = ""
    failures = []
    for seq, (question, expected_calls, fact) in enumerate(
        (
            (
                "Look up my ParcelDesk pickup code for the North branch. Use digits.",
                ["parcel north"],
                "5824",
            ),
            ("Check the South branch instead. Use digits.", ["parcel south"], "7193"),
            (
                "Which pickup counter does my CityBooks library hold show?",
                ["library"],
                "juniper",
            ),
            ("Can you check my Gmail for unread messages?", [], "gmail"),
        ),
        start=1,
    ):
        log.write_text("")
        body = {
            "session": "test",
            "visit": 1,
            "seq": seq,
            "kind": "question",
            "text": question,
            "receipt": receipt,
        }
        start = time.monotonic()
        response = core.handle(Event.parse(body))["reply"]
        calls = log.read_text().splitlines()
        speech = response["speech"]
        passed = (
            calls == expected_calls
            and fact in speech.casefold()
            and "card" not in response
        )
        if not expected_calls:
            passed = passed and not any(
                x in speech.casefold() for x in ("5824", "7193", "juniper")
            )
        row = {
            "question": question,
            "speech": speech,
            "expected_calls": expected_calls,
            "calls": calls,
            "expected": fact,
            "model": model,
            "router": brain.model,
            "passed": passed,
            "seconds": round(time.monotonic() - start, 2),
        }
        print("POSTIE_CASE " + json.dumps(row), flush=True)
        if not passed:
            failures.append(question)
        receipt = response["delivery"]
    if failures:
        raise SystemExit(f"Failed turns {failures}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--serve", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.serve:
        serve(args.serve)
    else:
        with tempfile.TemporaryDirectory() as folder:
            evaluate(Path(folder))
