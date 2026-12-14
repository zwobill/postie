# Postie Home · live assistant trial

[Feature map](../docs/feature-map.md) · [Event design](../docs/system-design.md#event-driven-design-review) · [Verification recipes](../.agents/skills/verify-postie/features/README.md)

## Connect the iPhone or Mac

Use [Google ADC](../iOS/README.md#set-up-google-cloud-on-the-mac) for the live Mac and iPhone clients. Gemini 4 Hydrogen handles dialogue and Gemini 3.8 Flash TTS generates speech. The Mac app starts the bridge automatically. [Start Postie Home](Start%20Postie%20Home.command) launches the Mac bridge for a phone. The separate list experiment below exercises household actions.

## Service requests

[The bridge](phone_bridge.py) sends the original request and delivered dialogue to [Hermes](hermes_service.py) for clarification, setup or a configured read. Normal Gemini turns work independently. Use Hermes 0.20.4 with an OpenAI Codex login. Set `HERMES_PYTHON` to override `~/.hermes/hermes-agent/venv/bin/python`.

Without a dedicated profile the worker can consult installed procedures in a temporary profile. For connected reads use the Hermes profile named `postie` or point `POSTIE_HERMES_HOME` at a profile directory containing `config.yaml`. Install skills and configure [MCP servers](https://hermesagent.com/docs/user-guide/features/mcp) in that profile. Authorize each service there. Under each server set `tools.include` to the exact read operations to expose. Use read-only credentials and inspect those tools. An include list identifies operations and cannot enforce their semantics. Leave write tools out. A configured server can start at discovery time.

Each service turn resolves the current tools again. After setup repeat the request. Automatic account linking and resumption remain open. A successful tool call is required for a read result. The model still has to select the correct account and interpret the data. Follow the [service recipe](../.agents/skills/verify-postie/features/phone.md#daily-tasks).

## Run the vision and shopping list test

Use a Mac with [uv](https://docs.astral.sh/uv/), the [Hermes CLI](https://github.com/NousResearch/hermes-agent) and a Codex account. Select **OpenAI → ChatGPT or Codex Subscription** in `hermes model` if needed. Use a vision-capable model. The tested configuration used Hermes 0.20.4, `openai-codex` and `gpt-6.3-astra`. Account configuration stays on the computer.

From the repository root run

```sh
uv run --no-project --python 3.14 Home/assist_trial.py --live
```

The first run downloads Python dependencies in an isolated environment. The [trial](assist_trial.py) sends two generated PNG notes to OpenAI via Hermes using the configured account. This consumes hosted usage. It starts selected Home Assistant Core components in process with a temporary list and a stubbed HTTP listener. It needs no Pi, installed Home Assistant service, local model or access to an existing household list.

1. The first note asks for more milk made from oats. Hermes should infer **oat milk**. The trial passes that item to the built-in Assist shopping list command and checks the item through `todo.get_items`.
2. The second note says no more is needed. The model should skip the add. The list must still have exactly one open item.
3. A fresh simulated visit gets “Hi! Want to check the shopping list?” once. Mute and expiry each produce silence. A check-off command leaves zero open items.

Look for two elapsed times and `OK`. The terminal prints speech decisions. No real camera, microphone, motor or speaker is used. The trial deletes the temporary list when finished. Hermes manages its own normal session history. See [the observed results and limitations](../docs/system-design.md).

Omit `--live` to test the same list and visit logic with fixed decisions. This exercises real Home Assistant actions without cloud inference.

## Check a delayed response

The shopping test starts the visit after the images have been processed. To test a result that returns during a different visit, run the [event experiment](../.agents/skills/verify-postie/features/late-reply.md) from the repository root.

```sh
.agents/skills/verify-postie/scripts/visit_events.py --live
```

This sends two more note images through Hermes. Omit `--live` for fixed answers. Expect no offer for a stale session, visit, turn or empty desk. A matching result and its duplicate produce two candidates. The greeting replay prints the prompt once. The test uses temporary Home Assistant automations and simulated presence. No installed automation, Pi, WebSocket gateway or physical speaker is involved.

## Try two topics and a new skill

Read the [Home agent design](../docs/home-agent.md) and [measured results](../docs/system-design.md#finding-a-topic-without-a-chat-window). Run from the repository root. The first command exercises only local automation rules. The next two use four and six hosted agent turns respectively, each potentially making multiple model calls.

```sh
uv run --no-project --python 3.14 Home/topic_trial/run.py
uv run --no-project --python 3.14 Home/topic_trial/run.py --pack restock --live
uv run --no-project --python 3.14 Home/topic_trial/run.py --pack restock --pack library --live
```

The default live route uses the installed Hermes Python environment at `~/.hermes/hermes-agent/venv/bin/python`. Set `HERMES_PYTHON` to the absolute interpreter path if different. The [helper](topic_trial/recall.py) uses Hermes 0.20.4 internals, the active OpenAI Codex login and the configured default model. It creates a temporary profile and history for each decision. Only synthetic examples enter the trial. No mailbox, camera, speaker or existing shopping list is connected.

Check the catalog, skill reads, session searches and list readback. With the library enabled, expect separate deferred findings for milk, tea and a pickup. Expect a clarification with no list change, then one verified addition and a separate pickup answer.

To add an example using the existing operations, follow the [library folder](topic_trial/library/). Put an `automation.yaml`, a runtime `SKILL.md` and `examples.yaml` in a sibling folder. The runner discovers folders when started. Select one with `--pack` or omit the option to load all. The examples supply simulated inputs and expected results. The model sees the observations, the current exchange and the skills. It retrieves prior messages through search. Expected results stay in the test runner.

### Compare runtimes

Run the same two topics with different ways of supplying context. The default `hermes` exercises skill discovery and session search. Both `hermes-inline` and `freehand` get the same short task text, skill bodies and four example facts up front. Each requires one model call per decision and no tool calls. Only the chosen runtime is needed.

```sh
uv run --no-project --python 3.14 Home/topic_trial/run.py --live --runtime freehand --pack restock --pack library
```

Use the [comparison recipe](../.agents/skills/verify-postie/features/topics.md#compare-runtimes) for all three runs. Freehand 0.1.2 uses its own ChatGPT sign-in with `openai-responses` and `gpt-6.3-astra`. It starts a fresh session in an empty working directory and can retain its normal session logs. The short text is the Postie task sent to each runtime. Each adds its own system instructions. No separate API key was needed here.

After a learning trial, append `--use "$run/first"` to replay the selected procedures with either runtime. Creating new revisions with `--learn` still requires the full Hermes path. See [what the comparison establishes](../docs/system-design.md#how-replaceable-is-hermes).

## Try recursive skill improvement

The [learning experiment](../docs/home-agent.md#recursive-skill-improvement) uses the same Hermes environment and Codex login as the topic trial. Run from the repository root. The first command that calls Hermes uses up to 24 hosted agent turns for the bundled lessons. Each turn can make several model requests. The second uses seven turns with temporary Home Assistant Core.

```sh
base="${XDG_STATE_HOME:-$HOME/.local/state}/postie/learning"
mkdir -p "$base"
run=$(mktemp -d "$base/trial.XXXXXXXX")
uv run --no-project --python 3.14 Home/topic_trial/run.py --live --learn "$run/first"
uv run --no-project --python 3.14 Home/topic_trial/run.py --live --use "$run/first" --pack restock --pack library
```

Read `report.json` in `$run/first`. Each array starts with the teaching case, followed by the unseen cases in [lesson order](topic_trial/lessons.yaml). `baseline` is the initial skill, `current` is the original editor's revision and `alternative` is the revised editor's attempt. Check the individual decisions, skill proposals and `editor_changed`. An experiment can complete with no improvement. The replay checks the original conversation and expects the repeated milk observation to return `skip` after the list write. A failed check means the selection needs review.

To continue, copy the lesson file, replace the feedback and examples, then run the following command. Use two installed pack names. Include a near miss and earlier successes among the checks. An unchanged copy tests retention only.

```sh
cp Home/topic_trial/lessons.yaml "$run/next.yaml"
# Edit the copy before running a new comparison.
uv run --no-project --python 3.14 Home/topic_trial/run.py --live --use "$run/first" --learn "$run/next" --lessons "$run/next.yaml"
```

Each round requires a new directory. It saves the inputs, per-turn outputs and a complete `selected.json` for later use. Omit `--use` to restore the checked-in skills or point it at an earlier round. This command never installs the revisions into the normal Hermes profile, changes model weights or controls the robot.

## Run the smaller tests

The separate Python 3.12 host project uses the pinned lockfile. From the repository root run

```sh
cd Home
uv sync --frozen --python 3.12
.venv/bin/python -m unittest -v
.venv/bin/python -m postie_home demo
```

The replay should greet at 1 and 17 simulated seconds. A fixed model reply and mock transports cover the separate Pydantic AI experiment. These tests require no paid API.

## Compare a direct text request

This optional path uses a provider API key, separate from the Hermes Codex sign-in. From `Home/`, set `OPENAI_API_KEY` or `GEMINI_API_KEY` in the process environment. Choose a supported model ID from the corresponding account.

```sh
.venv/bin/python -m postie_home ask --provider openai --model YOUR_OPENAI_MODEL_ID
.venv/bin/python -m postie_home ask --provider gemini --model YOUR_GEMINI_MODEL_ID
```

Entering a question sends it to the selected provider. Append `--preview` to inspect the request first. The reply appears in the terminal. This text comparison uses a single turn with no tools. The live image trial above is the current architecture test.
