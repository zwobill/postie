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
import unittest
from pathlib import Path

import yaml
from homeassistant import setup

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import assist_trial


def decide(request):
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

    async def check_decision(self, name, history, turn, action, value):
        result = await asyncio.to_thread(
            decide, {"packs": packs, "history": history, "turn": turn}
        )
        decision = result["decision"]
        print("Proposed", decision, flush=True)
        self.assertIn(name, result["viewed"])
        self.assertEqual(decision["action"], action)
        self.assertTrue(decision["value"].strip())
        if value is not None:
            self.assertEqual(decision["value"], value)
        return decision


if __name__ == "__main__":
    available = sorted(p.parent.name for p in ROOT.glob("*/automation.yaml"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="Use the installed Hermes and Codex login"
    )
    parser.add_argument("--pack", action="append", choices=available)
    options = parser.parse_args()
    packs = options.pack or available
    unittest.main(argv=[sys.argv[0]], defaultTest="TopicTrial.test_topics")
