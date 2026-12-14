# When Postie should speak first

[Product feature map](feature-map.md) · [Architecture review](system-design.md#event-driven-design-review) · [Run the benchmarks](../benchmarks/README.md) · [Acceptance cases](acceptance.md)

I sit down at my desk with a grocery note in view. I'm on the phone. Postie stays quiet. I end the call, open a shopping bag and look up. Now “Want to check the shopping list?” might help. If the phone rings again, the moment may have passed. The camera saw me the whole time.

**An arrival is a reason to pay attention.** Deciding whether to speak takes two more judgments. Is there something worth saying to this person? Would saying it now help more than waiting? A whole visit can pass without an offer.

The [live Mac and iPhone apps](../iOS/README.md) reconsider an offer when attention returns, lips part or a meeting approaches. The device owns final speech and interruption. The Pi-to-Mac path below remains a separate baseline.

## What the research changes

- **Timing depends on the activity.** In [Cha et al.'s week-long smart speaker study](https://kimauk.github.io/file/paper/IMWUT20_smartspeaker.pdf), 40 dorm residents often reported being open to conversation on entry. Busyness, competing speech and other people also mattered. An arrival is a useful cue. The study did not test whether families wanted a particular reminder.
- **People differ about who should start.** In [Viswanath and Buschmeier's household robot video study](https://doi.org/10.1145/3757279.3785558), over half of 239 participants preferred to start the interaction themselves. Proactive robot initiation came second. Ask about preferences and honor explicit feedback. A glance alone tells us very little.
- **A model can interrupt too early.** In the [PITCH preprint](https://arxiv.org/abs/2610.25896), models deciding as group chats unfolded often spoke before participants wanted them to. Chat differs from a home robot. Borrow the evaluation method by showing only the evidence available at each moment and letting people mark acceptable times, including “never.”

[Horvitz's work on mixed initiative](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/11/chi99horvitz-1.pdf) gives us a starting point for handling uncertainty. A [review of 21 voice assistant studies](https://doi.org/10.1016/j.chbr.2024.100411) found mixed results for everyday proactivity. Compare the following proposal with the simple arrival rule on the same visits.

## How to decide

First [recover the topic](home-agent.md). An email or a calendar event can create a new task while a person is answering an earlier question. Keep background observations separate from the question actually delivered.

In the proposed design, Home Assistant supplies a possible task. Ask Hermes for two separate reasons before proposing speech.

1. **Why this offer?** A request to review groceries before shopping or a bag being packed could make the list relevant. An item on a list may have been there for days.
2. **Why now?** A conversation just ended and the person turned toward Postie. This suggests a possible opening. If the microphone is unavailable, whether the conversation ended may be unknown.

Use only the observations so far, earlier offers and stated preferences. Keep an answer of “unknown” available for either question. In our [first test with written scenes](system-design.md#when-to-offer-help), Hermes sometimes gave a reason for the timing alone.

| Judgment | What Postie does |
| --- | --- |
| Speak | Propose one brief, specific offer. The Mac checks that the moment is still current before starting audio. |
| Wait | Stay quiet and discard any prepared speech. Reconsider the task if something relevant changes during this visit, such as the call ending. A visibility heartbeat alone adds no new context. |
| Skip | Drop this offer. If someone says “Don't bring that up again today,” respect that scope across visits. Do not infer a lasting preference from silence. |

The Mac must block dismissed, stale or repeated offers and honor mute and stop even if Hermes proposes speech. Losing sight of the person cancels pending speech. A new visit must never inherit it. The current detector cannot distinguish people who swap places without a gap, so it cannot attribute personal preferences by sight.

## Two ways to help

**An existing task.** Postie can prepare a shopping offer from the current list without another image call. The list establishes what might help. The activity and the person's preferences determine when to offer it.

**A new observation.** The camera shows an empty carton. That alone does not establish that someone wants more milk. Hermes can suggest a question. Postie should ask only while the observation is relevant. A reply such as "Yes, get two" should continue that conversation and update the list once. This interaction still needs a real camera and two-way voice.

The [current image trial](../benchmarks/assist_trial.py) uses an explicit written request to restock. It adds one item before the simulated arrival. The model reads a second note and skips another add. A skip leaves the existing item alone. Neither a spoken confirmation nor an inferred need has been tested.

## Proposed event flow

```mermaid
flowchart TD
    Pi["Pi 3B · USB camera"] -->|events and frames| P["Mac · active visit"]
    P -->|visit changes| HA["Home Assistant"]
    P -->|new context| H["Hermes · assess relevance and timing"]
    HA -->|task or verified result| H
    H <-->|inference| M["OpenAI or Gemini"]
    H -->|proposed action or speech| HA
    H -->|wait or skip| Q["Stay quiet"]
    HA -->|current offer| G["Mac · recheck before speech"]
    P -->|visibility, mute, stop| G
    G -->|still timely| V["Voice"]
    G -->|expired| Q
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

The [Pi demo](../Hardware/Controls/Stationary/postie.py) requires at least three detections spanning one second. It counts a group as one visit. It waits for ten observed empty seconds before rearming. The [Mac launcher](../Hardware/Controls/Stationary/Start%20Postie.command) receives the greeting over SSH and speaks it on the Mac. A photograph can trigger the detector.

The [host replay](../benchmarks/postie_home/visits.py) already accepts the following message. The Pi still needs a structured output mode. The replay limits the fixed greeting to one per visit. It tests duplicate suppression. It cannot judge whether a person would welcome an offer.

```json
{"v":1,"session":"demo-7","seq":12,"visit":3,"event":"arrived"}
```

| Input | Effect in the greeting replay |
| --- | --- |
| `arrived` | Start tracking an eligible visit. The replay allows one greeting. |
| `visible` | Refresh the two-second visibility deadline. Never reopen a consumed or expired opportunity. |
| `lost` | Drop the pending greeting immediately. A glance back during the same visit does not rearm it. |
| `departed` | End the visit after observed absence and rearm the next one. Camera stalls do not count as absence. |
| `stopped`, disconnect or sequence gap | Close the session. Start a new session disarmed until the Pi confirms an empty interval. |
| Mute or interruption | Drop pending speech. The target voice path must also stop active playback. |

Give each connection a fresh `session`. The Pi increments `seq` for each message. The sequence number orders sensor updates. It changes while a model is thinking, so matching replies by sequence number would discard useful answers.

For the proposed integration, the host assigns a `turn` within the visit. Carry `(session, visit, turn)` with each request and result. A meaningful change, such as the call resuming, invalidates the earlier proposal even while the person stays visible. Advance the turn before reconsidering. Waiting consumes no greeting. Suppress repeats of an offer already made. A reconnect can reuse a visit number. These identifiers describe the interaction and do not identify a person.

Keep the fast path for loss, mute and stop independent of Hermes. Refresh visibility once a second to start. Send media separately from the 512-byte event. If an observation becomes obsolete, discard the pending offer. A completed list write stays completed, even when speech is cancelled.

## Next experiment on the desk

1. Use the real Pi camera. Capture a visit with a call, a pause and a resumed call, plus one where the person wants help. Include visits where no offer would be welcome. Test the two grocery notes and an unrelated object separately for [A3](acceptance.md#current-milestone).
2. Have the person mark when a specific offer would be useful, if ever, before showing them Postie's decisions. Compare the same line offered on arrival, assessed by Hermes only on arrival, and reassessed as the scene changes. Give each decision only the observations so far.
3. To catch missed triggers, sample short sequences throughout those test visits, including quiet periods between events. Check where a useful moment was missed because the system never looked again. Separate those misses from a bad decision or a slow response. Compare a still with a sequence and record which audio cues were available.
4. Run the better approach with a persistent session and audible speech. Measure time from capture to first sound, unwanted interruptions, useful moments missed, repeated offers and whether the task got done. Interrupt mid-sentence and leave while a reply is pending. Check for stale speech and try two people swapping places without a gap.

Prefer the more complex approach only if people report fewer unwanted interruptions without missing more useful moments. Report results per person. Staying silent all day would miss every wanted offer.

A family-owned computer can eventually replace hosted inference and speech services. Run the same interactions with the internet disconnected at that stage. Neither the Pi nor the current Mac needs a local LLM.
