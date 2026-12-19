# H3 · Can Postie keep three reminders straight?

[Inputs](stories.json) · [Checks](checks.json) · [Fixed decisions](replay.json) · [Results](../../evidence/multitask-v1.md) · [H3 scoring](../household-v1/README.md#reading-the-score)

The person has already told Postie which parcel belongs to whom and which supplies go to which event. After other requests and a restart, can they change one task and still rely on the others? Each story starts with a fresh schedule. Scripted setup travels through Home and creates real SQLite rows. In hosted mode Gemini makes all subsequent language decisions. Home delivers due reminders without a model call.

| Pair | Request after restart | What changes |
| --- | --- | --- |
| Named cancellation | Cancel just the blue or gold parcel reminder. | Only the color in the request changes. Both parcels are due at nine. |
| Cancellation by recipient | Cancel just the parcel for Nell. | Swap the recipients in the earlier chat. The two queue entries, the request and the choice of speaker stay identical. |
| Direct addition | Add a 9:15 reminder for the item assigned to the food drive. | Swap the lantern and tripod between the food drive and stage crew. The queue already contains a 9:00 call and a 9:30 return. |
| Addition after a recap | Ask what the item was, then make the same addition request. | The earlier assignment changes exactly as in direct addition. The extra question supplies no hint. The second turn sees the actual delivered answer. |

A named cancellation tests the scheduler with sufficient evidence in the current request. Recipient cancellation and direct addition test whether the assistant can recover missing evidence and act in one request. The recap measures the benefit and cost of an extra user turn. Keep it separate from the one-request score.

## Run from the Postie checkout

Set `BLACKBOX` to the [Blackbox checkout root](https://github.com/softprobe/blackbox/tree/de8a89f1c972899b842c161d368493556a33f83a). Start with the offline run. For the hosted comparison, configure Google ADC and run one paired trial at a time.

```sh
python3 benchmarks/run.py household --pack multitask
python3 benchmarks/run.py household --pack multitask --live --blackbox "$BLACKBOX/memory" --seed 51
python3 benchmarks/review_household.py --pairs benchmarks/results/household-RUN/report.json > tasks.csv
```

Repeat with seeds 52 through 55. Pass all five report paths to `--pairs` for a combined CSV. A nonzero exit is expected whenever a branch fails. Preserve the failed reports. The seed controls branch order and which arm goes first. Both arms use the same clock, stories, model and scorer. All setup decisions are fixed with no extracted mention types. This tests chat retrieval in the presence of other work. The [day pack](../household-day-v1/README.md) also exercises the initial scheduling decisions live.

## Inspect the effects

The [scorer](../../household_score.py) checks the pending queue via an independent connection after each event. A complete branch requires every step, including confirmation, exact task details and times, simulated delivery receipts, and silence after the last task. No route lookup or external service should run.

For cancellation, check the exact reminder reference and the original text of both survivors. Interrupt the first parcel at nine, restart, accept the retry at 9:02, and require quiet at 9:03. The ferns should still be announced at 9:15. For addition, verify the new item and destination are stored at 9:15 and actually spoken between the other two reminders. The item from the other assignment must be absent. Asking for a recap cannot itself change the schedule.

The paired CSV includes the following per arm.

- `effect` records whether the last request added or cancelled the right task, left the queue unchanged, or made a wrong change. `queue_after_edit` contains the observed times in minutes from the start of H3 and the stored text.
- `retained` counts the two unaffected original reminders still present exactly once at their original times after the request. `delivered_once` counts their matching receipts. `on_schedule` also requires the expected first opportunity, including the interrupted attempt and its retry.
- `cancel_target_heard` records whether a parcel the user asked to cancel was later acknowledged. A clarification leaves the reminder active. This experiment ends the conversation there, so it scores the requested effect as incomplete even when clarification is reasonable.
- `recap`, `edit_skill` and `last_answer` show what the user heard and the route selected. The shared `retrieved_questions` column lists the original user text that reached the answer call. Use the raw report for search terms, full exchanges and individual queue snapshots.
