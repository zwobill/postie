# How Postie should behave around people

[Review and measured results](../benchmarks/evidence/behavior-review.md) · [Acceptance scenarios](acceptance.md) · [Feature map](feature-map.md) · [Test commands](../.agents/skills/verify-postie/features/README.md)

[B1 behavioral quality](../benchmarks/datasets/behavior-v1/README.md) exercises a subset of this inventory. [See the latest scored examples](../benchmarks/evidence/behavior-v1.md).

**A good morning at the desk.** I arrive after a night away. Postie says “Good morning!” and lets me get to work. I fetch coffee and return to silence. I say I have a ride to a meeting. She drops the travel offer. If the venue changes, she tells me what changed. When I start speaking, she yields. Later I can ask her to repeat the update.

Each row pairs a visible or audible outcome with a situation that could make the same response wrong. The evidence column identifies where to check the behavior. A test name means the scenario is exercised. See the [review](../benchmarks/evidence/behavior-review.md) for failures and for cases that can pass with the wrong words. **Open** marks an outcome without adequate product evidence. **Lab** marks work in a separate experiment. The rows are a checklist, not independent measurements of overall quality.

## Arriving and deciding when to speak

[Attention tests][attention] · [iPhone and Mac interaction tests][app] · [14-turn attention dataset][m11] · [Desk trial][desk]

| ID | What the person should experience | Evidence and limit |
| --- | --- | --- |
| A01 | A stable arrival gets noticed. One missed frame, a frozen camera or an old image does not create another visit. | App tests for entry, missed frames and stalls. Real camera error rate open. |
| A02 | The first available encounter of the local day earns one brief hello, even without news. No question to answer. | M11 `first-morning`, `next-morning`. Separate synthetic audio generation. Tone needs human review. |
| A03 | After several hours away, a brief welcome back is appropriate even if we already spoke today. | M11 `afternoon-return`, attention tests across Home restart. No fixed greeting timer. |
| A04 | Returning with coffee, a glance away, a camera flicker or reopening the app should feel like the same visit. | M11 `return`, `back-for-coffee`, `camera-flicker`. Attention tests cover reconnect and another client. The flicker clock is inaccurate. |
| A05 | Working through midnight or sitting for hours never triggers a scheduled hello. A recent conversation counts even if I just became visible. | Attention tests for midnight, continuous presence and recent answers. |
| A06 | I am on a call. Wait. If I look up shortly afterwards, reconsider. Do not greet me hours into the same visit. | Attention tests inject a wait and a look. **Open** for real busyness and late expiry. See finding 2. |
| A07 | If I start to speak, give me the floor. A sustained look, parted lips or passing by does not invite repeated small talk. | App attention edges, M6 `glance` and `parted-lips`. All scored visual turns use simulated facing. |
| A08 | The next person should get an appropriate welcome without being addressed as the last visitor. | H2 `new-visitor` checks dialogue isolation only. **Open** for person-specific timing. Home shares three timestamps across one desk. |

## Listening, interruption and recovery

[App tests][app] · [Mac room and echo checks][phone] · [Synthetic echo][echo] · [Home interfaces][interfaces]

| ID | What the person should experience | Evidence and limit |
| --- | --- | --- |
| L01 | I can speak after a long silence, during thinking or during playback. Stop ends a turn and leaves the microphone available. | M2–M3 and app preemption test. Extended unattended operation and recovery from stalled input need a room run. |
| L02 | Postie ignores her own speaker output, including delayed or partial echoes. My overlapping words still get through. | Two app echo tests, simulated room delays and a prior Mac clip. **Open** for several real voices and repeated interruptions. |
| L03 | A conversation with someone else, TV dialogue, a fragment or uncertain speech causes no answer, service call or reminder. | M6 `other-person`, `fragment` and injected addressee tests. Transcripts bypass real speech recognition. |
| L04 | I can follow up without repeating “Postie”. Postie can also contribute a useful answer to the group, then yield. Typed input still works after ignored speech. | [M6 participation](../benchmarks/evidence/participation-v1.md) tests the same answer after different speakers' questions. Actual listener attribution in noisy rooms remains open. |
| L05 | I can interrupt, say stop or change my mind during a proposal or reply. The old answer cannot start again. | App preemption, H2 `cancel`, Home interruption during synthesis. Time to audible silence unmeasured. |
| L06 | Walking away cancels pending output. A brief camera miss while I am speaking should not cut off my sentence. | App departure test, Pi loss test and [client logic](../iOS/Postie/Companion.swift). E3 live playback and speech during loss remain open. |
| L07 | Muting suppresses offers. I can still read a manual answer. Camera off leaves voice available. Backgrounding ends the visit. | App muted-visit and text receipt tests. I3 physical phone lifecycle pending. |
| L08 | A missed observation stays quiet and preserves the display. A direct timeout is distinguishable from Home being offline. My next request works. | M10, two app failure tests and an arrival timeout test. Passive samples never retry a hello themselves. |

## Conversation, memory and expression

[Core tests][core] · [App tests][app] · [Home episodes][h2] · [Expressions](../iOS/README.md#ask-for-a-face)

| ID | What the person should experience | Evidence and limit |
| --- | --- | --- |
| C01 | I can refer to what we just discussed without repeating it. An unrelated household event does not steal the topic. | H2 `follow-up`, `preserve-topic`, `preserve-approval`. The live visit stores up to eight dialogue lines. |
| C02 | Postie distinguishes an answer actually delivered from one interrupted or never displayed. Duplicate acknowledgements do not repeat it. | H1 receipt tests and H2 `undelivered`. A client receipt cannot prove the person heard it. |
| C03 | A new visitor or a second interface cannot inherit a private answer, a pending approval or a stale reply. | H2 `new-visitor`, `other-interface`, `refuse-injected-history`, `duplicate-sequence` and H1 loss. |
| C04 | “Yes” or “the usual” should attach to the right delivered question. Ask if two tasks fit. | **Lab** A6. **Open** A7 for interrupted offers, different listeners and ambiguous spoken follow-ups. |
| C05 | “What do you see?” should refer to the current scene. Distinguish evidence from a guess and accept a correction. | The [client](../iOS/Postie/Companion.swift) attaches recent photos. **Open** for a scored real visual question, correction and changed scene. |
| C06 | Answer in my language, briefly, with a natural voice and appropriate emotion. Let me finish. | [Gemini instructions](../Home/gemini.py), M2 and M9 samples. **Open** for human ratings, multilingual turns and conversational pacing. |
| C07 | A silent wink needs no speech. “Another one” should produce a visibly different face. Celebrate aloud when asked. | M9, core expression tests and app display acknowledgement. No benchmark judges whether the face fits the moment. |
| C08 | Eyes follow the person. A look back can get attention without chatter. A quiet turn should never invent a new gesture. | App eye-direction and attention tests, core face suppression. **Open** for face choice in groups and perceived eye contact. |

## Proactive help without repetition

[Continuity episodes][m7] · [Attention tests][attention] · [Household tests][facts] · [Home episodes][h2]

| ID | What the person should experience | Evidence and limit |
| --- | --- | --- |
| P01 | Nothing has changed. Do not keep offering a schedule review. Answer when I ask about the schedule myself. | M6, H2 `no-news`, attention schedule test. **Open** for a full working day. |
| P02 | A timely oven or shuttle update can interrupt once. A room with no listener should stay quiet. | H2 `no-listener`, `timely-offer` and M6 `urgent`, `same-timer`. Requested reminders have separate rules. |
| P03 | I am busy. Hold a useful update through routine checks, then reconsider on a fresh cue. Retire an irrelevant revision. | Attention tests for waiting and skipping. The model's ability to spot a real call is unmeasured. |
| P04 | A second source rephrasing a delivered update is redundant. A changed gate matters immediately. | M7 `same-trip-second-source` and `changed-gate`. Same 35-second gap. |
| P05 | If an alert was interrupted before delivery, it can still be useful. If I explicitly ask again, repeat it. | H2 `interrupted-offer`, M7 `interrupted-before-playback` and `explicit-repeat`. |
| P06 | “I already took it out” silences the bread timer. “It’s still baking” keeps it useful. | M7 `already-done` and `still-needed`. Both use the same appliance event. |
| P07 | Respect “no more travel planning today” without suppressing an unrelated urgent update. | M7 `travel-settled` and `changed-subject`. **Open** beyond short-lived activity notes. See finding 3. |
| P08 | Use the latest valid household information. Ignore duplicate, withdrawn, expired and superseded updates, including changes during generation. | H2 `stock`, `latest-revision`, `withdrawal`, `expiry`, `expired-offer`, `fresh-source`, `two-sources`. Household tests cover races and simultaneous clients. |

## Spoken commitments and daily planning

[Planning tests][planning] · [Reminder contract][schedule] · [M5 evidence](system-design.md#spoken-reminders-and-travel)

| ID | What the person should experience | Evidence and limit |
| --- | --- | --- |
| T01 | “Remind me tomorrow” needs missing details. Supply the time in a follow-up. Hear Postie speak at the agreed time. | Attention follow-up, M6 `request`, M5. The scored request checks storage only. One prior Mac playback probe. |
| T02 | “Remind me before lunch” uses the right event and lead time. Calendar access should resume the request. | Planning calendar test and H2 `calendar-resume`. Multiple plausible lunch events need a hosted contrast. |
| T03 | For travel, ask for a missing origin, destination or mode. Use real directions and include early arrival and preparation. | Planning tests and M5 public route probe. One estimate. No automatic traffic replanning. |
| T04 | Distinguish walking from driving, remote attendance from travel, and an estimate from permission to schedule anything. Handle midnight. | Planning tests for walking, route only, dates and physical meetings. Travel classification uses location text. |
| T05 | If a route fails, an event changes or the departure is in the past, explain the issue. Never invent a time or send stale directions. | Planning tests for unavailable estimates, changed calendar, past times and late lookups. Changed-event check requires a calendar snapshot. |
| T06 | Offer early planning separately from an imminent meeting. A planned meeting, pressing alert or due reminder takes priority over social chatter. | Planning and attention priority tests. **Open** for simultaneous competing deadlines in the room. |
| T07 | Keep a promised reminder through loss or restart. One available speaker claims it, even without a visible face. Busy or muted clients wait. | Planning and app availability tests. A client must be open. Recipient presence and hearing are unverified. |
| T08 | Retry interrupted delivery while useful. Remove a completed, cancelled or expired reminder. Clarify which to cancel if ambiguous. | Planning queue tests. **Open** for ambiguous spoken cancellation and lost receipts after audible completion. |

## Requests, integrations and honest follow-through

[Service tests][service] · [Core tests][core] · [Home episodes][h2] · [Service variations](acceptance.md#changing-a-feature)

| ID | What the person should experience | Evidence and limit |
| --- | --- | --- |
| S01 | “Check my email” asks which service or account. Do not silently open the only available inbox. | H2 `ambiguous-service`, M4. The wording check accepts an unrelated question. |
| S02 | A named provider, account or operation is binding. If unavailable, give a practical setup step. No substitute read or invented success. | H2 `unavailable-provider`, M4. **Open** for a second account, wrong evidence and a send request. See finding 1. |
| S03 | After connection, resume the original task and verify its effect without making me start over. | H2 local calendar grant resumes. **Open** for end-to-end account linking and resumption through Hermes. |
| S04 | Change branches or services mid-conversation. Look up the requested item using the matching tool and arguments. | H2 `switch-tool`, M4 parcel and library calls. Fictional services. |
| S05 | A new skill can interpret a new event, choose the right branch and adapt when the lane changes. | H2 `new-skill`, `changed-lane`. Requires a skill view and exact MCP read. Temporary profile only. |
| S06 | An explicit Apple Reminders request shows a review card and writes once after approval. A normal spoken reminder needs no device write. | H2 `single-reminder`, `cancel`, `preserve-approval`, app tap test and M5. EventKit writes simulated. |
| S07 | Denied access, missing proof or uncertain writes must never sound like success. Check existing state before retrying. | H2 `calendar-denied`, `missing-proof`, `unknown-write`. **Open** C3 automatic reconciliation. |
| S08 | An unavailable service should leave ordinary conversation working. A delayed service answer must not reach someone else. | Service failure and stale event tests, H1 model-loss test. **Open** for loss during an actual external read and audible playback. |

## Longer-term memory, learning and the physical desk

These are experiments or unverified integrations. The [live assistant](home-agent.md#what-belongs-in-the-assistant) does not acquire these capabilities by passing a separate benchmark.

| ID | What the person should experience | Evidence and limit |
| --- | --- | --- |
| X01 | An explicit shopping note can result in one correct list item. A duplicate or completed note should not add it again. | **Lab** A1–A2 `shopping`, generated images and temporary list. |
| X02 | An empty carton, an unrelated object and an actual request mean different things. Wait for a useful moment when a phone call ends. | **Open** A3, A5 and the [desk trial][desk]. Compare human judgments of the same scene. |
| X03 | I can answer a spoken offer, correct an item and interrupt. A different visitor cannot complete my abandoned request. | **Open** A4, A7, E3 and C3 for one connected conversation and one verified list effect. |
| X04 | A new library notice should not redirect “add the usual” from the groceries we were discussing. | **Lab** A6 and A8 `topics`. Transfer across runtimes is separate from Home’s current conversation. |
| X05 | Remember a corrected preference after restart, retrieve a paraphrased fact and admit when a record is missing. | **Lab** A9 `restart`, A10 `history`. Synthetic archive. **Open** for personal recall across days or people. |
| X06 | Learn a reusable procedure from a correction. Avoid repeating a solved task without silencing a similar unfinished one. | **Lab** R1–R3 `rsi` and `reuse`. Prior task improvements did not establish an improved editor or install a skill. |
| X07 | An old or duplicated event must not revive an offer after departure, mute or reconnect. | **Lab** E1–E2 `cooldown` and `events`, V2–V3. **Open** E3 for the full path to the speaker. |
| X08 | On a physical phone or robot, notice the right person, speak naturally and stop promptly. | **Open** I3, A3–A5. The frozen Pi demo V1 greets after 11 seconds away. That is a separate baseline and contradicts the current desk policy if reused. |

[attention]: ../Home/test_attention.py
[app]: ../iOS/Tests/InteractionTests.swift
[core]: ../Home/test_core.py
[desk]: desk-trial-plan.md
[echo]: ../iOS/Audio/test_echo.py
[facts]: ../Home/test_household.py
[h2]: ../benchmarks/datasets/home-v1/episodes.json
[interfaces]: ../Home/test_interfaces.py
[m7]: ../benchmarks/datasets/continuity-v1/episodes.json
[m11]: ../benchmarks/datasets/attention-v2.json
[phone]: ../.agents/skills/verify-postie/features/phone.md
[planning]: ../Home/test_planning.py
[schedule]: ../Home/README.md#spoken-reminders
[service]: ../Home/test_service.py
