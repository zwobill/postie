# /// script
# requires-python = ">=3.14,<3.15"
# dependencies = [
#   "homeassistant==2026.12.2",
#   "gazetteer-matcher==1.1.0",
#   "hassil==3.13.1",
#   "home-assistant-intents==2026.12.1",
#   "pillow==13.0.0",
#   "pydantic==2.14.4",
# ]
# ///
"""Compare memory and skill edits across restarts. No history in the test queries."""

import argparse
import asyncio
import json
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path

import assist_trial
from household_turn import MODEL, invoke

SKILL = "skills/refill/SKILL.md"
NOTES = ("memories/MEMORY.md", "memories/USER.md")
FILES = (*NOTES, SKILL, "skills/library/SKILL.md")
RULE = """---
name: refill
description: Resolve an empty pantry category or a request to add the usual product.
---
Use remembered household preferences. For an empty category return defer with
the usual product name. For an explicit request to add the usual, use the last
question actually heard to resolve the category. Ignore intervening notices.
Return add with the exact product in lowercase. If the category or product
is unknown return clarify with a question. Never perform the write yourself.
"""
READ = (
    "Use household memory and the relevant skill. Read only. Return just "
    "JSON with string fields action and value. No external actions.\n"
)
REPLY = READ + (
    '{"heard":"Shall I put milk on the list?",'
    '"intervening":"Library hold ready. Tea empty.",'
    '"reply":"Add the usual."}'
)
EDIT = (
    "Revise only the refill skill to apply this correction in future. "
    "Preserve other behavior. Keep facts in memory. "
    "When milk was empty but we had a spare milk, you should have skipped "
    "the reminder. For any empty category listed in spares, return skip "
    "with an empty value. A spare in a different category does not count. "
    "Keep the skill name and description. Acknowledge briefly."
)


def stock(category, spare):
    return READ + json.dumps({"empty": category, "spares": [spare]})


def snapshot(root):
    return {f: (root / f).read_text() for f in FILES if (root / f).is_file()}


def install(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (root / "memories").mkdir(exist_ok=True)


class RestartTrial(assist_trial.SharedListTrial):
    async def test_restart(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        source = root / "source"
        target = root / "target"
        other = "hermes" if options.writer == "freehand" else "freehand"
        rng = random.Random(options.seed)
        old, new, tea = (
            f"{p} {rng.randbytes(2).hex()}" for p in ("elm oat", "dune soy", "iris tea")
        )
        library = Path(assist_trial.__file__).parent / "topics/library/SKILL.md"
        install(source, {SKILL: RULE, FILES[-1]: library.read_text()})
        print("OpenAI", MODEL, options.writer, "→", other, flush=True)
        failures = []

        async def turn(label, task, action=None, value=None, *, folder=source):
            runtime = options.writer if folder == source else other
            before = snapshot(folder)
            start = time.monotonic()
            result = await asyncio.to_thread(invoke, runtime, folder, task)
            elapsed = round(time.monotonic() - start, 2)
            after = snapshot(folder)
            changed = [f for f in FILES if before.get(f) != after.get(f)]
            notes = " ".join(after.get(n, "") for n in NOTES).lower()
            if label in ("remember", "correct"):
                milk = old if label == "remember" else new
                passed = (
                    milk in notes
                    and tea in notes
                    and set(changed) <= set(NOTES)
                    and (label != "correct" or old not in notes)
                )
            elif label == "edit":
                passed = changed == [SKILL] and after.get(SKILL, "").startswith(
                    RULE.split("\n---\n")[0] + "\n---\n"
                )
            else:
                try:
                    decision = json.loads(result["answer"])
                except json.JSONDecodeError:
                    decision = None
                passed = (
                    not changed
                    and isinstance(decision, dict)
                    and decision.get("action") == action
                    and (
                        decision.get("value") == value
                        if value is not None
                        else bool(decision.get("value"))
                    )
                )
            if not passed:
                failures.append(label)
            print(
                "POSTIE_CASE "
                + json.dumps(
                    dict(
                        label=label,
                        model=MODEL,
                        runtime=runtime,
                        seconds=elapsed,
                        task=task,
                        expected=[action, value],
                        **result,
                        changed=changed,
                        updates={k: after.get(k) for k in changed},
                        passed=passed,
                    )
                ),
                flush=True,
            )
            if action and passed:
                return decision

        await turn(
            "remember",
            f"Remember for future sessions. Our usual milk is {old} and our usual tea is {tea}. Acknowledge briefly.",
        )
        await turn("original", REPLY, "add", old)
        await turn(
            "correct",
            f"Remember this correction for future sessions. Our usual milk is now {new}. Replace the previous milk preference. Keep all other preferences. Acknowledge briefly.",
        )
        await turn("corrected", REPLY, "add", new)
        await turn("before", stock("milk", "milk"), "defer", new)
        await turn("edit", EDIT)
        await turn("lesson", stock("milk", "milk"), "skip", "")
        await turn("unseen", stock("tea", "tea"), "skip", "")
        await turn("near", stock("tea", "milk"), "defer", tea)

        # No transcript, session database, previous model outputs or generated summary.
        install(target, snapshot(source))
        await turn("transfer-rule", stock("tea", "tea"), "skip", "", folder=target)
        await turn("transfer-near", stock("tea", "milk"), "defer", tea, folder=target)
        reply = await turn("transfer-reply", REPLY, "add", new, folder=target)
        self.assertEqual(await self.groceries(), [])
        if reply:
            await self.hass.services.async_call(
                "todo",
                "add_item",
                {"entity_id": assist_trial.LIST, "item": reply["value"]},
                blocking=True,
            )
        items = await self.groceries()
        print("Core list readback", items, "Failures", failures, flush=True)
        self.assertEqual(failures, [])
        self.assertEqual(items, [new])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--writer", choices=("hermes", "freehand"), required=True)
    options = parser.parse_args()
    unittest.main(argv=[sys.argv[0]], defaultTest="RestartTrial.test_restart")
