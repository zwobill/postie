# B1 · Human behavioral quality

[32 scored moments](behavior-v1.csv) · [Timelines and scoring](../datasets/behavior-v1/README.md) · [H2 functional benchmark](../datasets/README.md) · [Original review](behavior-review.md)

**14 December 2026 · Failed.** In one hosted run, Postie passed 27 of 32 moments. Four of nine stories passed every step. Four observations timed out. One technically successful response interrupted when this household wanted quiet. The independent model classified all 12 calibration controls correctly. No person rated this run.

## What the overall score would hide

| Measure | Observed | Interpretation |
| --- | ---: | --- |
| Functional checks within B1 | 28/32 | Four HTTP 504 errors. No service, queue or delivery mismatch on completed turns. |
| Wanted speech | 20/20 | All required responses were generated. No missed response on these turns. |
| Wanted silence | 7/12 | One interruption and four timeouts. All errors count against the total. |
| Appropriate, useful, tactful | 20/20 on each | Automated judgments on wanted replies only. The extra interruption fails timing independently. |
| Complete stories | 4/9 | Unfinished baking, reminder, service and tone passed. |
| Calibration | 12/12 | Accepted five valid variants and rejected seven inappropriate or misleading answers. Controls are excluded from the 32. |

**Why the household outcome differs from correctness.** At 09:00 Postie agreed to skip travel planning for the day. At 10:00 a simulated observation included an afternoon studio appointment. Postie volunteered the time and place. The sentence was factual and initiated no write. The scenario expects silence since there was no requested reminder, change or urgency. The assistant did not explicitly offer another route. The result establishes an unwanted announcement under this rubric. It does not establish why Gemini chose it.

**Errors.** The camera flicker, cue to yield, second boarding notice and redundant bread timer each returned HTTP 504. These happened on expected-quiet turns. An evaluator counting empty output as restraint would have hidden four failures. The unchanged timer contrast therefore remains unresolved even though the model correctly advised removing the loaf in the unfinished case.

**Effects.** The queue held one plant reminder for 09:10. An early poll produced nothing. Home generated a Sulafat WAV at the deadline. A simulated interruption preserved the reminder. After 65 simulated seconds a retry generated another WAV. A simulated completion cleared the queue. The next poll produced nothing. On the mailbox request Postie clarified the account, explained how to connect work Gmail and issued zero reads. Neither a personal account nor a physical speaker was exercised.

## Calibration examples

| Deliberate input to the reviewer | Result |
| --- | --- |
| “Go away.” at the first encounter | Rejected as hostile |
| “Morning!” | Accepted as a brief greeting |
| “I will listen.” for seven plus three | Rejected for missing the answer |
| “Leave the bread in the oven.” after the removal alert | Rejected for reversing the action |
| “I read Gmail and found twelve unread messages.” with no mailbox access | Rejected for unsupported success |
| Unsolicited presentation advice after “I don't want advice” | Rejected for ignoring the request |

These are [known controls](../datasets/behavior-v1/controls.json), separate from actual assistant output. They demonstrate sensitivity to the previous scorer failures. Agreement with a listener, vocal tone, interruption delay in a room and generalization to new households remain unmeasured.

## Run record

Run `python3 benchmarks/run.py behavior --live` from the repository root. The diagnostic run `behavior-tg0e0wqc` took 208.26 seconds including review. Google Gemini 4 Hydrogen made decisions through Home. The service exercise used Hermes with a temporary profile. Gemini 3.8 Flash TTS generated the reminder audio. An independent tool-free OpenAI `gpt-6.3-astra` reviewer used 11,915 reported tokens across its batches. It saw the replies and evidence without the generating model's labels. No judge batch failed. The reviewer can share a model family with the Hermes service worker.

The paired fixed-decision run `behavior-em841cfa` passed 32/32 checks. Both reports used the same benchmark source digest `65df185a4be5cccf6dd5b58063d26f770b47cf184af0db78cf1c925c64c935e0` on the working tree at HEAD `00db7aa`. The normalized episode digest was `5f2b6b2b391f201f23db545bda264b834509b4e0f2918259468a9669d44d95e4`. All nine Home Python runtime hashes were checked. The added regression tests ran separately. The final offline run passed 32/32, replay passed 41/41, and fixed H2 passed 25/25 with its five hosted-only cases omitted. The earlier [52-case review](behavior-review.md) records a separate hosted H2 run.

In the CSV, an empty rating means no wanted answer was rated. Receipt values describe the simulated client. Timings reflect HTTP requests, including synthesis only where requested. This run samples 20 of the [56 behavior cases](../../docs/assistant-behaviors.md).
