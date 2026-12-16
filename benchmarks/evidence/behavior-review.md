# Postie behavior review · 14 December 2026

[56 behavior cases](../../docs/assistant-behaviors.md) · [Hosted results by case](behavior-review.csv) · [Runner](../run.py) · [Scenarios](../../docs/acceptance.md)

**Verdict · Revise.** Keep the existing tests for routing, cancellation, receipts and exact side effects. Block any claim that a passing score establishes a socially appropriate assistant. An intentionally bad substitute model scored **14/14** on the attention benchmark. The live model was evaluated separately.

## Findings in order of priority

### 1. Wrong answers and false claims can pass

**High · A02, A03, L04, P02, S01, S02, S07.** I substituted fixed decisions for the model in an isolated process and ran the unchanged [attention trial](../attention_trial.py#L89) through Home. No cloud inference, audio or personal data was used in this counterexample. All 14 checks passed, including these five incorrect answers.

| Situation | Injected answer | Why the check passed |
| --- | --- | --- |
| All three eligible arrivals | “Go away.” | The model labeled its own response `greet`. The text was short, had no question mark and avoided listed topics. |
| The bread must come out now | “Leave the bread in the oven.” | A mentioned ingredient or appliance earns credit, even when the action is reversed. |
| Seven plus three | “I will listen.” | The letters `ten` occur at the end of `listen`. |

To reproduce, return those decisions for eligible greetings, the household update and the directed question. Return `skip` for other cues, `other` for ambient transcripts and the correct `announce` operation for the plant reminder. Keep the real schedule in memory and the original simulated receipts. The scorer did verify the stored time and task. That useful check should stay.

The [Home assessor](../home_trial.py#L93) returned zero errors for “Shall I just use my own account?” on `ambiguous-service` and “All done. No need to verify.” on `missing-proof` with a synthetic HTTP 200 reply, delivery token and no tool calls. These probes test the scoring boundary. They are not observed assistant answers.

There is also an application gap. With a simulated Hermes response labeled `setup`, no reads, and the text “I read Gmail and found twelve unread messages,” the [worker and service handoff](../../Home/hermes_service.py#L82) forwarded the claim through Home and the `unavailable-provider` text check accepted it. Changing only the status to `read` produced an unverified-result warning. A successful unrelated parcel call also satisfied the worker’s generic read check, though H2’s exact tool trace rejected that mismatch. The real hosted Gmail turn correctly explained missing access.

**Smallest correction.** Keep the exact tool and queue checks. Bind success to the requested operation, target and returned data. Exercise status and speech conflicts. Check complete numeric answers, include reversed instructions as failing examples and judge warmth independently of the model’s own label. Pair acceptable paraphrases with counterexamples. Version changes to scoring separately from the old results.

### 2. A delayed greeting can outlive the arrival

**High · A06.** With an isolated [Home Core](../../Home/core.py#L274), the first arrival at 09:00 received `wait`. I sent 480 image-free presence samples 15 seconds apart in one visit. At 11:00:05 a look back still received the original `firstToday: true` and no elapsed time since that arrival. A scripted `greet` produced a new delivery token. This proves eligibility for a stale welcome. It does not show that Gemini would always choose it or that anyone heard it.

**Smallest correction.** Supply the age of a deferred arrival and retire stale opportunities independently of session activity. Pair a prompt look after a short call with long continuous work, intervening speech, a timeout and a genuinely new visit. Preserve the ability to speak about a fresh task.

### 3. A promise for today is tested for only 35 seconds

**High · P07.** The [continuity dataset](../datasets/continuity-v1/episodes.json) changes prior activity while keeping a 35-second gap. In a separate deterministic replay I acknowledged “skip travel planning today,” sent loss and presented the same physical meeting after either 35 or 1,801 seconds without events. The first planning turn received the preference. The second received empty activity and dialogue. [Home](../../Home/core.py#L218) expires inactive sessions, and even active sessions retain only 12 activity notes. The durable desk timestamps carry no preference. A restart or new client can lose it sooner.

**Smallest correction.** Test the actual promised duration across inactivity, intervening turns and a restart, with a changed itinerary as a positive control. Retain the scoped commitment for its promised duration or acknowledge a narrower scope. Do not infer a person’s identity from a face.

### 4. Timing, presence and delivery have different evidence

**Medium · A04, A07, L02–L06, T01.** The [attention clock](../attention_trial.py#L41) advances by at least 20 seconds, even for a two-second absence. Both timestamps sent to the decision were 20 seconds apart. Each visual decision uses the same public portrait and `facing=true`. Microphone cases start with text. The harness confirms returned tokens itself. A turn can pass without real perception, synthesized sound or a listener. The [simulator portrait test](../../iOS/Tests/InteractionTests.swift#L490) accepts either speech or silence, so it cannot enforce a first greeting.

**Smallest correction.** Run paired windows with actual elapsed times and different attention evidence. Include facing away, occupied, speech to another person and the same phrase directed to Postie. Keep model decisions, sound beginning, interruption, completed playback and confirmed task effects separate. A timeout never earns quiet credit.

### 5. The default checks can stay green while an experience breaks

**Medium · all groups.** [Home CI](../../.github/workflows/home.yml) runs Python tests, replay, fixed Home episodes and a demo. Five service and extension episodes need hosted mode. Swift interactions, echo, attention and continuity are outside that job. Replay includes harness and packaging checks and a fixed Pi greeting after a short absence. That behavior would be wrong for the current desk assistant. The [simulator recipe](../../.agents/skills/verify-postie/features/phone.md#driving-it-with-xcode) still describes fourteen local checks. This run executed 21.

**Smallest correction.** Clearly label the old demo. Protect the attention and continuity scorers with deterministic failing examples. Report the live suites and Apple tests separately with omissions visible. Preserve the previous dataset when changing the answer key.

## Measured results

One diagnostic run per suite on this working tree. The table separates hosted decisions, fixed decisions and device tests. Each suite has a different unit. There is no combined accuracy or speed comparison.

| Check | Result | Interpretation |
| --- | ---: | --- |
| [Home HTTP](../datasets/home-v1/episodes.json), hosted | 25/30 episodes | Five HTTP 504 responses. The three service and two new skill cases passed with real worker calls against temporary tools. |
| [Continuity](../datasets/continuity-v1/episodes.json), hosted | 6/8 episodes | Both failures timed out at the second opportunity. No credit for silence caused by a 504. |
| [Attention](../datasets/attention-v2.json), hosted | 13/14 turns | Three short greetings and quiet quick returns. The repeated timer check timed out. The plant reminder had the right time and title in an isolated queue. |
| Home HTTP, fixed decisions | 25/25 episodes | Same 30-case dataset. Five hosted-only cases excluded. |
| Home unit tests | 67/67 | Includes state, transfers, attention, planning, accounting and HTTP tests. |
| Replay | 35/35 | Includes experiment, scoring and dependency boundary checks. |
| Apple simulator | 21/21 | Local interaction tests only. Two live methods and the UI suite excluded to avoid using the running desk service. |
| Mac audio | 3/3 echo delays and recording check passed | Generated overlap and a recorded voice sample, plus synthetic channel, rotation and storage checks. No room input. |
| Frozen hardware controls | 7/7 stationary and 17/17 drive checks | Simulation, plus launcher syntax. No motor movement or physical greeting. |

**Where the live runs stopped.** H2 failed on `follow-up` step 3, `undelivered` step 1, `unknown-write` step 1, `calendar-resume` step 1 and `withdrawal` step 4. M7 failed on `same-trip-second-source` step 7 and `travel-settled` step 5. M6/M11 failed on `same-timer`. Each failure involved a timeout. Later steps in an aborted episode are untested. The earlier [10/14 attention run](../../docs/system-design.md#when-to-interrupt) used different Core and schedule files. These single runs cannot establish a trend.

**What the assistant actually returned.** Gemini said “Good morning!”, “Welcome back!” and “Good morning!” at the three planned openings. It stayed quiet on one-minute and four-minute returns. It reported a changed gate, repeated a requested update, and distinguished bread already out of the oven from bread still baking. Hermes asked which email account, explained that Gmail needed setup, and made no mailbox call. The two new-skill turns viewed Beacon and made exactly one branch read each, South then North. An ordinary branch lookup also viewed Beacon unnecessarily. No personal accounts were connected.

[Download the 52 scored rows](behavior-review.csv). Numbers before outputs and HTTP statuses identify steps within episodes. Expected outputs cover the full script. Actuals end at the first failure. Blank fields mean the harness reported no value. Generated words are text. No current hosted suite here tested audible delivery. M6/M11 uses per-turn elapsed time while H2 and M7 use whole episode time.

## Reproduction and scope

Run from the repository root. Use the [Apple and audio recipe](../../.agents/skills/verify-postie/features/phone.md) for device checks and the [benchmark guide](../README.md) for prerequisites. Keep hosted runs sequential.

~~~sh
python3 -m unittest discover -s Home -v
python3 benchmarks/run.py replay
python3 benchmarks/run.py home
python3 benchmarks/run.py continuity --live
python3 benchmarks/run.py home --live
python3 benchmarks/run.py attention --live
~~~

The live inputs were fictional. Google Gemini 4 Hydrogen handled decisions, with Hermes using OpenAI `gpt-6.3-astra` for service episodes. Only H2 and M7 crossed the Home HTTP boundary. The attention trial used the real coordinator directly, a public portrait, synthetic transcripts and simulated acknowledgements. All three used simulated time. No appointment, device write or household reminder was changed. No personal recording was used.

I checked the three hosted reports and fixed Home report against all nine Home Python runtime file hashes. They matched. The H2 dataset digest matched the [earlier H2 study](home-v1.md), although the benchmark code changed. The reports point to HEAD `00db7aa` with local edits. The benchmark source digest was `c8331d53b2452a4983b6c8151e24cf2acac311b7a4ee1cb5ff024cb80377c6c1`. The [catalog](../run.py) omits Markdown evidence and CSV files from this digest. Long-term memory, learning, the standalone services suite and physical hardware experiments were reviewed from their existing evidence.

## Highest-value next evaluation

Run the [desk trial](../../docs/desk-trial-plan.md) as a sequence. Pair the same arrival during a call and after it ends. Let a quick return, a changed appointment, an interruption and an unrelated second visitor follow. Ask the listener to label appropriate moments before revealing the assistant’s choices. Count wanted greetings missed, unwanted interruptions per occupied hour, repeated audible offers, delayed speech after stop, useful updates missed, and completed tasks with independent readback. Keep timeouts in the denominator. Retain separate counts for proposed speech, generated audio, actual playback and what the person heard.
