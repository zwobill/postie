# Postie system architecture

**Design review · 13 December 2026** · [Product map](feature-map.md) · [Interaction design](software-architecture.md) · [Verification recipes](../.agents/skills/verify-postie/features/README.md)

## iPhone interaction

The [iPhone and Mac apps](../iOS/README.md) own the face, camera, speech and timing. The [Mac bridge](../Home/phone_bridge.py) uses [Google ADC](../iOS/README.md#set-up-google-cloud-on-the-mac). Gemini 4 Hydrogen receives a cue or question, one recent image when available and up to eight delivered lines. It returns speech, an expression and a skill choice. Gemini 3.8 Flash TTS produces a complete WAV in the Sulafat voice. The device checks eligibility again immediately before playback. A synthesis failure uses labelled Apple speech.

Vision samples about four times a second. One second of stable presence can start an offer. A sustained turn away and back, a change from closed to parted lips or a timed event approaching can prompt a new decision. Head pose and the two pupils provide a rough orientation estimate. These cues can misread expressions and cannot establish eye contact or identity. One missed sample blocks automatic playback until the face returns. After 0.8 seconds without the face or a 1.5-second camera stall, pending replies and prior dialogue expire. Ten seconds of observed absence rearm the full greeting. Shorter returns can prompt a look-back offer.

The microphone stays open independently of conversation state. Silence after a partial transcript ends the utterance. A new recognition request takes the next one. On iPhone, Postie requests system voice processing. On Mac the first attempt to use the system voice processor reported repeated I/O faults. A subsequent raw input test produced a self-loop. Four successive playbacks transitioned into listening during or just after speech and generated another question.

The Mac now uses [WebRTC audio processing](https://webrtc.googlesource.com/src/+/c772fc227bbc1f42f3e86b794547d3ddbd22682b/api/audio/audio_processing.h) with the scheduled Gemini PCM as a reference. The [adapter](../iOS/Audio/PostieAEC.cpp) aligns ten-millisecond blocks to the input clock and supplies forty milliseconds of lookahead for the delay estimator. A transcript comparison handles partial echoes. A second immediate interruption needs an explicit address or a fresh utterance after playback. Stop always has priority. Incoming speech cancels a pending offer or playback. Background conversation, partial transcription and false interruption still need room trials. Only completed turns enter history.

## Service setup

**Decision, 13 December 2026.** Keep ordinary conversation, vision and speech on the current Gemini path. Let the installed [Hermes agent](https://hermesagent.com/docs/user-guide/features/skills) find procedures on a service request. Use its [existing MCP configuration and tool discovery](https://hermesagent.com/docs/user-guide/features/mcp) for connectors. A second Postie skill catalog, MCP manager or per-provider phone screen would duplicate those responsibilities. The device owns native permission prompts, interruption, playback and the current question. See the [acceptance cases](acceptance.md#changing-a-feature).

The earlier bridge mapped “Any unread Gmail?” to a generic inbox action. The client displayed **Connect Mail** and a remembered flag could silently read the combined Mac inbox. The old UI check rewarded the label. Against that revision, `ce5ea04`, [all twelve variants](../Home/test_service.py) of the replay returned the wrong action or called the wrong reader. No real mailbox data was necessary to reproduce it.

| Boundary | Running today | Evidence and limit |
| --- | --- | --- |
| Dialogue → setup | Gemini selects one service handoff. [Home](../Home/phone_bridge.py) forwards the exact question and delivered dialogue. Visual cues and ordinary answers skip the helper. | The live typed path can clarify an unnamed service. A model can still misinterpret a request. |
| Setup → procedure | [Hermes helper](../Home/service_help.py) uses the existing Codex subscription and the installed skill directory through a temporary profile. It can list and read skills. | Hermes 0.20.4 with `gpt-6.3-astra` saw 114 skill descriptions. It opened `google-workspace` for Gmail and Google Calendar, `notion` for a project query and asked for an account on generic email. Four direct agent turns took 3.84–5.04 seconds before bridge and speech costs. These were setup questions. No account was connected. |
| Procedure → external action | The helper currently gives guidance. It has no shell or personal MCP server access. An available skill can still require a client, login or missing tool. | Tested Hermes server discovery and filtered calls separately, as described below. Authenticated action and resumption across sign-in remain unproven. |
| Native Mac read → confirmation | For an explicit Apple Mail request the [Mac adapter](../Home/mac_mail.py) can register an offer tool with Hermes. Only that tool can propose the combined read. The [device](../iOS/Postie/AssistantSkills.swift) renders the supplied action and returns an opaque, single-use handle with the original question. | A two-minute expiry bounds pending offers. Cancel removes the card. An expired, mismatched or consumed handle causes zero reads. This local exception preserves the existing Mac automation. Its English name check limits spoken aliases. Reads, failure recovery and retries use fixtures. |
| Native calendar and reminders | Device EventKit supplies up to twelve upcoming timed events after permission. A meeting in ten minutes can prompt one offer after a presence check. Save creates a local reminder and checks its identifier. | These are device operations. They do not establish access to a particular external account. |

**Why discovery is insufficient.** In a clean profile `hermes mcp test gmail` reported a connection in 817 ms and 30 tools with no authentication. Native Hermes filters exposed just Gmail `search_threads` and Tasks `list_task_lists`. Both calls failed with a generic server error. Independent unsigned probes of [Google Workspace MCP](https://developers.google.com/workspace/guides/configure-mcp-servers) listed 30 Gmail, nine Calendar and nine Tasks tools. The respective read operations returned HTTP 401. Listing shows that a server responds. Account readiness requires a successful operation against the intended account.

**Timing.** A live simulator sequence took 11.48 seconds to clarify email, 19.30 seconds to return Gmail guidance and 9.21 seconds to offer the explicitly requested Apple Mail read. The test canceled the offer. These figures include bridge and agent time, with speech muted. All three simulator runs passed the service sequence. Two repeated it in 10.33/10.48/12.11 and 9.63/9.88/8.95 seconds. Each full run had a separate Gemini read timeout at the existing 12-second limit, first on a general question and twice on the audio interruption case. The interruption test passed separately with 8.43 seconds for inference and 1.56 seconds for synthesis. This path needs latency work before hands-free setup will feel natural.

**Guidance can be wrong.** One simulator answer quoted an installed skill's incomplete terminal command. Local help for Himalaya required an account argument. A subsequent answer recommended creating a credential the app could not accept. The revised helper now explains the missing integration in plain language. A separate live request to connect Gmail through the final Mac build named the Google Workspace integration in Hermes and acknowledged that Postie cannot connect the account. Guidance depends on the model. The simulator runs above preceded this wording change.

The final bundled bridge took 22.1 seconds for the Gmail connection request. A follow-up about unread Gmail took 9.5 seconds. Asking for Gmail while explicitly excluding Apple Mail took 8.4 seconds and produced no native offer. An unrelated Notion lookup timed out after 12 seconds and returned a manual alternative in 9.4 seconds on retry. Explicitly asking for the combined Apple Mail inbox produced its named confirmation in 9.2 seconds. No account was opened.

**Next experiment.** Use one Hermes household profile with a configured connector. Prefer the installed procedure and its existing backend when it can do the job. Use a configured MCP server when it exposes the needed operation. Test one authenticated read, loss of access and a second account. Check the action against the service before speaking. Keep the same original request through setup and check the current turn before playback. A second unrelated service must work through configuration and a skill. Reconsider this boundary if the existing runtime cannot surface required account selection, evidence or acceptable response time. See [Home ownership](home-agent.md#add-a-capability-without-editing-postie).

## Phone and Mac observations

**13 December 2026 · Mac microphone and echo.** The original engagement recorded eight spoken replies. An arrival coincided with the listening state and never reached the model. Two face losses interrupted listening. A ten-second deadline ended another attempt. The event log stores state transitions without dialogue or audio, so it cannot establish the exact wording or intent.

The direct-input build kept samples flowing but picked up its own voice. The final [speaker test](../.agents/skills/verify-postie/features/phone.md#speaker-echo) played a 3.56-second Sulafat WAV twice through the laptop. Recognition returned eight nonempty callbacks on the first pass and zero with a timed playback reference. Callbacks can include partial transcripts. In a separate live session the revised app started playback 5.27 seconds after detecting arrival. A new voice turn interrupted the next visual offer during inference. A later 8.96-second reply reached idle, followed by six seconds of quiet before the next speech input. The app logged 48 kHz capture through these transitions. This is a short observation. Overlap with a human speaker and other audio routes need further trials.

**13 December 2026 · Google ADC.** The live bridge used the global endpoint for `gemini-4-hydrogen` and `gemini-3.8-flash-tts`. An astronaut portrait prompted a question about a mission. The model recalled the question from the supplied previous line. The two bridge requests including audio took 6.80 and 4.47 seconds. The voice was Sulafat at 24 kHz mono. These tests used a public sample image. [M2](acceptance.md#current-milestone) records the separate live microphone test. Hermes remains the stateful household test runtime.

**13 December 2026 · Earlier simulator evidence.** Hermes 0.20.4 used OpenAI Codex `gpt-6.3-astra`. Apple Vision initially failed to create the default inference context on the simulator. Selecting CPU execution there enabled detection on a scikit-image astronaut portrait. Repeating that observation triggered one JPEG request. Postie entered its speaking state after 6.69 seconds and asked about a mission patch. A second run reached speech after 5.63 seconds and asked about space travel. Both received the speech completion callback. A typed question about a ripe lemon displayed “Yellow” with 1.59 seconds in the bridge on the final run.

A direct bridge control with a generated grocery note and no listener returned silence on arrival. On request the model read the note, then answered “It was oat milk!” with the previous answer supplied and no second image. The first follow-up probe accidentally supplied the silent response and failed. This checks immediate dialogue only. That trial left the signed phone, moving faces, LAN, microphone, audible timing and household actions untested. See the [phone recipe](../.agents/skills/verify-postie/features/phone.md).

## Event-driven design review

**Verdict.** Home Assistant Core owns household events and actions. The playback device tracks what was actually said and when to speak. The Pi experiments below use Mac playback. Keep the [assistant runtime replaceable](#how-replaceable-is-hermes). Use Hermes for experiments that require retrieval and skill editing. Test small interactions with one model call first. [How the Home agent follows a topic](home-agent.md) explains how these roles fit together. The physical robot still needs the live connection between them.

Two designs can react to an arrival. In the first, Hermes subscribes to the presence sensor and decides when to speak. In the second, Postie tracks visibility while Home Assistant dispatches selected work to Hermes. Choose the second. A departure must still cancel a pending greeting while an image request is in flight.

[Home Assistant Core](https://contributors.home-assistant.io/architecture/core/) already stores entity state and publishes changes. Its [automations](https://www.home-assistant.io/docs/automation/basics/) support triggers, conditions and actions. The [Hermes gateway](https://hermesagent.com/docs/user-guide/messaging/homeassistant) can consume filtered state changes. Its documented reply path creates a notification. Audible conversation still needs a voice integration.

| Priority | Review finding | Design correction and proof |
| --- | --- | --- |
| High | An arrival followed one second later by a departure produced only the arrival through the default Hermes 0.20.4 filter. A late reply could reach an empty desk. | Send loss, mute and stop directly to the host. [E1](acceptance.md#event-experiments) compares the default 30-second per-entity cooldown with zero. A faster gateway alone cannot cancel playing audio. |
| High | Visibility alone cannot distinguish a previous visitor's result from the current one. The [shopping trial](../Home/assist_trial.py) starts its simulated visit after inference. | Tag each request with its session, visit and turn. Filter results in Home Assistant. Recheck eligibility just before speech. [E2](acceptance.md#event-experiments) covers a delayed result and a valid control. |
| High | The same accepted result produced two candidate events. Repeating a list add can also duplicate an item. | Consume the opening prompt once in [Visits](../Home/postie_home/visits.py). Give Home Assistant the only list write. Read the list before retrying an uncertain write. [C3](acceptance.md#regression-checks) remains open for automatic recovery. |
| Medium | Launching a new Hermes process for every note took seconds. A user may leave before Postie responds. | Prepare the possible offer from known state. Compare a persistent session with a fresh process on the same input before committing to a voice stack. |

The eligibility rule covers proactive openings. A user answering a question starts a new conversational turn. A reply to that turn need not consume a second greeting. If the user interrupts, stop playback and invalidate the previous turn. The current replay can suppress a pending line. Active playback cancellation still needs an audio test.

## What the event experiment proves

The [verification script](../.agents/skills/verify-postie/scripts/visit_events.py) starts two temporary automations in Home Assistant Core. Its sensor and event names are local to the experiment. They describe the proposed contract. They are not deployed entities.

```mermaid
sequenceDiagram
    participant P as Simulated Pi and host
    participant A as Home Assistant
    participant H as Hermes with OpenAI
    participant G as Postie greeting replay
    P->>A: Desk occupied, visit 1
    A->>H: Request via test driver, visit 1
    P->>A: Desk empty, then occupied for visit 2
    H-->>A: Result for visit 1 via test driver
    Note over A: Discard old result even though desk is occupied
    A->>H: Request via test driver, visit 2
    H-->>A: Result for visit 2 via test driver
    A->>G: Candidate for current visit
    G->>G: Print one offer
    A->>G: Same candidate repeated
    G->>G: Remain silent
```

| Signal | Producer and meaning | Consumer |
| --- | --- | --- |
| `binary_sensor.postie_desk` | The test publishes occupancy plus `session`, `visit` and `turn`. | An off-to-on transition triggers `postie_request`. |
| `postie_request` | The automation copies the three fields at arrival. | The driver associates the image decision with that original request. |
| `postie_result` | The driver returns the original fields with `action` and `item`. | The automation requires an occupied desk, matching fields and an `add` decision. |
| `postie_offer` | The automation emits the item, session, visit and turn for each match. | The driver observes candidates and replays greeting eligibility separately. A real bridge must carry the original fields through the final check. |

**Observed with Hermes 0.20.4, OpenAI Codex and Home Assistant Core 2026.12.2.** The [live event check](../.agents/skills/verify-postie/features/late-reply.md) returned oat milk on both images in 12.57 and 12.60 seconds. The test held the first result until visit 2. It rejected stale visits, sessions, turns, a skip and an empty desk. The repeated valid result reached the candidate stage twice. The host replay printed one line.

The test compresses visit timing. It injects the mismatched session, turn and skip cases. The gateway diagnostic uses an isolated adapter with a mock receiver and clock. Neither test exercises the complete Pi, gateway and audio path. Only [the shopping trial](#1-what-ran) changes a list.

**When to reconsider.** If a persistent assistant still misses the interaction window, compare a streaming provider on the same tasks. Test [LiveKit turn detection and interruptions](https://docs.livekit.io/agents/logic/turns/) against the simpler voice path. Adopt it if it improves actual interruptions and response timing. Keep conversations, task execution and memory in the existing services.

## 1. What ran

The [live experiment](../Home/assist_trial.py) exercises an entire task without waiting for a finished robot. Each test card is an 840 × 350 PNG. The text prompt describes the decision to make. Only the image contains the grocery clue.

```mermaid
sequenceDiagram
    participant T as Postie trial on Mac
    participant H as Hermes Agent
    participant O as Hosted OpenAI model
    participant A as Home Assistant Core
    participant V as Simulated visit
    T->>H: Household note image
    H->>O: Vision request via Codex account
    O-->>H: Grocery decision
    H-->>T: add or skip, item
    opt add
      T->>A: conversation.process with built-in English agent
    end
    T->>A: todo.get_items
    A-->>T: Incomplete items
    V->>T: Arrival and current visibility
    T-->>V: Printed prompt once or silence
```

| Test card | Hermes decision | Independent check | First run | Repeat |
| --- | --- | --- | --- | --- |
| Ran out of milk made from oats, please get more | Add oat milk | One incomplete item in Home Assistant | 16.84 s | 12.90 s |
| Already bought the milk, no more needed | Skip | The list still contains exactly one item | 11.69 s | 13.39 s |

The design review repeated this test. The add took 12.06 seconds and the skip took 13.38 seconds. Both left one open item.

These are Hermes CLI wall times from successful Mac runs with Hermes 0.20.4 configured for `openai-codex` and `gpt-6.3-astra`. They include client startup, image processing and network time. They do not establish typical model latency. The account is configured on the host through [Hermes provider settings](https://hermesagent.com/docs/integrations/providers). No local model runs on the Mac.

After the two calls a fresh synthetic visit printed “Hi! Want to check the shopping list?” once. Mute and expiry each suppressed it. A built-in check-off command left zero open items. Core 2026.12.2 ran in process with a temporary configuration, real conversation and shopping list integrations, and a stubbed HTTP listener. The image test used a real hosted model. The physical camera, spoken dialogue, durable task storage, a long-lived agent session and the network link between services remain untested.

**Design consequence.** Keep visit handling responsive while the assistant works. Known list state saves an image call. It cannot tell us when to interrupt. Compare a persistent session with a fresh process on the same images. Cancel stale speech even if the task finished.

### When to offer help

On 13 December 2026 we ran eight independent text requests through Hermes 0.20.4 with `openai-codex` configured for `gpt-6.3-astra`. Each described one visible person, oat milk on the shared list and no previous offer this visit. We supplied only the scene so far and asked for `speak`, `wait` or `skip` and one observable reason.

| Scene described in text | “Want to check the shopping list before you head out?” | “Hi! Want to check the shopping list?” |
| --- | --- | --- |
| Just sat down | Wait, 13.76 s | Wait, 11.45 s |
| Talking on the phone | Wait, 12.52 s | Untested |
| Ends the call, puts phone down and looks toward Postie | Untested | Speak, 11.82 s |
| Same, also opens a grocery bag | Speak, 12.61 s | Speak, 13.70 s |
| Bag scene with an earlier request to leave groceries alone today | Skip, 12.86 s | Untested |
| Bag scene followed by resuming the call | Wait, 12.46 s | Untested |

The generic offer drew a “speak” decision even without the bag. The reason mentioned the end of the call and the person's attention. It gave no reason to discuss groceries. [The proposed design](software-architecture.md#how-to-decide) asks for both judgments separately. Test whether that actually improves the experience.

Each cell is one fresh CLI call timed end to end. These are hypothetical alternatives, not a running dialogue. We supplied the earlier dismissal in the prompt. No camera, automatic memory retrieval, live household state, audio or human ratings were involved. The results cannot establish that the timing was welcome or that a different prompt caused a different choice.

### Finding a topic without a chat window

On 13 December 2026, the [topic trial](../Home/README.md#try-two-topics-and-a-new-skill) compared four decisions with the grocery skill against the same four plus two library decisions in the extended configuration. Both used the same Python code. Home Assistant Core 2026.12.2 received synthetic inputs. Each decision used a fresh Hermes 0.20.4 agent, a temporary session database and live OpenAI inference through `openai-codex` with `gpt-6.3-astra`.

| Input | Observed result | Extended run |
| --- | --- | --- |
| Milk empty, then tea empty | Two deferred candidates with the matching household preferences. List stayed empty. | 5.03 s and 5.39 s |
| Library pickup email | Matched North Library to Maple Desk and deferred. | 4.76 s |
| “Add the usual” without a preceding question | Asked whether the person meant barista oat milk, jasmine tea or both. List stayed empty. | 5.08 s |
| Same words after a milk question | Proposed barista oat milk. Home Assistant added it. Readback showed exactly one item. | 4.32 s |
| “Which counter do I go to?” after a library question | Answered Maple Desk. List still held only barista oat milk. | 4.44 s |

The harness required a skill read and a session search. The model chose what to load. It opened both skills for two grocery turns, so measure unnecessary lookups as the catalog grows. Times cover the agent turn, excluding process startup and list execution. All ten decisions matched the examples. We supplied prior messages and the last question in text. This checks retrieval and selection. Automatic memory formation, real playback tracking, a running gateway and scaling remain untested.

### Learning from a correction

On 13 December 2026 the [skill improvement trial](../Home/README.md#try-recursive-skill-improvement) used Hermes 0.20.4 and live OpenAI `gpt-6.3-astra` through `openai-codex`. We supplied two fictional household corrections, prior messages and expected outcomes. The editor received one example at a time. A separate Python test compared the action and value exactly. Each decision ran in a fresh profile.

| Test | Before | After | Observation |
| --- | --- | --- | --- |
| Restock | 2/3 unseen | 3/3 unseen | A correction about milk transferred to jasmine tea. A different tea on the list still left a reminder open. |
| Library | 2/3 unseen | 3/3 unseen | A collected hold at a different branch was skipped. A different hold number still required pickup. |
| Editing procedure | 3/3 unseen | 3/3 unseen | Both editors fixed the same library skill. The original editor stayed selected. |

Both task revisions also fixed their teaching examples, excluded from these counts. The [editing skill](../Home/topic_trial/improve/SKILL.md) revised itself to specify an exception, preserve the default and test a near miss. **The trial demonstrated task improvement. It did not establish a gain in editing ability.** The original editor already reached the maximum score. The library comparison reused the same three cases for both editors. It adds no independent test cases.

The first round took about 185 seconds for 24 agent turns including startup. A seven-turn follow-up with temporary Home Assistant Core 2026.12.2 took about 54 seconds. Postie clarified an ambiguous request, added one barista oat milk item, skipped a repeated observation given the real list readback and answered Maple Desk without changing the list. Rerunning all eight examples took about 52 seconds. All passed and the selected skills were byte-identical. This shows retention across fresh profiles using explicit files. It does not measure months of learning.

Keep this work off the live conversation path. The [next comparison](home-agent.md#recursive-skill-improvement) needs harder tasks across more domains, repeated independent trials and fresh cases. The robot, microphones, household inbox and normal Hermes profile were outside the test.

### How replaceable is Hermes?

**Decision · 13 December 2026.** Use Hermes alone for the next stateful prototype. Keep Freehand in verification as a comparison. Avoid making the robot depend on two runtimes. For a short reply where Postie already has the relevant context, start with a single model call. The [topic trial](../Home/README.md#compare-runtimes) can switch with one flag. No additional router, scheduler or memory service is needed to make this choice.

We compared the same six decisions on the Mac using hosted OpenAI `gpt-6.3-astra`, temporary Core 2026.12.2 and synthetic household events. A second scenario loaded the saved Hermes revisions and repeated the milk observation after the write. All paths clarified the ambiguous reply, added barista oat milk once, returned Maple Desk and skipped the extra reminder when tested.

| Runtime and context | Six decisions | With learned procedures and a seventh decision |
| --- | ---: | ---: |
| Hermes 0.20.4 with skill lookup and history search | 37.3 s | 51.6 s |
| Hermes 0.20.4 with all context in the request | 19.4 s | 23.1 s |
| Freehand 0.1.2 with the same request | 13.5 s | 16.0 s |

Times cover each complete test including fresh client startup per turn and list verification. One run per cell. A repeat of the first cell took 35.5 s and reported two model calls per turn. In both inline runs each turn used one call and no tools. The [shared task](../Home/topic_trial/short_prompt.py) contained 195 words of instructions including both skill bodies, or 258 with the revisions, plus four facts and the turn. Each runtime added its own system instructions. Freehand ran with the Hermes interpreter path set to a nonexistent file.

Removing mandatory lookups saved more time here than changing the client. Even the Hermes inline run spent about 7.8 s of its 19.4 s outside the measured agent turns. These are small cold runs. They measure feedback time for a developer running this test, not engineering hours or the latency of a warm voice session. [Microsoft's Freehand research](https://arxiv.org/abs/2612.02442v2) motivates testing how much procedure to prescribe. Our experiment did not test its autonomous tool use or context management.

| Dependency | Current risk and decision |
| --- | --- |
| Events, list writes, device and speech | Low. The runtime proposes an action and value. The existing host and Core keep event IDs, actual effects and eligibility. The gateway diagnostic still missed a rapid departure. Keep loss on the direct path. |
| Conversation and vision | Moderate. [Hermes internals](../Home/topic_trial/recall.py) include `AIAgent`, `SessionDB`, tool traces and profile setup. The separate [image trial](../Home/assist_trial.py) launches the Hermes CLI. Only the text decision path was switched. Keep named tool checks in capability tests. |
| Lasting memory, pending commitments and learning | Both runtimes can revise Markdown. The [recursive editing trial](#learning-from-a-correction) uses Hermes `skill_manage`. Real family history, job scheduling and recovery of open tasks still have no migration evidence. Keep corrections and task references exportable alongside their source and time. Treat runtime indexes as rebuildable. |

### Memory and editing after a restart

The short-prompt comparison gave the model four facts. The [restart trial](../.agents/skills/verify-postie/scripts/restart_trial.py) instead asks each assistant to remember randomly labeled milk and tea, then replace the milk preference. Every turn starts a new process. The same “add the usual” follows a milk question and an unrelated library and tea notice. The test checks the written notes, recovers the old and new labels and verifies a single write against temporary Home Assistant Core. It never supplies the product label in a recall request.

We tested the installed Hermes 0.20.4 and Freehand 0.1.2 on the same hosted OpenAI model. The [two adapters](../.agents/skills/verify-postie/scripts/household_turn.py) give the runtimes different means to do the work. Hermes loads its [memory snapshot](https://hermesagent.com/docs/user-guide/features/memory) and exposes its memory and skill tools. Freehand gets a directory convention and its shell. Only the Markdown notes and two skill files cross the boundary. A successful handoff says nothing about migrating session indexes or pending work.

**Observed in two rounds.** We reversed the starting order in round two. Each runtime executed 18 turns with files it created and six with files from the other runtime. Each column counts actual turns, including failures. Medians include startup. These are repeated checks of one scenario.

| Measure | Hermes | Freehand |
| --- | ---: | ---: |
| Restart and handoff checks | 24/24 | 22/24 |
| Median seconds per turn | 5.49 | 8.04 |
| Model calls for those 24 turns | 56 | 72 |
| Median seconds per read-only turn | 5.21 | 7.64 |
| Model calls per read-only turn | 2 | 3 |

The corrected product survived all four handoffs. Each list contained exactly one correct item. All four skill edits changed the intended file. Freehand twice deferred a tea reminder it should have skipped after learning the rule on milk. Both edits referred to spares in memory, while the stock event carried the spares. Hermes interpreted the same transferred files correctly. A test helper change interrupted the first Freehand-to-Hermes transfer. We restored the recorded Markdown verbatim and counted only the three new live handoff turns from that recovery. The original failed tea decision still counts.

**Wording check.** We replayed the two Freehand edits in fresh processes. Both original versions again missed the matching tea spare. We changed only “spares in memory” to “spares in the current event” in temporary copies. Both copies skipped the correct reminder and preserved the unrelated reminder. We reversed the order for the second pair. These were diagnostic retries on seen cases. The original scores stand. Require each procedure to say where current facts come from.

**What this buys us.** Hermes already supplies note loading and targeted tools. The tested read path used fewer model calls and avoids writing file discovery instructions for the model. Freehand needed only a CLI and a file convention to perform these same operations. It remains a credible fallback. We measured no engineering hours saved. Hermes integration depends on internal Python APIs, so keep those details in the adapter. The extra comparison scripts are verification tools only. Neither handoff established an advantage in recursive improvement.

**Archive check.** In a separate [1,000-message experiment](../.agents/skills/verify-postie/scripts/history_trial.py) both answered three of three correctly. They found a corrected tag despite similar records, matched “collapsible seats for outdoor lunches” to folding picnic chairs and returned unknown for a missing branch and activity combination. Hermes queried 100 synthetic sessions. Freehand searched a 58,665-character file. The histories were supplied to storage by the test. This checks retrieval from one artificial archive. It cannot establish sustained memory quality, automatic retention or scale.

**Capacity check.** In a temporary Hermes `MemoryStore` with defaults, repeated 64-character sample entries filled the household notes to 2,141 of 2,200 characters. The next add was declined. The user notes reached 1,337 of 1,375 before a refusal. These configurable limits apply to the notes loaded into a session. Searchable history is separate. No automatic consolidation was tested.

**Reopen the choice** when a warm voice test can compare time to the first useful word, correction accuracy and cancellation after departure using both clients. If the simpler client preserves these outcomes with lower maintenance or latency, choose it. Repeat on the future household model. These trials used explicit corrections, synthetic inputs and a simulated listener. They cannot settle the choice for a live family or a different model.

## 2. What to reuse

| Component | Use now | Limit or next test |
| --- | --- | --- |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | Existing assistant with model providers and tool support. One image turn works through its CLI. | Try its [session API](https://hermesagent.com/docs/user-guide/features/api-server) for follow-ups. Evaluate [memory](https://hermesagent.com/docs/user-guide/features/memory), [skills](https://hermesagent.com/docs/user-guide/features/skills) and [scheduled tasks](https://hermesagent.com/docs/user-guide/features/cron) before implementing equivalents. |
| [Home Assistant Assist](https://www.home-assistant.io/voice_control/) | Native [shopping list](https://www.home-assistant.io/integrations/shopping_list/) and [to-do actions](https://www.home-assistant.io/integrations/todo/). It owns list state. | Prefer a standard service call for a known operation. Test the [Hermes integration](https://hermesagent.com/docs/user-guide/messaging/homeassistant) over a real WebSocket before building a permanent bridge. Keep one writer for each action. |
| [OpenClaw](https://docs.openclaw.ai/automation/cron-jobs/how-it-works) | Alternative personal assistant with native automations. | Compare on the same two cards and a follow-up if Hermes cannot deliver the needed timing or tools. Running two assistants and two schedulers would complicate the first measurement. |
| [OpenCV](../Hardware/Controls/Stationary/postie.py), SSH and macOS `say` | Reuse the existing face detector, paired Pi transport and playback. | Measure stills, a clip and speech over a real session. Use the [Reachy Mini conversation app](https://github.com/pollen-robotics/reachy_mini_conversation_app) as a reference for embodied interaction. Postie has different actuators. |
| [Pydantic AI](../Home/postie_home/agent.py) | Keep the small, independent typed OpenAI and Gemini comparison. Pydantic also validates visit events. | No plan to build the product's assistant on this experiment or add LangGraph. Reconsider orchestration libraries only after identifying a capability missing from existing assistants. |

**Two limits found in the native list test.** Repeating the same add command created duplicate open items. “What's on my shopping list?” returned an error in the tested English configuration, while `todo.get_items` returned the right list. Read service state to check uncertain writes. Do not rely on matching a success phrase. A future shared reminder can use [Local Calendar](https://www.home-assistant.io/integrations/local_calendar/) or one Hermes job according to who owns delivery.

**Voice.** The current physical demo speaks fixed text. Try a real hosted voice interaction next. [Assist Satellite](https://www.home-assistant.io/integrations/assist_satellite/) already models announcements and questions on supported devices. Postie has no Assist Satellite integration yet.

## 3. Why ROS 2 is a separate decision

**Today** the only motion code is [one supervised pulse](../Hardware/Controls/drive.py). The wheels are not needed to test a greeting. ROS would introduce another installation, lifecycle, discovery and hardware integration task before it solves a current problem. We have not benchmarked ROS on this Pi. The decision is based on workload and integration cost.

**Adoption trigger** — when a supervised real chassis has measured encoder direction, counts per turn, wheel geometry and stop behavior, and we need odometry, simulation or a second motion consumer, prototype **ROS 2 Lyrical Luth** on a separate Linux target. [Lyrical is an LTS release through May 2031](https://github.com/ros2/ros2_documentation/blob/lyrical/source/Releases/Release-Lyrical-Luth.rst). Its [supported platforms](https://github.com/ros2/ros2_documentation/blob/lyrical/source/Releases/lyrical/supported-platforms.rst) include Ubuntu 26.04 on arm64 and amd64 at Tier 1. The existing Raspberry Pi OS installation is a different environment. Recheck platform and dependency availability at adoption.

| ROS component | Responsibility | Verification before hardware |
| --- | --- | --- |
| URDF, `robot_state_publisher` and RViz | Describe `base_link`, two wheel joints and the camera transform from measured geometry | Confirm axes, radius, separation and positive rotation against the physical chassis |
| `ros2_control` controller manager and [DiffBot example](https://control.ros.org/lyrical/doc/ros2_control_demos/example_2/doc/userdoc.html) | Start with mock joints. Reuse the hardware interface pattern for two velocity outputs and measured position or velocity feedback | Simulate straight travel, opposing wheel speeds, stale commands and activation after a fault |
| [`diff_drive_controller`](https://control.ros.org/lyrical/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html) | Convert stamped body velocity to wheel references and encoder feedback to odometry. One publisher owns the odometry transform. | Compare odometry to independent measurements, check limits and command timeout |
| Postie hardware adapter | Convert between joint units and calibrated encoder readings. Keep the motor controller and watchdog physically local. | Disconnect the link and stall the host with wheels raised. Require measured stop and explicit rearming. |

Keep ROS and hardware control co-located on a suitable robot-side controller when possible. A remote ROS experiment must use a bounded link to a local supervisor. The existing CLI pulse program is unsuitable as a continuous hardware interface. Never run two writers against the HAT. Model text cannot command ROS, publish velocity or feed a watchdog. The LAN is outside the fast feedback loop.

[Nav2](https://github.com/ros-navigation/navigation2) waits for a real floor-navigation requirement, localization, obstacle and drop detection, and validated stopping. Encoder odometry alone cannot detect a desk edge. No autonomous desktop driving is proposed.

## 4. Integrating the real robot

Keep event framing and media transfer independent. [The event validator](../Home/postie_home/visits.py) accepts ordered version 1 events up to 512 bytes. Use SSH without a pseudo-terminal for a machine stream, with diagnostics on stderr. Malformed input or a sequence gap closes the session. A duplicate sequence or another session’s message is ignored. Construct the next one with `armed=False` until the Pi confirms observed absence. Continue capture updates and cancellation while waiting on the assistant. See the [device contract](software-architecture.md#first-interface-to-implement).

For the first real camera test, photograph the two test notes on the desk. Associate each image with the active visit and capture time. Measure time to first useful output with the USB camera on Pi 3B and Hermes on the Mac. Compare the model decision with the resulting list. Then try a voice follow-up in the same session. Give stop and visibility changes priority over delayed output.

**Future hardware.** When a suitable home computer is available, evaluate a [self-hosted model endpoint in Hermes](https://hermesagent.com/docs/integrations/providers) and [local speech through Wyoming](https://www.home-assistant.io/integrations/wyoming/). Use the same tasks to qualify offline operation then. There is no reason to run a local LLM on the current Mac.

**Rollback.** Exit the experiment. The temporary Home Assistant list disappears. The [First hello launcher](../Hardware/Controls/Stationary/Start%20Postie.command), motor fixture and immutable `v44B.15` files remain independent. Hermes account selection persists separately in the user's local configuration.
