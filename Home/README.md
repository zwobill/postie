# Postie Home

[Feature map](../docs/feature-map.md) · [Event design](../docs/system-design.md#event-driven-design-review) · [Verification recipes](../.agents/skills/verify-postie/features/README.md)

## Where the bot lives

[Core.handle](core.py) is the single entry point for conversation and tasks. It decides whether to speak, supplies context, routes requests, holds proposals and checks outcomes. Follow a turn from [HTTP](server.py) through [event validation](events.py) into the core. The [Gemini adapter](gemini.py) supplies dialogue, vision and voice. The [Hermes adapter](hermes_service.py) handles service requests.

Apple and Pi clients report input, render responses and stop stale output locally. The [Apple OS adapter](../iOS/Postie/EventKitPort.swift) can provide calendar events or execute an approved device command. An interface never supplies conversation history, chooses a skill or confirms a task on its own.

For a new household source use [the event and skill guide](../docs/home-events.md). [Household](household.py) maintains current facts independently of conversation. [Device capabilities](device.py) describe local operations and verify readback. Service procedures belong to Hermes. [Run the 30 Home episodes](../benchmarks/datasets/README.md) to check the production handler and coordinator.

## Connect the iPhone or Mac

Set up [Google ADC](../iOS/README.md#set-up-google-cloud-on-the-mac) on the Mac. For Mac only, open Postie. It connects to Home on port 8765 or starts a bundled copy on loopback. Closing the app stops only the copy it started.

To share Home, quit any app-owned copy first. Run `bash "Home/Start Postie Home.command"` from the repository root and keep it open. Pair the [iPhone](../iOS/README.md#connect-the-live-assistant) with the displayed host and code. You can now open the Mac app and enter that same code. Use a trusted LAN. Keep the Apple clients and Home at protocol version 2.

## Connect the Pi

Use the same LAN launcher. In a checkout on the Pi, set `POSTIE_CODE` to the displayed code and substitute the Mac host name. The default mode accepts a line of text at a time. With OpenCV and a USB camera, the second command sends a snapshot on stable arrival and reports loss. Choose one mode.

```sh
export POSTIE_CODE='replace-with-code'
python3 -m interfaces.pi --host Mac.local
python3 -m interfaces.pi --host Mac.local --camera
```

[The Pi client](../interfaces/pi.py) displays text. It has no microphone, speaker output or motor commands. Camera mode reuses the frozen kit's detection helpers. Leave its standalone greeting launcher closed.

## Event contract

`POST /hello` reports `protocol: 2`. Send `POST /events` with `X-Postie-Code` (empty on loopback). Use the [six-field fact contract](../docs/home-events.md#send-a-new-event) for independent household updates. For device messages supply a fresh `session` ID per connection, an increasing `visit` and a `seq` increasing across the session. Start both numbers at 1. The response echoes all three and can contain a reply, a command or neither. See the [schema](events.py) and [Apple transport](../iOS/Postie/HomeClient.swift).

| Input | What Home does |
| --- | --- |
| `fact` | Accepts a new revision or returns the current revision for an older or repeated update. No device session, model call or speech. |
| `question` or `observation` | Handles a direct request or evaluates a visual cue. Uses the available device operations and optional appointment snapshot. A cue may lead to silence. |
| `delivered` | Adds the completed reply and associated question once. Echo the latest receipt on subsequent events to tolerate reordered acknowledgements. |
| `interrupt` or `lost` | Retires work immediately. Advance the visit on loss to discard earlier dialogue, even if the loss message arrives late. |
| `approve` | Exchanges a current card ID for a single command with a new ID and the original parameters. |
| `result` | Matches the command ID. A reminder requires successful readback with a record ID. Calendar access resumes the original request using the returned appointments. Check uncertain writes before trying again. |

A stale event returns HTTP 409. Two inference calls can run concurrently. Busy inference returns 503 while controls stay available. Home keeps up to eight delivered lines per visit in memory. Visits are separate across devices. A restart or 30 minutes of inactivity clears session context. There is no automatic conversation handoff or durable task queue.

## Service requests

[Home](core.py) sends the original request, delivered dialogue and current household facts to [Hermes](hermes_service.py) for clarification, setup or a configured read. Normal Gemini turns work independently. Use Hermes 0.20.4 with an OpenAI Codex login. Set `HERMES_PYTHON` to override `~/.hermes/hermes-agent/venv/bin/python`.

Without a dedicated profile the worker can consult installed procedures in a temporary profile. For connected reads use the Hermes profile named `postie` or point `POSTIE_HERMES_HOME` at a profile directory containing `config.yaml`. Install skills and configure [MCP servers](https://hermesagent.com/docs/user-guide/features/mcp) in that profile. Authorize each service there. Under each server set `tools.include` to the exact read operations to expose. Use read-only credentials and inspect those tools. An include list identifies operations and cannot enforce their semantics. Leave write tools out. A configured server can start at discovery time.

Each service turn resolves the current tools again. After setup repeat the request. Automatic account linking and resumption remain open. A successful tool call is required for a read result. The model still has to select the correct account and interpret the data. Follow the [service recipe](../.agents/skills/verify-postie/features/phone.md#daily-tasks).

## Verification

Run `python3 -m unittest discover -s Home -v` from the repository root. These tests need only the Python standard library. The bridge declares its Gemini dependencies inline. The service worker uses the installed Hermes interpreter. Compare household actions, memory and learning separately in [the benchmark suite](../benchmarks/README.md).
