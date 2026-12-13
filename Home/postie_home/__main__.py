"""Run a synthetic visit replay or a single hosted question."""

import argparse
import asyncio
import sys

from .agent import PROVIDERS, Question, TurnError, ask, fixture
from .visits import Event, Visits


def demo():
    print("Postie  ·  synthetic visits and a fixed Pydantic AI test reply")
    policy = Visits("desk")
    events = [
        (1, 1, "arrived"),
        (2, 1, "visible"),
        (3, 1, "lost"),
        (4, 1, "visible"),
        (5, 1, "lost"),
        (15, 1, "departed"),
        (17, 2, "arrived"),
    ]
    for seq, (now, visit, kind) in enumerate(events, 1):
        line = Event(
            v=1, session="desk", seq=seq, visit=visit, event=kind
        ).model_dump_json()
        policy.receive(line.encode(), now)
        decision = policy.take_greeting(now) or "—"
        print(f"{now:>2}s  visit {visit}  {kind:10}  {decision}")
    print("Separate typed question  ·  What can I make with a sheet of paper?")
    print("TestModel  · ", asyncio.run(fixture()))
    print("Simulation only. No camera, motors, hosted calls or local model.")


def approve(preview):
    print(
        "One hosted request. The provider may retain submitted data and charge for use."
    )
    print(
        "Check the endpoint and complete JSON body. A key and HTTP metadata also go to this provider."
    )
    print(preview)
    return input("Type SEND to submit once. Return cancels.  ") == "SEND"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Offline simulation, no key needed")
    hosted = commands.add_parser("ask", help="Send one question to the chosen provider")
    hosted.add_argument(
        "--preview",
        action="store_true",
        help="Inspect the request and confirm before sending",
    )
    hosted.add_argument("--provider", choices=sorted(PROVIDERS), required=True)
    hosted.add_argument(
        "--model", required=True, help="Chat model ID enabled for your account"
    )
    args = parser.parse_args()
    if args.command == "demo":
        demo()
        return 0
    if args.preview and (not sys.stdin.isatty() or not sys.stdout.isatty()):
        parser.error("Use an interactive terminal for --preview.")
    try:
        text = input(f"Question for {args.provider} ({args.model})  ")
        question = Question(args.provider, args.model, text)
        result = asyncio.run(ask(question, approve if args.preview else None))
        print("Text reply  · ", result)
    except (ValueError, TurnError) as error:
        print("No reply  · ", error, file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print(
            "\nCancelled. Previously submitted text cannot be recalled.",
            file=sys.stderr,
        )
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
