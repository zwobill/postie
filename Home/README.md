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
| `ready` | An idle speaker offers playback with `speaker: true` and `speak: true`. Home may return one due line. No camera image or new conversation is required. |
| `delivered` | Adds the completed reply and associated question once. Echo the latest receipt on subsequent events to tolerate reordered acknowledgements. |
| `interrupt` or `lost` | Retires work immediately. Advance the visit on loss to discard earlier dialogue, even if the loss message arrives late. |
| `approve` | Exchanges a current card ID for a single command with a new ID and the original parameters. |
| `result` | Matches the command ID. A reminder requires successful readback with a record ID. Calendar access resumes the original request using the returned appointments. Check uncertain writes before trying again. |

A stale event returns HTTP 409. Two inference calls can run concurrently. Busy inference returns 503 while controls stay available. Home keeps up to eight delivered lines per visit in memory. Visits are separate across devices. A restart or 30 minutes of inactivity clears session context. [Shared chat recall](#shared-chat-recall) is optional. Timed speech has its own durable queue.

### When a turn fails

A model deadline returns HTTP 504. A superseded request returns 409, a busy coordinator returns 503 and other processing failures return 502. Failed turns stay visible in the trace and usage report. A speech synthesis failure after a valid decision can still return the text for local playback.

The Apple clients preserve the previous face and caption on failed background observations and speaker polls. They send no interruption or delivery receipt for a failed check. An explicit request can display an inline error. Only transport errors indicating a lost connection set the offline hint. The next successful exchange clears it. If a device command ran but the result could not be confirmed, check the device before retrying.

## Shared chat recall

With `--shared-memory`, **everyone using this Home can ask about previous conversations**. The server has one household archive. It cannot tell which person is speaking. Leave the flag off for separate visits without shared history. The flag does not change the phone protocol or require a separate Blackbox server.

Use a checkout of [Blackbox agent-storage](https://github.com/softprobe/blackbox/tree/de8a89f1c972899b842c161d368493556a33f83a/memory) with Python 3.12 and the usual Google ADC. Set `BLACKBOX` to the checkout root. Start this server from the Postie root with port 8765 free. Add `--lan` to pair other devices.

```sh
uv run --no-project --python 3.12 --with "$BLACKBOX/memory" --script Home/server.py --shared-memory
```

Tell Postie a plan, switch topics and try asking about the plan after restarting with the same state directory. A direct exchange enters the archive only when the client acknowledges the answer. The model chooses when to search. A search adds one answer call. The answer cannot issue a command, change a reminder or call a service.

Home stores the original words and the derived [Schema.org messages](https://schema.org/Message) in `chat.sqlite3` under `POSTIE_STATE_DIR` (default `~/.local/state/postie`). The archive starts empty. Disabling the flag leaves the file in place. Indexing runs in the background. A crash before the journal write can lose a just-acknowledged exchange. See [what ran and what can be missed](../docs/household-memory.md#shared-chat-recall) and the [verification recipe](../.agents/skills/verify-postie/features/topics.md#recall-shared-chat).

## Display expressions

The Apple app sends `expressions: true` on questions and observations. Update Home before the client because older servers reject unknown fields. Gemini may return a [face assembled from supported parts](device.py) in the same decision. Home limits tilt to ten degrees in either direction, discards invalid designs and retains the six voice moods. Clients without a face capability keep their original contract.

The app can display a direct face-only answer without playing audio. It acknowledges that display through the same receipt path as a text reply. The face enters recent dialogue only after the acknowledgement, so a follow-up can refer to the displayed expression. A quiet observation or ambient transcript cannot display a new expression. The usage report categorizes a face-only response separately from a quiet decision.

## Spoken reminders

Connect the updated speaker and Home together. “Remind me tomorrow at nine to bring the paperwork” asks Postie to speak. “Save this in Apple Reminders” requests a separate device write with a review card. A speaker advertises `speaker: true` independently of whether this reply should be voiced. A text terminal cannot promise playback.

[Home scheduling](schedule.py) stores requested speech and deadlines under `~/.local/state/postie/speech.sqlite3`. Set `POSTIE_STATE_DIR` on the server to isolate test runs. It is a single household queue. One available speaker can claim a due line for a minute. The app reports availability every five seconds while idle, unmuted and active. It must stay open and the host must stay awake. Losing the camera is separate from needing a scheduled reminder. A completed playback receipt retires that line. An interruption or dropped acknowledgement permits a retry after the lease. Undelivered lines expire after an hour or by their linked meeting start, whichever comes first. A missing or changed appointment in a fresh calendar snapshot produces a warning. A client without a snapshot cannot detect changes. Ask what reminders are pending or ask to cancel one by name.

For travel, [Apple Maps on the Home Mac](route.swift) needs Xcode command line tools, a starting point, destination, arrival time and mode. Home checks a route for the requested arrival time, rounds duration up to the next minute and works backward, allowing ten minutes for early arrival by default. Say how much extra time to allow for preparation. This estimate is taken once. No continuous traffic monitoring or automatic replanning runs. A route question alone schedules nothing. A failed lookup should lead to clarification.

## Greetings at the desk

The first arrival of the local day or a return after several hours away is a reason for a short hello. Home gives Gemini the timing of the arrival, recent activity and the current cue. A welcome is a statement. It should leave the person free to keep working without answering a question. A timely household update, an imminent appointment or a due spoken reminder takes precedence.

Home uses the existing 30-minute session window to group recent sightings and confirmed interactions. They keep a quick return, a camera miss, a reconnect or crossing midnight during continuous use from opening another greeting. The end of the window never triggers speech. On the next qualifying arrival Gemini judges the gap and whether someone is available. It can wait for a look back, skip the greeting, or choose `greet`. A generic glance cannot start another greeting.

One desk is shared by all clients. Home keeps only the latest sighting, confirmed interaction and confirmed greeting times in `presence.json` under its state directory. Speaker polls do not count as sightings. A generated line, interruption or loss before playback is not a confirmed greeting. Check `assessment: greet` against its delivery receipt in the [local trace](#local-conversation-trace). No identity is inferred, so two different people arriving close together can share one greeting opportunity.

## Attention and speech

Start a voice request with **“Postie”** or **“Hey Postie”**. The Apple clients check the initial words before interrupting playback or forwarding a transcript. They mark voice questions with `microphone: true`. A deliberate tap adds `tapped: true` to the next voice question. Home checks the same entry conditions before using an inference slot. Idle speech gets an empty `asleep` response if it reaches Home. Typed requests, immediate stop, camera cues, schedule checks, household updates and due reminders work independently.

The name by itself returns `listening` with `listenSeconds: 12` immediately. It adds no dialogue and makes no model call. A voice reply or a proactive offer can also include `listenSeconds`. For those replies the window starts only when the client acknowledges delivery. Send the completed follow-up within that time. A repeated receipt cannot extend it. Stop or a visit change ends it. A greeting or a due reminder alone opens no window. Update Home and the client together.

| Decision | What Home allows |
| --- | --- |
| `postie` | Answer a request or follow-up. Only this microphone decision can invoke a skill, issue a card or schedule speech. |
| `other` or `uncertain` | Stay quiet. No gesture or action. |

Home tells Gemini whether the user addressed Postie or may be following up. The separate [shared-room comparison](../benchmarks/evidence/participation-v1.md) enables `room_participation` to test up to four intervening speech snippets and a speech-only `join` decision. The normal server leaves this experiment off.

A visual observation gets the selected time-sensitive event or new household fact, if any. Direct questions can still use the full schedule snapshot. The model can speak, wait for a new opening or skip the current item. A cue alone never authorizes a task. An explicit spoken reminder follows its own delivery path.

Home supplies `recentActivity` only for initiative. Each compact note carries its age and kind. Confirmed offers and exchanges survive a camera gap on the same device session. Unplayed drafts and ambient speech do not count as delivered. The active transcript still ends at the visit boundary. See [M6 and M7](../docs/system-design.md#when-to-interrupt).

## Token usage

Open [Postie usage](http://127.0.0.1:8765/usage) on the Mac while Home is running. Switch between today, the last seven local calendar days and all recorded days. Refreshing the page queries SQLite only. The same data is available with Home stopped.

```sh
python3 Home/token_usage.py today
python3 Home/token_usage.py week --json
python3 Home/token_usage.py all
```

Home saves provider counts in `~/.local/state/postie/usage.sqlite3` or the directory set by `POSTIE_STATE_DIR`. Each record stores the turn completion time, trigger, outcome, model, stage and counts. It excludes dialogue, media and account data. Tracking is independent of `POSTIE_TRACE`. It starts when this Home version starts handling requests. There is no historical import.

Use the reported total for each Gemini decision, speech synthesis or Hermes service turn. [Google’s usage metadata](https://ai.google.dev/api/generate-content#v1beta.GenerateContentResponse.UsageMetadata) separates reasoning from candidate output. The report includes both in output and includes tool prompts in input. Cached input, images, generated audio and reasoning are subsets. Hermes supplies one aggregate across its model calls during a request. Compare the breakdowns separately. Adding models to activities would count the same work twice.

Silence, an error or a discarded response can still use tokens. Unknown counts requests or service turns with no reported total, including timeouts. A missing breakdown displays as a dash. An interrupted Home process or unavailable disk can leave gaps. This measures requests through Home, excluding separate benchmarks, unrelated Codex sessions and unreported provider work. Billing can differ.

## Local conversation trace

For a debugging session, set `POSTIE_TRACE` to a local file in a directory that already exists. For example, run these from the checkout with the previous server stopped.

```sh
mkdir -p .cache
POSTIE_TRACE="$PWD/.cache/conversations.jsonl" uv run --no-project --script Home/server.py
```

The optional text log includes submitted questions (including ignored transcripts), microphone source, attention or addressee assessment, generated replies, device operations, timing, HTTP status, visit and sequence. Match a reply’s `delivery` tag to a later `receipt` on the same session. Generation alone does not establish playback. A receipt indicates completion on the client, not that someone heard the line. Raw audio, frames, partial recognition, full agenda and approval tokens are omitted. Keep local traces out of the repository. The text includes personal requests and responses. Earlier untraced conversations cannot be reconstructed.

## Service requests

[Home](core.py) sends the original request, delivered dialogue and current household facts to [Hermes](hermes_service.py) for clarification, setup or a configured read. Normal Gemini turns work independently. Use Hermes 0.20.4 with an OpenAI Codex login. Set `HERMES_PYTHON` to override `~/.hermes/hermes-agent/venv/bin/python`.

Without a dedicated profile the worker can consult installed procedures in a temporary profile. For connected reads use the Hermes profile named `postie` or point `POSTIE_HERMES_HOME` at a profile directory containing `config.yaml`. Install skills and configure [MCP servers](https://hermesagent.com/docs/user-guide/features/mcp) in that profile. Authorize each service there. Under each server set `tools.include` to the exact read operations to expose. Use read-only credentials and inspect those tools. An include list identifies operations and cannot enforce their semantics. Leave write tools out. A configured server can start at discovery time.

Each service turn resolves the current tools again. After setup repeat the request. Automatic account linking and resumption remain open. A successful tool call is required for a read result. The model still has to select the correct account and interpret the data. Follow the [service recipe](../.agents/skills/verify-postie/features/phone.md#daily-tasks).

## Verification

Run `python3 -m unittest discover -s Home -v` from the repository root. These tests need only the Python standard library. The bridge declares its Gemini dependencies inline. The service worker uses the installed Hermes interpreter. Compare household actions, memory and learning separately in [the benchmark suite](../benchmarks/README.md).
