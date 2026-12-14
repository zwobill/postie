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
"""Use --live for Hermes vision with Codex. Home Assistant state is temporary."""

import asyncio
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from homeassistant import bootstrap, config_entries, core, core_config, loader, setup
from homeassistant.components import conversation, http
from household_turn import MODEL
from PIL import Image, ImageDraw, ImageFont
from postie_home.visits import Visits

LIVE = False
LIST = "todo.shopping_list"
ARRIVAL = b'{"v":1,"session":"desk","seq":1,"visit":1,"event":"arrived"}'
PROMPT = "Hi! Want to check the shopping list?"
VISION_REQUEST = (
    "Read the attached household note. If someone asks to restock "
    "a grocery, return action add and the common grocery name in English, "
    "lowercase, without a quantity. Otherwise return skip and an empty "
    "item. Output only a JSON object with keys action and item, no "
    "markdown. Use only the image. Do not run tools."
)


def read_note(note: str) -> dict:
    """Render the test card locally. Only the image contains the grocery clue."""
    with tempfile.TemporaryDirectory() as folder:
        card = Image.new("RGB", (840, 350), "#fff5cb")
        ImageDraw.Draw(card).multiline_text(
            (46, 45),
            note,
            font=ImageFont.load_default(size=58),
            fill="#223149",
            spacing=22,
        )
        path = Path(folder).resolve() / "note.png"
        card.save(path)
        started = time.monotonic()
        result = subprocess.run(
            [
                "hermes",
                "chat",
                "--provider",
                "openai-codex",
                "--safe-mode",
                "--model",
                MODEL,
                "--source",
                "tool",
                "--toolsets",
                "todo",
                "--max-turns",
                "2",
                "-Q",
                "--image",
                str(path),
                "-q",
                VISION_REQUEST,
            ],
            cwd=folder,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=90,
            check=True,
        )
        print(
            f"Hermes / OpenAI · {time.monotonic() - started:.2f}s · {result.stdout.strip()}"
        )
        return json.loads(result.stdout)


def visit_line(visit: Visits, now: float, offer: bool) -> str | None:
    """Offer to check a pending list at most once on an eligible visit."""
    greeting = visit.take_greeting(now)
    return PROMPT if greeting and offer else greeting


class SharedListTrial(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # Pin Core internals to this test. Never start a listener or discover a LAN.
        for method in ("async_bind", "start", "stop"):
            self.enterContext(patch.object(http.HomeAssistantHTTP, method))
        self.enterContext(
            patch.object(http, "async_get_source_ip", return_value="127.0.0.1")
        )
        directory = self.enterContext(tempfile.TemporaryDirectory())
        hass = self.hass = core.HomeAssistant(directory)
        self.addAsyncCleanup(hass.async_stop, force=True)
        hass.config.skip_pip = True
        loader.async_setup(hass)
        config = {}
        hass.config_entries = config_entries.ConfigEntries(hass, config)
        await loader.async_get_custom_components(hass)
        self.assertTrue(await bootstrap.async_load_base_functionality(hass))
        await core_config.async_process_ha_core_config(
            hass,
            {
                "language": "en",
                "country": "US",
                "time_zone": "UTC",
                "latitude": 0,
                "longitude": 0,
                "elevation": 0,
            },
        )
        for domain in (
            "homeassistant",
            "persistent_notification",
            "websocket_api",
            "conversation",
        ):
            self.assertTrue(
                await setup.async_setup_component(hass, domain, config), domain
            )
        await hass.config_entries.flow.async_init(
            "shopping_list", context={"source": config_entries.SOURCE_USER}, data={}
        )
        await hass.async_start()
        await hass.async_block_till_done()

    async def assist(self, sentence):
        result = await self.hass.services.async_call(
            "conversation",
            "process",
            {
                "text": sentence,
                "language": "en",
                "agent_id": conversation.HOME_ASSISTANT_AGENT,
            },
            blocking=True,
            return_response=True,
        )
        await self.hass.async_block_till_done()
        self.assertEqual(result["response"]["response_type"], "action_done")
        print(sentence, "→ action_done")

    async def groceries(self):
        response = await self.hass.services.async_call(
            "todo",
            "get_items",
            {"entity_id": LIST, "status": ["needs_action"]},
            blocking=True,
            return_response=True,
        )
        return [item["summary"].casefold() for item in response[LIST]["items"]]

    async def test_shared_list(self):
        print("Live Hermes vision" if LIVE else "Fixture decisions · no model")
        for note, expected in [
            (
                "We just ran out of\nmilk made from oats.\nPlease get more!",
                {"action": "add", "item": "oat milk"},
            ),
            (
                "Already bought the\nmilk made from oats.\nNo more needed.",
                {"action": "skip", "item": ""},
            ),
        ]:
            decision = await asyncio.to_thread(read_note, note) if LIVE else expected
            print(
                "POSTIE_CASE "
                + json.dumps(
                    dict(
                        note=note,
                        expected=expected,
                        decision=decision,
                        passed=decision == expected,
                        **({"model": MODEL} if LIVE else {}),
                    )
                ),
                flush=True,
            )
            self.assertEqual(decision, expected)
            if decision["action"] == "add":
                await self.assist(f"Add {decision['item']} to my shopping list")
            pending = await self.groceries()
            self.assertEqual(pending, ["oat milk"])
            print("Pending after", decision["action"], "→", pending)

        # A new visit happens after the list has been prepared.
        offer = bool(await self.groceries())
        self.assertTrue(offer)
        for muted, now, expected in [
            (False, 1, PROMPT),
            (True, 1, None),
            (False, 2, None),
        ]:
            visit = Visits("desk")
            self.assertTrue(visit.receive(ARRIVAL, 0))
            visit.mute(muted)
            line = visit_line(visit, now, offer)
            self.assertEqual(line, expected)
            self.assertIsNone(visit_line(visit, now, offer))
            print(f"Visit at {now}s, muted={muted} → {line or 'silence'}")

        await self.assist("Check off oat milk on my shopping list")
        self.assertEqual(await self.groceries(), [])
        self.assertTrue(self.hass.states.is_state(LIST, "0"))


if __name__ == "__main__":
    if "--live" in sys.argv:
        LIVE = True
        sys.argv.remove("--live")
    unittest.main()
