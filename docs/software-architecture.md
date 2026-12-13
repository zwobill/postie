# When Postie should speak first

[Product feature map](feature-map.md) · [Architecture review](system-design.md#event-driven-design-review) · [Try the experiment](../Home/README.md) · [Acceptance cases](acceptance.md)

A person sits down at the desk. There is a grocery note in view. Postie has one opportunity to make a useful offer. If the person walks away before the answer comes back, Postie should stay quiet. The next visitor should hear nothing about the previous visit.

## Two ways to help

**An existing task.** The shopping list already contains an item. At the start of a visit Postie can ask, "Hi! Want to check the shopping list?" It can use the current list state immediately. A new model call would delay a decision we can already make.

**A new observation.** The camera shows an empty carton. That alone does not establish that someone wants more milk. Hermes can suggest a question. Postie should ask only while the observation is relevant. A reply such as "Yes, get two" should continue that conversation and update the list once. This interaction still needs a real camera and two-way voice.

The [current image trial](../Home/assist_trial.py) uses an explicit written request to restock. It adds one item before the simulated arrival. The model reads a second note and skips another add. A skip leaves the existing item alone. Neither a spoken confirmation nor an inferred need has been tested.

## Proposed event flow

```mermaid
flowchart LR
    Pi["Pi 3B · USB camera"] -->|visit events| P["Postie on the Mac · active visit"]
    P -->|arrival or departure| HA["Home Assistant Core · events and household state"]
    HA -->|known task| G["Postie · final speech decision"]
    HA -->|selected observation| H["Hermes · assistant session"]
    Pi -.->|frame via Mac| H
    H <-->|hosted inference| M["OpenAI today · Gemini alternative"]
    H -->|task proposal| HA
    HA -->|verified result or offer| G
    P -->|visibility, mute, stop| G
    G -->|speak once| V["Voice · LiveKit candidate"]
    V -.->|follow-up| H
    V -.->|interruption| G
```

This is the target. Today the Pi launcher, image trial and [event experiment](../.agents/skills/verify-postie/features/late-reply.md) run separately. The Mac hosts the client software. The model runs in the cloud.

| Component | Decision it owns | Keep outside it |
| --- | --- | --- |
| Pi | Determine when a stable visit starts and when continuous observed absence ends it. Report loss of visibility immediately. | Model inference and household actions |
| Postie on the Mac | Track the current device session, visit and conversational turn. Start or cancel speech. | A second scheduler or list store |
| Home Assistant Core | Hold household state, select relevant triggers and execute supported actions. Read back the result. | Per-frame vision and the final speaker decision |
| Hermes | Interpret a selected observation, propose a useful action or silence, and keep the conversation coherent. | Drive commands and a second write to the same list |
| Voice transport | Deliver audio, detect interruptions and report playback state. Compare LiveKit with a simpler voice path. | Authority to revive cancelled speech |

## First interface to implement

The [Pi demo](../Controls/Stationary/postie.py) requires at least three detections spanning one second. It counts a group as one visit. It waits for ten observed empty seconds before rearming. The [Mac launcher](../Controls/Stationary/Start%20Postie.command) receives the greeting over SSH and speaks it on the Mac. A photograph can trigger the detector.

The [host replay](../Home/postie_home/visits.py) already accepts the following message. The Pi still needs a structured output mode.

```json
{"v":1,"session":"demo-7","seq":12,"visit":3,"event":"arrived"}
```

| Input | Effect on a proactive greeting |
| --- | --- |
| `arrived` | Open one opportunity for a new, armed visit. |
| `visible` | Refresh the two-second visibility deadline. Never reopen a consumed or expired opportunity. |
| `lost` | Drop the pending greeting immediately. A glance back during the same visit does not rearm it. |
| `departed` | End the visit after observed absence and rearm the next one. Camera stalls do not count as absence. |
| `stopped`, disconnect or sequence gap | Close the session. Start a new session disarmed until the Pi confirms an empty interval. |
| Mute or interruption | Drop pending speech. The target voice path must also stop active playback. |

Give each connection a fresh `session`. The Pi increments `seq` for each message. The sequence number orders sensor updates. It changes while a model is thinking, so matching replies by sequence number would discard useful answers.

For the proposed integration, the host assigns a `turn` within the visit. Carry `(session, visit, turn)` with each request and result. A new turn can supersede an older one during the same visit. A reconnect can reuse a visit number. These identifiers describe the interaction and do not identify a person.

Keep the fast path for loss, mute and stop independent of Hermes. Refresh visibility once a second to start. Send media separately from the 512-byte event. If an observation becomes obsolete, discard the pending offer. A completed list write stays completed, even when speech is cancelled.

## Next experiment on the desk

1. Use a USB camera image of the two grocery notes and an unrelated object. Vary distance and lighting. Compare the decisions with [A1](acceptance.md#current-milestone).
2. Keep the assistant session running. Measure capture, first useful response, verified list update and audible playback separately. Compare with the fresh CLI calls in [the recorded trials](system-design.md#1-what-ran).
3. Interrupt mid-sentence and leave while a reply is pending. Return for another visit. Check for silence, duplicate items and stale speech. A different person can enter without the detector ending a visit. Test that limitation explicitly.

A family-owned computer can eventually replace hosted inference and speech services. Run the same interactions with the internet disconnected at that stage. Neither the Pi nor the current Mac needs a local LLM.
