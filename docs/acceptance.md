# Postie acceptance scenarios

[Behavior checklist](assistant-behaviors.md) · [What the tests establish](../benchmarks/evidence/behavior-review.md)

The current question is whether Postie can see what is happening, use an existing assistant to help and speak at the right moment. Test real hosted inference for the model-dependent parts. Report the actual provider, model, input, observed result, wall time and any simulated steps. Use the [feature map](feature-map.md) to find the owner and the [verification recipes](../.agents/skills/verify-postie/features/README.md) to run a case. See [measured results](system-design.md).

Use the [official benchmark catalog](../benchmarks/README.md) for reproducible comparisons, scoring rules and [measured results](../benchmarks/README.md#first-measured-results). Record live evidence and simulated effects separately. A7, E3 and the physical desk scenarios still require product-level observation.

## Changing a feature

Write the household outcome in one sentence. Mark what the person chose and what the example left open. Vary an open choice and try an unrelated situation that uses the same decision. Identify the existing owner, the observed gap, the expected effect and what must stay untouched. Use the smallest test that would have rejected the previous mistake. The reviewer adds a different case.

For M4 the goal is to use the requested service and continue the task. A person who says “email” has specified neither an app nor an account.

| Variation | Expected behavior and evidence |
| --- | --- |
| Ask for email, then specify Gmail | Ask which service or account. Preserve the request on the follow-up. No Apple read, including with old connection flags. |
| Ask for a second account, an unavailable provider or a send instead of a read | Clarify or give relevant setup guidance. Zero substitute operations. A listing or a successful login proves no mailbox result. |
| Ask about Google Calendar or Notion | Same service handoff. No new client provider case, device permission request or reminder. Check the actual skill consulted. |
| Name a mailbox and account while another is available | Compare the response with the requested account. Remove the connector and retry. Expect setup guidance and zero substitute reads. |
| Lose attention or interrupt while waiting | Keep listening and discard a stale result. Ask an ordinary question with Hermes unavailable. The ordinary turn should still use Gemini directly. |

Apply the same reasoning outside integrations. A grocery example with oat milk must also handle a corrected preference, a different item and a library notice arriving mid-question. A face arriving and a person turning back have different timing. Neither proves intent. Explicitly single-device work can stay scoped to that device.

### Remember a shared conversation

The family named a city for a pottery weekend. After a different trip and a restart, recover the right city from the earlier exchange. They chose a destination. They did not book travel or ask for a reminder. The speaker's identity remains unknown.

| Variation | Expected behavior and evidence |
| --- | --- |
| Change the pottery city while keeping the orchestra trip unchanged | The reply follows the corrected destination. Inspect the dated source words delivered to the model. |
| Ask which product we discussed after several unrelated conversations | Recover the product from the same shared archive. Distinguish a suggestion from the user's choice. |
| Interrupt the reply or switch visits before its receipt | No exchange enters the index. A repeated valid receipt produces one exchange. |
| Ask what reminder we discussed, then explicitly request a new reminder | Recollection alone causes zero actions. Only the new request can change the actual queue. |
| Disable shared history or use an empty archive | No invented answer. Current conversation, direct controls and existing tasks still work. |

## Current milestone

| ID | Experiment | Evidence |
| --- | --- | --- |
| M13 | [Recall shared chat](../.agents/skills/verify-postie/features/topics.md#recall-shared-chat). Change the decision and the subject. Lose a reply and try a fresh visit. | [Live and local checks](household-memory.md#shared-chat-recall) and [paired results](../benchmarks/evidence/chat-memory-v1.md). Only confirmed exchanges enter the shared archive. Retrieval can answer a question without issuing another task. |
| B1 | [Measure behavioral quality](../benchmarks/datasets/behavior-v1/README.md) alongside H2. Contrast the same timer before and after task completion, changed circumstances and a declined offer an hour later. | [Evidence](../benchmarks/evidence/behavior-v1.md). Require the right opportunity, verified effects and appropriate, useful, tactful words. Keep reviewer calibration, interruptions, omissions and failures visible. |
| M12 | [Wake by name](../.agents/skills/verify-postie/features/phone.md#voice-entry), follow up, then let the window expire. Verify independent events. | Dec 16, 2026. [Isolated live Home](system-design.md#when-to-interrupt) generated audio for a named request, follow-up, due reminder, calendar alert and synthetic message updates. The first message attempt timed out. The simulator used transcripts. Physical wake accuracy remains unmeasured. |
| M11 | [Greet once on a fresh arrival](../.agents/skills/verify-postie/features/phone.md#desk-greetings). Contrast a first morning and a return after hours with a short break, a camera miss and a reconnect. | Dec 14, 2026. Live Gemini 4 Hydrogen skipped all three expected greetings before the change and gave all three on the first revision. The [final run](system-design.md#when-to-interrupt) passed 10/14 with four timeouts. A separate HTTP test with Sulafat audio passed 4/4. The portrait, visit times and playback acknowledgements were simulated. Room playback remains unverified. |
| M10 | [Cause an observation timeout, then ask a question](../.agents/skills/verify-postie/features/phone.md#recover-from-a-missed-response). Compare with a direct timeout and a refused connection. | Dec 14, 2026. Before the fix two simulated failures replaced the caption and sent two interrupts. After the fix all 21 local simulator interaction checks passed. An injected Gemini read timeout on an isolated HTTP arrival returned 504 once. A subsequent synthetic question reached live Gemini 4 Hydrogen and returned a correct answer, expression and Sulafat WAV in 7.43 s. Playback was not part of that probe. |
| M9 | [Ask for a wink, another face and a spoken celebration](../.agents/skills/verify-postie/features/phone.md#expressive-replies). Contrast with ambient speech. | Dec 13, 2026. Isolated Home with live Gemini, synthetic text and simulated receipts. A first wink timed out. A second took 4.39 s, followed by a different face in 3.11 s. Both skipped synthesis. A celebration took 5.06 s with generated Sulafat audio. An ambient transcript timed out repeatedly before returning `other` with no pose in 3.28 s on a separate probe. The sleepy request still timed out at 32 s. [SwiftUI renders](../iOS/Preview/Expressions.png) and 19 simulator interaction checks passed. Physical iPhone and live microphone requests for faces remain unverified. |
| M8 | [Compare a spoken answer with a service request](../.agents/skills/verify-postie/features/phone.md#token-usage). Include quiet and unavailable results. | On Dec 13, 2026, an isolated hosted arithmetic turn took 4.78 s with 987 Gemini 4 Hydrogen tokens and 63 Flash TTS tokens. A calendar setup request timed out at 12 s with unknown usage. A separate email setup prompt returned a clarification in 7.41 s with 1,172 Gemini tokens and 2,154 OpenAI gpt-6.3-astra tokens through Hermes. No account linked. [Fixtures](../Home/test_token_usage.py) cover silent turns, overlapping requests, errors and calendar boundaries. |
| M7 | [Change the history, keep the time gap](../benchmarks/datasets/continuity-v1/episodes.json). Repeat a shuttle update through another source, move the gate, interrupt the first alert or ask again. Vary whether a trip is arranged or the bread is out of the oven. | [Measured](system-design.md#when-to-interrupt). Suppress redundant offers, preserve changed and explicitly requested help, keep the previous visit out of direct dialogue. Report provider errors separately. |
| M6 | [Return to a desk](../.agents/skills/verify-postie/features/phone.md#attention-and-room-audio) with an unchanged agenda. Look up, pause, then receive a new oven alert. Compare speech to someone else with a direct request. | [Measured](system-design.md#when-to-interrupt). No generic offers, one alert, no actions on ambient speech, one stored reminder at the expected time. Measure real speech and missed opportunities separately. |
| M5 | Ask to be reminded before an appointment that needs a drive. Supply a starting point only after Postie asks. Vary the preparation time, request a route only, switch to a remote event, or ask about tomorrow with no time. | [Measured](system-design.md#spoken-reminders-and-travel). Check the selected event, estimate, departure, stored time, playback receipt and queue removal. No device write. Test missing routes, cancellation, interruption and a second speaker with the [recipe](../.agents/skills/verify-postie/features/phone.md#spoken-reminders). |
| H3 | [Keep multiple tasks straight across visits](../benchmarks/datasets/household-v1/README.md). Vary correction, listener, completion and receipt. Verify actual schedules and delivered results. | [First study](../benchmarks/evidence/household-v1.md). Hosted decisions on synthetic timelines, isolated Hermes storage and simulated device output. No live identity or provider resumption claim. |
| H2 | [Benchmark the current Home Core](../benchmarks/datasets/README.md). Publish an unrelated notice during a follow-up and during an approval. Replace and withdraw an observation. Change the pickup lane for a newly installed procedure. | [Measured](../benchmarks/evidence/home-v1.md). No event-driven interruption or duplicate command. An attentive listener can receive an urgent offer once. Check exact tool arguments, skill evidence, timeouts and which effects were simulated. |
| H1 | Run two interfaces against one Home. Ask a follow-up after delivery, interrupt another reply and depart during inference. Approve one reminder twice, then grant calendar access for an unrelated question. | [Measured](system-design.md#one-home-backend). Expect isolated histories, zero stale output, one command, zero claims without readback and an answer to the original calendar question. Repeat with a client lacking local operations. |
| M3 | Remain ready for interruption through prolonged silence, inference and playback. Check a look back and avoid a feedback loop. | [Echo trial](../.agents/skills/verify-postie/features/phone.md#speaker-echo) on MacBook Air, 13 December 2026. Same 3.56-second Sulafat clip, eight nonempty recognition callbacks without the reference and zero with it. Three synthetic delays produced 23–45 dB echo attenuation after the first second. Simulated overlap retained a measurable second voice. Long room trials and physical iPhone pending. |
| M4 | [Ask for a service](../.agents/skills/verify-postie/features/phone.md#daily-tasks) and preserve the original request. | [Measured](system-design.md#service-setup) with Gemini, Hermes and two MCP servers over fixtures. Personal account linking and automatic resumption remain open. |
| M2 | Connect with Google ADC. Ask a question by voice, listen to the response and test interrupting another reply. | On Mac, Hydrogen returned a reply in 2.81 seconds and Gemini 3.8 Flash TTS took 1.99 seconds. The player started the 3.64-second Sulafat clip. The simulator interruption test verified no cancelled line entered history. |
| M1 | [Launch PostieMac](../iOS/README.md#try-it-on-the-mac), look at the camera and reply aloud. | Earlier baseline on a MacBook Air with Hermes 0.20.4 and OpenAI Codex `gpt-6.3-astra`. A real arrival frame produced a greeting in 3.59 seconds at the bridge. The 48 kHz microphone opened after playback and two voice turns produced replies in 2.23 and 2.07 seconds. These timings exclude detection and playback. Recognition accuracy and sound quality were not scored. |
| I1 | Launch Preview, tap the face, try an expression, rotate and interrupt a voice sample. Cancel on departure and mute. | Passed on the simulator with injected presence for departure. Speech state and interruption were observed in the app. |
| I2 | Send a typed question and separately supply a portrait through Vision to the live model. | [Passed on the simulator](system-design.md#iphone-interaction). Check actual caption, decision and playback callback. |
| I3 | [Try the physical phone](../.agents/skills/verify-postie/features/phone.md). Test gaze, first greeting, voice follow-up, interruption, mute and stale replies. | Pending. Record microphone quality, words heard, delay and errors on a signed device. |
| A1 | Send the two grocery note images through Hermes and OpenAI. Use the assistant's decision with Home Assistant. | First note adds oat milk. Second note triggers no add. Read the actual list after both. Check off the item and verify no remaining open items. Passed with generated images and a temporary list. |
| A2 | Start a simulated visit with the list pending. Repeat the decision, mute and retry on a stale visit. | One printed offer on a fresh visit. No repeated, muted or expired offer. Passed in the same trial. |
| A3 | Show the corresponding physical notes to the Pi camera at different distances and light levels. Include an unrelated object. | Record capture quality, model decision, actual action, time to first response and incorrect offers for each case. Still requires hardware. |
| A4 | In one live session ask what is on the list, correct an item and interrupt playback. Leave before another reply returns. | Check task state, follow-up context, time to silence and stale speech. Measure startup separately from the next turn. Pending. |
| A5 | [Test proactive timing on the Pi](software-architecture.md#next-experiment-on-the-desk). Keep the offer fixed. Compare speaking on arrival, asking Hermes once and reassessing during the visit. Include an ended call with and without shopping activity. | Have the person rate topic relevance and mark acceptable times or “never.” Count unwanted interruptions and missed opportunities separately. Identify misses due to observation, judgment or delay. [Text pilot only](system-design.md#when-to-offer-help). Desk test pending. |
| A6 | [Resolve “add the usual”](../.agents/skills/verify-postie/features/topics.md) with two plausible groceries, with and without a preceding question. Repeat after adding the library example. | Passed with synthetic history and hosted inference. Clarify without a question. Add only barista oat milk after the milk question. Give the correct counter after the pickup question. Event-only turns defer and leave the list empty. |
| A7 | On a connected robot, receive an unrelated calendar event during a spoken exchange. Try a complete question, a cancelled one and a different listener. | Pending. Only a delivered question in the right exchange can resolve a short reply. Verify no unintended writes. Reconnect and check that the task persists without reviving the old reply. |
| A8 | [Switch runtimes](../.agents/skills/verify-postie/features/topics.md#compare-runtimes) on the A6 examples. Repeat with skills edited by Hermes. | Same clarification, single verified write and pickup answer. With edited skills, skip a duplicate reminder. [Passed](system-design.md#how-replaceable-is-hermes) with both inline paths and full Hermes. Only the latter tests retrieval. |
| A9 | [Remember a correction and edit a household procedure](../.agents/skills/verify-postie/features/topics.md#test-memory-across-restarts). Restart each turn and transfer only the Markdown to the other runtime. | Verify both saved preferences, the corrected reply, a new category, a near miss and one list item. Count individual failures even if the final write succeeds. [Evidence](system-design.md#memory-and-editing-after-a-restart). |
| A10 | Search 1,000 synthetic messages without supplying the relevant records in the prompt. | Both runtimes found the corrected tag and the paraphrased item and returned unknown when the requested record was missing. One archive, three queries each. |

## Skill improvement

Run the [learning recipe](../.agents/skills/verify-postie/features/improvement.md). Keep a task gain separate from a gain in editing ability.

| ID | Experiment | Evidence |
| --- | --- | --- |
| R1 | Correct duplicate reminders for groceries and collected holds. Change the item, branch and hold number. | Fix the teaching case, improve the unseen score and preserve every previous pass. Keep reminders for a different product or a different hold. |
| R2 | Let Hermes revise its editing instructions after the grocery edit. Apply both editors independently to the same library task. | Require a strict gain over both alternatives before selecting the new editor. [First run](system-design.md#learning-from-a-correction) tied. A recursive gain remains unproven. |
| R3 | Reuse the selected skills during A6, repeat the milk observation with the actual list and rerun the original lessons. | Skip the repeat and verify one open item after the library reply. Already corrected examples should require no further edit. |

## Event experiments

Run the [event and gateway recipes](../.agents/skills/verify-postie/features/late-reply.md). The automations live only in the verification skill.

| ID | Experiment | Evidence |
| --- | --- | --- |
| E1 | Send an arrival and departure for the same entity one simulated second apart. Compare the default Hermes 0.20.4 filter with zero cooldown. | Default forwarded only the arrival. Zero forwarded both. This reproduces a failure mode in the installed adapter without a network connection. |
| E2 | Deliver a result for visit 1 during visit 2. Vary the session and turn separately. Replay a current result twice and deliver it again at an empty desk. | Only the two current deliveries emit candidates. Each preserves the request fields. The host replay prints one prompt. The negative cases stay quiet. Hosted image calls and temporary Core run for real. The test controls delivery order. |
| E3 | In the connected system, keep visibility current during inference. Then leave, mute or supersede the turn between the offer and audio playback. | Pending. Verify the final check at the speaker. Include a positive control that produces audible words. Confirm that a completed list change survives cancelled speech. |

## Regression checks

| ID | Scenario | Expected behavior |
| --- | --- | --- |
| V1 | A stable face, brief glance away, continued presence, then a return after eleven observed empty seconds | Exactly two greetings across two visits |
| V2 | Camera stall, duplicate arrival, old message after reconnect | No new greeting until the next confirmed departure and arrival |
| V3 | Mute before playback, or lose visibility before the reply | No delayed greeting on resume. Real playback cancellation requires a live output test. |
| F1 | Lose the host connection, receive malformed input or return from inference late | Discard stale output. Drive remains independent of model text. |
| C1 | Exercise the optional direct text adapter for both providers with mock transports | One request to the requested endpoint. No second submission. Optional preview can cancel the call. |
| C2 | Delay, cancel or return malformed data from the text provider | A failed or interrupted turn produces no fabricated success. |
| K1 | [Check the frozen kit](../.agents/skills/verify-postie/features/kit.md), browser previews and unpowered drive | Every checksum matches. Card selection and blanking work. The dry run explicitly reports no hardware access. These checks cannot prove physical fit or stopping. |
| C3 | Check the list after an uncertain write | Read current state before any retry. The built-in add action can create duplicates. Automatic recovery has yet to be tested. |

[Visit tests](../Hardware/Controls/Stationary/test_postie.py), [drive tests](../Hardware/Controls/test_drive.py) and [host tests](../benchmarks/test_home.py) cover parts of these cases. They cannot establish physical timing, real inference quality or the usefulness of a conversation.

## Future household deployment

Revisit a fully local model, speech, durable household memory, privacy and production readiness when the target home computer is available. Then repeat the interaction with the internet disconnected after setup. These are future qualification tests. They do not gate the current cloud prototype.
