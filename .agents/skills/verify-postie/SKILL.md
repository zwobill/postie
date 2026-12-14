---
name: verify-postie
description: Verify Postie through its real entry points. Exercise variations, check service effects and negative cases, and update the feature map and evidence.
---

# Verify Postie

Read [the project goal](../../../AGENTS.md) and pick a row in the [verification map](features/README.md). Run the mapped entry points for that claim. Name omitted paths and why. Keep a bench result, a hosted result and a simulated result distinct.

Run [the shared cases](../../../docs/acceptance.md#changing-a-feature) through the claimed entry point. Inspect the target, arguments, call count and resulting service state. Exercise an altered example and a different task. For corrections, demonstrate failure against the old behavior before reporting a pass. Separate discovery, access, execution and delivery in the evidence.

## Launch

Start a new terminal in the Postie repository root. The Mac experiments are short commands. No running Home Assistant installation, broker, Pi or local model is needed. Install [uv](https://docs.astral.sh/uv/) if missing.

```sh
v=.agents/skills/verify-postie
uv sync --project Home --frozen --python 3.12
```

The Core experiments resolve their own Python 3.14 dependencies on first use. Each run uses a fresh temporary list and stubs the HTTP listener. Run one hosted trial at a time to keep timings interpretable. The image trials use the Hermes CLI and its normal session store. The [topic trial](features/topics.md) uses the installed Hermes Python environment and an isolated history.

## Doctor

Run the checks for the path you plan to drive. Repeat them after an unexpected failure.

```sh
uv --version
Home/.venv/bin/python -m unittest discover -s Home -p test_home.py -q
uv python find 3.14
hermes --version
hermes auth status openai-codex
```

The host tests must finish with `OK`. Only the Core experiments need Python 3.14. If missing, run `uv python install 3.14`. For Hermes require `openai-codex: logged in`. For [Freehand](features/topics.md#compare-runtimes) use `freehand status` instead. Check vision support for image trials. A login alone cannot establish available quota. The independent text CLI needs its own API key. Run the [desk checks](features/greeting.md) before using the camera.

## Drive

```sh
"$v/scripts/record" visit-replay uv run --directory Home --frozen python -m postie_home demo
"$v/scripts/record" list-live uv run --no-project --python 3.14 Home/assist_trial.py --live
"$v/scripts/record" event-live "$v/scripts/visit_events.py" --live
```

Expect two replayed greetings, one verified open list item after both notes, and one printed offer in the event experiment. The two `--live` commands each submit two generated images. Removing `--live` selects fixed decisions. Never label the latter a model test.

## Evidence

For noninteractive commands, prefix the command with `"$v/scripts/record"` and a short feature ID. It writes `command` with the Git revision and working tree status, `stdout`, `stderr` and `exit` in a unique folder under `$XDG_STATE_HOME/postie/verification` or `~/.local/state/postie/verification`. Record the provider, configured model, version, input, timing and which steps used simulated data beside the transcript. Keep keys out of arguments. Drive interactive terminals directly and save only the observed actions and outcomes.

Check the actual list readback, the exact speech decisions and the exit status. For the event experiment, distinguish a candidate event from speech. For a failed run, preserve the failure before retrying. Report the unmet prerequisite if an entry point cannot run.

## Cleanup

The short commands exit by themselves. Stop an interactive launcher you started with Control-C. Check for session closure and camera release on a physical run. Leave other services, saved evidence, Hermes history and account settings alone. Verify the recorded folder still contains all four files and `exit` contains `0` for a passing run.

## Helpers

- [record](scripts/record) captures a noninteractive command and returns its exit code. It buffers the display until exit.
- [visit_events.py](scripts/visit_events.py) exercises the proposed automations in temporary Core. It reuses the existing trial's dependencies and setup. Run it as shown above.
- [check_cooldown.py](scripts/check_cooldown.py) tests the installed gateway filter with a fake clock and message receiver. Run `"$v/scripts/record" cooldown "$HOME/.hermes/hermes-agent/venv/bin/python" "$v/scripts/check_cooldown.py"` for the tested Hermes installation. This uses a version-specific adapter entry point.

When a user path changes, update its recipe, index and [acceptance evidence](../../../docs/acceptance.md) together. Use spstack's `maintain-verification-skill` for a full map review.
