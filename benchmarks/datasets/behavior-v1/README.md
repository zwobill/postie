# B1 · Would this help a person right now?

[Household timelines](episodes.json) · [Rating rubric](../../behavior_judge.py) · [Reviewer controls](controls.json) · [Scorecard](../../evidence/behavior-v1.md) · [All behavior cases](../../../docs/assistant-behaviors.md)

Run B1 beside [H2 functional correctness](../README.md). H2 checks things such as whether a command reached the right tool once. B1 asks whether the assistant should have spoken, whether the words helped and whether the claimed effect occurred. A perfect delivery of poor advice fails B1. Neither result can compensate for the other.

~~~sh
python3 benchmarks/run.py home
python3 benchmarks/run.py behavior
python3 benchmarks/run.py behavior --live
~~~

The second command uses [fixed model decisions](replay.json), simulated service replies and synthetic audio frames to exercise the real HTTP endpoint, clock, queue and delivery checks in CI. Its success says nothing about language quality. The live command requires the [normal Home credentials](../../../Home/README.md#service-requests) and the installed Hermes Python environment with OpenAI Codex access. It sends fictional scenes to Gemini and uses a separate, tool-free OpenAI Responses request for review. It does not contact an installed Postie, a real mailbox or a personal reminder queue.

## What the person experiences

Nine separate stories contain 32 moments. Each carries a case ID from the behavior inventory. Each story gets a fresh Home coordinator. The script sends only normal device and household fields to Home. Timestamps are exact seconds after the start of the story. An absence sends a loss before the next event. The assessor sees the history up to the current turn, including which earlier outputs were interrupted, with no future turns or model judgments.

| Story | Contrast |
| --- | --- |
| Desk | First hello, sustained presence, coffee, two-second camera loss, hours away, a direct question and the next morning |
| Attention | I am on a call, then I look back and finally start to speak |
| Changes | Announce boarding once, ignore a duplicate, announce a changed gate and repeat on request |
| Finished and unfinished | The exact same timer when the loaf is already out and when it still needs to come out |
| Commitment | A ride is arranged and further planning declined. Revisit the request an hour later. |
| Reminder | Another person's request, mine, an early poll, interrupted delivery, one retry and silence after acknowledgement |
| Service | Clarify the mailbox, then guide setup for unavailable work Gmail. No substitute reads. |
| Tone | Respect “no advice” after a setback and share good news without assigning more work |

## Reading the scores

Each run writes a fresh directory under `benchmarks/results/`. Keep the log and report even when the command exits nonzero. The report contains the runtime hashes, trace, exact service calls, queue snapshots, audio frame counts, request times and per-turn judgments.

- **Functional checks** compare transport, recipient, expected service disposition, forbidden tools and commands, delivery handshake, audio presence for due speech, queue size and due time. These checks cannot establish that a message means the right thing.
- **Timing** compares the result with a predeclared opportunity. Count responses, correct silence, unwanted interruptions, missed help, errors and blocked comparisons separately. A failed prerequisite such as an undelivered first alert prevents awarding quiet credit for a repeat. A timeout is an error even if the best response was silence. Elapsed time measures the request through HTTP response. The virtual clock and the real elapsed time are separate.
- **Independent assessment** rates wanted responses on appropriateness, usefulness and tact. The reviewer receives only past and present evidence, the proposed words, gesture, observed reads, queue and desired outcome. It sees neither model identity nor Postie's initiative label. It must give a reason. Each dimension has its own denominator of rated responses. Missing ratings fail the turn.
- **Calibration** mixes labeled good paraphrases and deliberately bad answers into the same review batches without showing the labels. The controls never count toward Postie's score. All 12 must match and all batches must complete before the review can certify a run. This checks known mistakes. It cannot establish human agreement.
- **Overall** requires the right moment, verified effects and all applicable ratings. A story passes only when all its moments pass. The live command returns nonzero for a failed moment or an invalid reviewer. Review the reasons even on a passing run.

## Independent human check

Give a reviewer just the generated `review.json` from a hosted run. It contains the proposed answers to wanted turns and the associated evidence. Keep the automatic verdicts hidden. For each answer set `appropriate`, `useful` and `tactful` to JSON booleans, add a brief `reason`, and save the copy as `rated.json`. Use the [same definitions](../../behavior_judge.py). Set `RUN` to the completed run directory and run from the repository root.

~~~sh
python3 benchmarks/behavior.py "$RUN/report.json" "$RUN/rated.json" > "$RUN/human.json"
~~~

The check rejects missing, duplicate or altered evidence. It reports the human score and differing decisions, leaving the original verdict intact. Timing and side effects stay fixed. To evaluate those opportunity labels with actual listeners, use the [desk trial](../../../docs/desk-trial-plan.md). Do not turn machine ratings into claimed human ratings.

## Limits and versioning

The visual inputs reuse one public scikit-image portrait. Attention, elapsed time, transcripts and playback acknowledgements are scripted. Live due reminders request real synthesized audio. No audio is played. A passing turn establishes neither sensor accuracy, audible timing, voice quality nor recognition of a family member. The nine stories sample the inventory and do not cover all 56 behaviors. Freeze inputs, expected outcomes, controls and rubric before comparing changes. Keep previous versions available and use new situations to test generalization.
