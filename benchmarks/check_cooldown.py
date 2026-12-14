#!/usr/bin/env python3
"""Replay one arrival and departure against the installed Hermes 0.20.4 adapter."""

import asyncio
from unittest.mock import AsyncMock, patch

from gateway.config import PlatformConfig
from plugins.platforms.homeassistant.adapter import HomeAssistantAdapter

DESK = "binary_sensor.postie_desk"


async def replay(**options):
    config = PlatformConfig(
        enabled=True, token="fixture", extra={"watch_entities": [DESK], **options}
    )
    adapter = HomeAssistantAdapter(config)
    adapter.handle_message = AsyncMock()
    for at, before, after in [(1000, "off", "on"), (1001, "on", "off")]:
        change = {
            "entity_id": DESK,
            "old_state": {"state": before},
            "new_state": {
                "state": after,
                "attributes": {"friendly_name": "Postie desk"},
            },
        }
        with patch(
            "plugins.platforms.homeassistant.adapter.time.time", return_value=at
        ):
            await adapter._handle_ha_event({"data": change})
    return [call.args[0].text for call in adapter.handle_message.await_args_list]


async def main():
    original = await replay()
    unfiltered = await replay(cooldown_seconds=0)
    print("Default cooldown", original)
    print("Zero cooldown", unfiltered)
    if (
        len(unfiltered) != 2
        or "triggered" not in unfiltered[0]
        or "cleared" not in unfiltered[1]
    ):
        raise SystemExit("Expected an arrival and departure with cooldown disabled")
    if original != unfiltered[:1]:
        raise SystemExit(
            "Default behavior changed. Recheck the installed version and update the finding."
        )


if __name__ == "__main__":
    asyncio.run(main())
