# Avoid an out-of-date prompt

A visitor leaves while Postie considers a grocery note. A new visitor arrives. Only a result for the current visit should lead to a prompt.

## Sub-features

- `offer-current` admits a useful result for the active turn.
- `offer-stale` rejects a result for an old session, visit or turn, and any result at an empty desk.
- `offer-repeat` prints one line when the same result arrives twice.
- `offer-departure` checks whether the Hermes adapter forwards a rapid departure.

## How to get to it (user POV)

Use the event experiment in Terminal. Choose live vision or a fixed answer. Run the gateway diagnostic separately to inspect the filter. The Pi launcher has no entry point for this experiment yet.

## Driving it with the event experiment

**Preconditions**

Use [Doctor](../SKILL.md#doctor) for Python 3.14 and the live account. The gateway diagnostic uses the Python environment of the tested Hermes 0.20.4 source installation.

- **Live results.** Run `"$v/scripts/record" event-live "$v/scripts/visit_events.py" --live`. Require two image responses and the `Hermes vision via Codex` banner.
- **Fixed results.** Run `"$v/scripts/record" event-fixture "$v/scripts/visit_events.py"`. Expect `Fixture decision`.
- **Check both runs.** Previous visit, previous session, superseded turn, no task and empty desk must each show `[]`. Current and repeated results each yield an oat milk candidate. Expect one `Hi! Want to check the shopping list?` and `repeat suppressed`. Require `OK` and exit zero.
- **Gateway filter.** Run `"$v/scripts/record" cooldown "$HOME/.hermes/hermes-agent/venv/bin/python" "$v/scripts/check_cooldown.py"`. At a simulated one-second interval, expect only the arrival by default and both transitions with a zero cooldown. This reproduces a limitation.

## Gotchas

The experiment controls delivery order and compresses the visits. It uses temporary automations and a separate replay of the final greeting decision. No WebSocket, real camera or audio plays a role. The gateway diagnostic uses a fake message receiver and changes no settings. A missing adapter or different installation path is a prerequisite gap. Recheck version changes before drawing conclusions.
