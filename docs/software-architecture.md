# Software design for a family-owned Postie

**Household requirements and delivery plan** · [Engineering decisions and ROS 2 adoption criteria](system-design.md) · [Run the home trial](../Home/README.md)

Run the coordinator on a home computer. The Mac handles policy and the user interface. Use a deliberately selected hosted model for prototype inference. Reserve local LLM execution for a future dedicated household computer. Families should be able to replace the computer or the model without replacing the robot or moving their memories into another account.

## What exists today

[Postie Home](../Home/) is a separate, runnable Python trial. It validates synthetic visits and chooses greetings. A Pydantic AI agent can answer a typed question through a selected OpenAI or Gemini endpoint after a preview. Both request formats have been tested with in-memory transports. No live API, ROS installation or locally running LLM was used for those tests. The Mac does not run model weights.

[First hello](../Controls/Stationary/Read%20me.md) uses a USB webcam on a Raspberry Pi 3B. [Visit](../Controls/Stationary/postie.py) observes a frontal face for at least one second and three detections. It counts a group as one visit, waits for ten seconds of observed absence before rearming and discounts long frame gaps. It picks a fixed greeting. The [Mac launcher](../Controls/Stationary/Start%20Postie.command) speaks matching text from an SSH session. No household database or language model is involved. A picture can fool the detector.

[Drive](../Controls/drive.py) runs a supervised, time-limited motor test. It has no connection to speech. The printed neck is fixed. The stationary projector has its own playback path. Keep these limits explicit in demos.

## One home host, two kinds of decisions

```mermaid
flowchart LR
  subgraph Home["Household network"]
    P["Pi • sensing and stop"] -->|visit events| H["Home app • turn and permissions"]
    U["Household controls"] -->|mute, cancel, consent| H
    H -->|authorized read or write| M["Private local memory"]
    H -->|permitted request| A["Model adapter"]
    A -->|candidate or failure| H
    A <-->|local mode| L["Local LLM"]
    H -->|approved speech| S["Local voice"]
  end
  A -.->|confirmed text| C["OpenAI or Google Gemini"]
  C -.->|candidate| A
```

Start with one home process on the Mac. SSH is an adequate first transport for paired equipment. Keep policy, interaction rules and model adapters as modules. This needs no broker, public web server or container cluster.

| Owner | Responsibility | If unavailable |
| --- | --- | --- |
| Pi | Sample low-resolution frames in memory, report a new visit or loss of visibility, expose capture state and keep hardware stop local. Bound work and discard stale frames. | Stop sending presence. The host cancels pending proactive speech. Motor tests remain separately supervised. |
| Home app | Match events to a paired device, decide whether to engage, check permissions, construct context, enforce deadlines, manage speech and provide local settings. | End the session quietly. The Pi never acquires cloud credentials or substitutes a different route. |
| Model adapter | Convert one permitted request into a candidate phrase or typed failure. Implement the same narrow interface for fixtures, a hosted provider or local inference. | A first greeting can use local copy if still appropriate. A question gets a truthful local unavailable message or silence if interrupted. |
| Family controls | Indicate sensing, mute and inference mode. Support cancellation, disabling outside access, inspecting and forgetting saved facts, and unpairing a device. | If audience or permission is uncertain, withhold private context and outbound requests. |

The long-term home host can be any computer that meets measured latency, memory and energy needs. A 2027–2028 DGX Spark–class system is one scenario. The timing of the hardware market does not determine the software milestones.

## The first interaction

A person sits down. A local greeting is valuable even if no provider is available. A second, deliberately submitted question is the first place a remote model earns its cost.

1. The Pi emits a visit after stable detection. The home app checks freshness, mute, current visibility, quiet hours and whether this visit already received a greeting. Use a short local phrase. Presence alone never opens a cloud session.
2. In the first conversation experiment a consenting tester types a question on the host. This avoids adding a microphone, identity inference or a constant audio stream. If the selected mode is hosted, show the provider and exact text including fixed instructions, then obtain permission for that turn. The user can edit it, keep it local or cancel.
3. The home app associates the turn with the current session and audience. It sends only the permitted input to one adapter. Limit active work to one turn for the first robot. A stop or replacement invalidates the old turn.
4. On return, recheck permission, current visit where required, audience and deadline. Speak only approved text, through a speech API or a fixed executable with text as data. Reject tool requests and malformed or excessive output. Stop speech when interrupted and drop late responses.
5. End the turn and clear transient context. No transcript is saved by default. A later explicit “remember this” flow shows the proposed fact, owner, audience and retention before local storage.

## First interface to implement

The [host event validator](../Home/postie_home/visits.py) implements the replay side of this contract. The existing Pi launcher still consumes human-readable lines. Make structured events opt-in initially and keep diagnostics on a separate stream. Use an authenticated session on the home network. Treat device names and network location alone as insufficient proof of pairing.

```json
{"v":1,"session":"demo-7","seq":12,"visit":3,"event":"arrived"}
```

- The host assigns a fresh session on connection. The device increments `seq` for each event. Accept each sequence once. A visit number has meaning only inside its session. No persistent person identifier is needed.
- `arrived` makes one greeting eligible. `visible` refreshes visibility without requesting speech. `lost` immediately suppresses proactive output. A short reappearance resumes the same visit. `departed` follows the confirmed absence window. `stopped` and disconnect cancel pending work. A sensor stall is unknown visibility, never evidence of departure.
- Start by refreshing visibility once per second. Expire it after two seconds without a fresh update using the host’s monotonic clock. Drop queued events across reconnects. On a reconnect, wait for a confirmed empty interval before rearming the greeting. The Pi must be able to report this interval even when it started with no active visit. Reject unknown versions or events, oversized frames and stale sequences without speaking.
- Capture for this session needs a periodic acknowledgement from the host. Stop capture on local pause, explicit stop or loss of that acknowledgement. Verify the timeout with a blocked camera read before advertising remote pause as reliable.
- The home app owns the turn token and deadline. Cancel on mute, disconnect, changed permissions or a superseding request. Check again immediately before speech. Detection, revocation and stop handling continue while a model runs.

```text
generate(permitted_text, output_limit, time_budget, cancellation)
    -> Candidate(text)
     | Failure(unavailable | timeout | cancelled | invalid | denied)
```

The adapter sees no live camera, household database handle, credentials for other providers or actuator interface. Only the selected adapter receives a request. Its credentials are configured locally on the host. The home app validates a text candidate before sending it to speech. Vendor-specific request types, thread IDs, retries and error bodies stay behind the adapter. The first experiment has no automatic retries or provider switching.

## Privacy a household can verify

| Mode | What may leave the home | What a person should see |
| --- | --- | --- |
| Local baseline, default | Nothing during use. Local greetings and deterministic test responses only. | “Local · basic greetings” and a clear stop control |
| Hosted trial | One confirmed text payload to the named provider, plus the connection metadata and authentication required for the call. | Provider, payload preview and cancel before sending. The provider may process data already sent. |
| Offline conversation, target | Nothing during normal use after setup, including inference, speech, storage, login, telemetry and licensing checks. | “Local · conversation” only after testing with the WAN blocked |
| Paused | No new sensing requests, generation or speech. Stop capture on the device and invalidate pending turns. | Actual device state. Show “unconfirmed” until the device acknowledges a pause. |

Operating mode and pause are separate settings. Keep external access disabled until deliberately enabled. A local model outage cannot turn on a hosted adapter. Revoking external access prevents further calls and discards pending replies. Provider retention is outside the household's control. Make no promise that cancellation deletes a submitted request.

For setup, let the owner pair locally, see what is active, test with sample text and disconnect without creating a vendor account. An unpaired device cannot request context. Keep credentials in host-managed secret storage. Default diagnostics to short-lived counts, durations and error codes. Exclude text, audio, images and identities from logs, crash reports and fixtures.

For future personalization, distinguish household facts, a member's private facts and temporary guest interactions. Verify the member independently of face presence. Check permission before retrieval and before output. The Pi reports a visit and cannot reliably announce a guest entering mid-turn. Treat its speaker and projector as shared surfaces. Deliver private content only through a separately authenticated private surface, or withhold it. Keep guest sessions ephemeral. Give owners a way to inspect, export and delete permitted records and derived indexes. Define backup retention and restore behavior before adding backups. Never make a vendor conversation thread the only copy of household state.

## Iterations and retirement criteria

| Step | Smallest demonstration | Exit evidence and what can be removed |
| --- | --- | --- |
| 0 · Existing bench | USB webcam, Pi, Mac voice and fixed greeting | Measure first greeting, missed visits and repeats in a real room. Retain the current launcher as a fallback. |
| 1 · Home coordinator | Extract a structured visit event without changing observation timing. A local Mac process chooses greeting or silence. Replay synthetic events without hardware. | [V1–V3 and F1](acceptance.md) pass. Retire parsing of greeting prose once both paths agree for real visits. |
| 2 · Optional online turn | Add typed input, cancellation and a deterministic adapter. Then connect one of OpenAI or Gemini behind the same contract with an explicit per-turn preview. | [C1–C3](acceptance.md) pass with fake transports. Verify a separately authorized synthetic live turn before claiming a live integration. Disable the adapter and step 1 still works. |
| 3 · Private personalization | Add a local model adapter, local speech input and output, and one opt-in, scoped reminder on household equipment. Measure performance before selecting hardware. | [M1 and O1](acceptance.md) pass. Disabling hosted credentials preserves the reminder and the complete local interaction. |
| 4 · Family installation | Repeat on the target home computer with onboarding, visible pause, guest behavior and recovery. | [O2](acceptance.md) passes without a cloud account. A family can replace the host, revoke a device and restore allowed data. Remove any hosted dependency from the default installation. |

## First handoff

1. **Experience** specifies the V1–V3 timelines. **Architecture** fixes the versioned event fields and the timing assumptions for this experiment.
2. **Device** adds an opt-in event stream to the Pi demo while preserving the original launcher. **Home** can work independently on a Mac coordinator with a synthetic stream, fake clock and speech recorder. Both use the same visit sequences. No model is needed for this increment.
3. **Review** compares the two paths on arrival, interruption, quiet hours, dropouts and reconnect. Measure Pi CPU, peak memory, dropped frames, greetings per visit and time to quiet. Keep the old launcher available until those bench results are satisfactory. Treat rates and timeouts here as starting values.
4. **Models** keeps the separate typed-turn experiment isolated until the host reliably owns the decision to speak. Preserve the local greeting as a test and a user-selectable mode.
