# /// script
# requires-python = ">=3.14,<3.15"
# dependencies = [
#   "homeassistant==2026.12.2",
#   "gazetteer-matcher==1.1.0",
#   "hassil==3.13.1",
#   "home-assistant-intents==2026.12.1",
#   "pillow==13.0.0",
#   "pydantic==2.14.4",
#   "pyyaml==6.0.3",
# ]
# ///
"""Exercise configurable sources and runtime skills against temporary Core."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import yaml
from homeassistant import setup
from learn import learn, load_selected
from short_prompt import freehand, inline_task

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import assist_trial


def hermes(request):
    python = os.environ.get(
        "HERMES_PYTHON", str(Path.home() / ".hermes/hermes-agent/venv/bin/python")
    )
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [python, str(ROOT / "recall.py")],
            cwd=tmp,
            text=True,
            input=json.dumps(request),
            check=True,
            timeout=120,
        )
        return json.loads((Path(tmp) / "result.json").read_text())


def hermes_inline(request):
    return hermes({"packs": [], "history": [], "inline": inline_task(request)})


RUNTIMES = {"hermes": hermes, "hermes-inline": hermes_inline, "freehand": freehand}


class TopicTrial(assist_trial.SharedListTrial):
    async def test_topics(self):
        observations = []
        self.hass.bus.async_listen(
            "postie_observation", lambda event: observations.append(dict(event.data))
        )
        rules, history, inputs, turns = [], [], [], []
        for name in packs:
            rules.extend(yaml.safe_load((ROOT / name / "automation.yaml").read_text()))
            examples = yaml.safe_load((ROOT / name / "examples.yaml").read_text())
            history.extend(examples["history"])
            inputs.extend((name, sample) for sample in examples["inputs"])
            turns.extend((name, turn) for turn in examples["turns"])
        self.assertTrue(
            await setup.async_setup_component(
                self.hass, "automation", {"automation": rules}
            )
        )
        await self.hass.async_block_till_done()
        for name, sample in inputs:
            count = len(observations)
            if "entity" in sample:
                for state in ("off", "on"):
                    self.hass.states.async_set(
                        sample["entity"], state, {"friendly_name": sample["label"]}
                    )
                    await self.hass.async_block_till_done()
            else:
                self.hass.bus.async_fire(sample["event"], sample["data"])
                await self.hass.async_block_till_done()
            self.assertEqual(len(observations), count + 1)
            event = observations[-1]
            print("Core observation", event, flush=True)
            if not options.live:
                print(
                    "POSTIE_CASE "
                    + json.dumps(
                        {
                            "pack": name,
                            "source": event["source"],
                            "observed": event["summary"],
                            "expected": sample["expect"],
                            "passed": event["summary"] == sample["expect"],
                        }
                    ),
                    flush=True,
                )
            self.assertEqual(event["summary"], sample["expect"])
            if options.live:
                await self.check_decision(
                    name, history, {"event": event}, "defer", sample["deferred"]
                )
        self.assertEqual(await self.groceries(), [])
        if not options.live:
            print("Sources only. No model or topic selection.")
            return

        for name, case in turns:
            turn = {
                "observations": observations,
                "heard": case["heard"],
                "reply": case["reply"],
            }
            print("Heard", turn["heard"], "→", turn["reply"], flush=True)
            decision = await self.check_decision(
                name, history, turn, case["expect"], case.get("value")
            )
            expected = await self.groceries()
            if decision["action"] == "add":
                await self.hass.services.async_call(
                    "todo",
                    "add_item",
                    {"entity_id": assist_trial.LIST, "item": decision["value"]},
                    blocking=True,
                )
                expected.append(decision["value"].casefold())
            actual = await self.groceries()
            print("List readback", actual, flush=True)
            self.assertCountEqual(actual, expected)
            if options.use and (check := case.get("recheck")):
                source = next(e for e in observations if e["source"] == check["source"])
                event = {**source, "open_items": actual}
                print("Repeat with Core list", event, flush=True)
                await self.check_decision(
                    name, history, {"event": event}, check["expect"], check["value"]
                )
                self.assertCountEqual(await self.groceries(), actual)

    async def check_decision(self, name, history, turn, action, value):
        started = time.monotonic()
        result = await asyncio.to_thread(
            decide, {"packs": packs, "history": history, "turn": turn, "skills": skills}
        )
        decision = result["decision"]
        passed = (
            decision["action"] == action
            and (
                decision["value"] == value
                if value is not None
                else bool(decision["value"].strip())
            )
            and (decide is not hermes or name in result["viewed"])
        )
        print(
            "POSTIE_CASE "
            + json.dumps(
                dict(
                    pack=name,
                    runtime=options.runtime or "hermes",
                    expected=[action, value],
                    turn=turn,
                    passed=passed,
                    elapsed=round(time.monotonic() - started, 2),
                    **result,
                )
            ),
            flush=True,
        )
        self.assertTrue(
            passed, f"{name} expected {action} {value}, received {decision}"
        )
        return decision


if __name__ == "__main__":
    available = sorted(p.parent.name for p in ROOT.glob("*/automation.yaml"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run hosted inference with the chosen runtime",
    )
    parser.add_argument(
        "--runtime",
        choices=RUNTIMES,
        help="Live topic trial (default hermes)",
    )
    parser.add_argument("--pack", action="append", choices=available)
    parser.add_argument(
        "--learn",
        type=Path,
        metavar="NEW_DIRECTORY",
        help="Run one live skill improvement experiment",
    )
    parser.add_argument(
        "--lessons",
        type=Path,
        metavar="YAML",
        help="Supply a fresh pair of corrections and test cases for --learn",
    )
    parser.add_argument(
        "--use",
        type=Path,
        metavar="DIRECTORY",
        help="Use selected skills from a prior experiment",
    )
    options = parser.parse_args()
    if options.runtime and not options.live:
        parser.error("--runtime requires --live")
    decide = RUNTIMES[options.runtime or "hermes"]
    if options.learn and decide is not hermes:
        parser.error("--learn uses the Hermes skill editor. Use --use to replay edits.")
    if (options.learn or options.use) and not options.live:
        parser.error("--learn and --use require --live")
    if options.lessons and not options.learn:
        parser.error("--lessons requires --learn")
    if options.learn:
        if options.pack:
            parser.error(
                "The learning comparison uses the two tasks in the lesson file"
            )
        lessons = yaml.safe_load((options.lessons or ROOT / "lessons.yaml").read_text())
        if (
            not isinstance(lessons, dict)
            or len(lessons) != 2
            or not set(lessons) <= set(available)
        ):
            parser.error("Supply lessons for exactly two installed task packs")
        histories = {
            name: yaml.safe_load((ROOT / name / "examples.yaml").read_text())["history"]
            for name in lessons
        }
        learn(options.learn, lessons, histories, decide, options.use)
        sys.exit(0)
    packs = options.pack or available
    skills = load_selected(options.use, packs)
    unittest.main(argv=[sys.argv[0]], defaultTest="TopicTrial.test_topics")
