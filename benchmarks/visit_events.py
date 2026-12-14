#!/usr/bin/env -S uv run --no-project --script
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
"""Test proposed HA automations in a temporary Core. No speaker or Pi."""

import asyncio
import json
import sys
import unittest

import assist_trial
from homeassistant import setup
from postie_home.visits import Event, Visits

LIVE = "--live" in sys.argv
DESK = "binary_sensor.postie_desk"
NOTE = "We just ran out of\nmilk made from oats.\nPlease get more!"
AUTOMATIONS = [
    {
        "alias": "Request an observation on arrival",
        "triggers": [
            {"trigger": "state", "entity_id": DESK, "from": "off", "to": "on"}
        ],
        "actions": [
            {
                "event": "postie_request",
                "event_data": {
                    field: "{{ trigger.to_state.attributes." + field + " }}"
                    for field in ("session", "visit", "turn")
                },
            }
        ],
    },
    {
        "alias": "Offer a useful result only for the current turn",
        "triggers": [{"trigger": "event", "event_type": "postie_result"}],
        "conditions": [
            {"condition": "state", "entity_id": DESK, "state": "on"},
            {
                "condition": "template",
                "value_template": """
                {% set r = trigger.event.data %}
                {% set now = states.binary_sensor.postie_desk.attributes %}
                {{ r.session == now.session and r.visit == now.visit
                   and r.turn == now.turn and r.action == 'add' }}
            """,
            },
        ],
        "actions": [
            {
                "event": "postie_offer",
                "event_data": {
                    field: "{{ trigger.event.data." + field + " }}"
                    for field in ("session", "visit", "turn", "item")
                },
            }
        ],
    },
]


class VisitEvents(assist_trial.SharedListTrial):
    async def test_late_response(self):
        hass = self.hass
        requested, offers = [], []
        hass.bus.async_listen(
            "postie_request", lambda e: requested.append(dict(e.data))
        )
        hass.bus.async_listen("postie_offer", lambda e: offers.append(dict(e.data)))
        hass.states.async_set(DESK, "off")
        self.assertTrue(
            await setup.async_setup_component(
                hass, "automation", {"automation": AUTOMATIONS}
            )
        )
        await hass.async_block_till_done()

        async def presence(state, visit):
            hass.states.async_set(
                DESK, state, {"session": "desk", "visit": visit, "turn": 1}
            )
            await hass.async_block_till_done()

        async def result(label, key, decision, expected):
            offers.clear()
            hass.bus.async_fire("postie_result", {**key, **decision})
            await hass.async_block_till_done()
            print(label, "→", offers)
            wanted = [{**key, "item": item} for item in expected]
            print(
                "POSTIE_CASE "
                + json.dumps(
                    dict(
                        case=label,
                        offers=offers,
                        expected=wanted,
                        passed=offers == wanted,
                        **({"model": assist_trial.MODEL} if LIVE else {}),
                    )
                ),
                flush=True,
            )
            self.assertEqual(offers, wanted)

        async def read():
            if LIVE:
                return await asyncio.to_thread(assist_trial.read_note, NOTE)
            return {"action": "add", "item": "oat milk"}

        print("Hermes vision via Codex" if LIVE else "Fixture decision")
        await presence("on", 1)
        self.assertEqual(requested, [{"session": "desk", "visit": 1, "turn": 1}])
        pending = asyncio.create_task(read())
        await asyncio.sleep(0)
        await presence("off", 1)
        await presence("on", 2)
        self.assertEqual(len(requested), 2)
        old, current = requested
        self.assertEqual(current, {"session": "desk", "visit": 2, "turn": 1})
        first = await pending
        self.assertEqual(first, {"action": "add", "item": "oat milk"})
        await result("Previous visit", old, first, [])
        await result("Previous session", {**current, "session": "replaced"}, first, [])
        await result("Superseded turn", {**current, "turn": 0}, first, [])
        await result("No task", current, {"action": "skip", "item": ""}, [])

        second = await read()
        await result("Current visit", current, second, ["oat milk"])
        visits = Visits("desk")
        event = Event(v=1, session="desk", seq=1, visit=2, event="arrived")
        self.assertTrue(visits.receive(event.model_dump_json().encode(), now=0))
        line = assist_trial.visit_line(visits, 1, bool(offers))
        self.assertEqual(line, assist_trial.PROMPT)
        print("Host replay →", line)
        await result("Repeated result", current, second, ["oat milk"])
        self.assertIsNone(assist_trial.visit_line(visits, 1, bool(offers)))
        print("Host replay → repeat suppressed")
        await presence("off", 2)
        await result("Empty desk", current, second, [])


if __name__ == "__main__":
    if LIVE:
        sys.argv.remove("--live")
    unittest.main(defaultTest="VisitEvents.test_late_response")
