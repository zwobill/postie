# H3 · What Postie could recover

16 December 2026 · [Proposed design](../../docs/household-memory.md) · [Dataset and scoring](../datasets/household-v1/README.md) · [Branch evidence](household-v1.csv)

**Decision.** Supply original, scoped exchanges as the first memory baseline. Add an explicit status for accepted commitments and check real effects separately. Keep the current spoken queue. The evidence justifies testing a small change in Home. It does not select a winning memory database or establish reliability in a real household.

## Where the information disappeared

The current path gave Gemini **identical first inputs for different required outcomes in 21 of 32 branches**, across nine groups. The audit compares the full serialized context at the first measured decision, before a new model answer can change the story. All calls used the same model and no image. Examples include two departure points and a missing origin, two different order colors, a corrected default and an unknown visitor. A helpful answer in one of these branches can be a guess. The supplied-history condition separated all nine groups. Distinguishable inputs still leave decision quality to test.

## First paired run

A single run alternated the starting arm by branch, using seed 42. Both arms used the same Home runtime and Gemini 4 Hydrogen. Only the second arm restored profile-scoped exchanges through the installed Hermes 0.20.4 SessionDB before inference. The selection of a profile was supplied. The experiment tests the value of access to evidence, including the profile boundary. It does not compare memory vendors or evaluate the Hermes agent's ability to retrieve relevant history autonomously.

| Measure | Current Home | With scoped exchanges |
| --- | ---: | ---: |
| Complete branches | 13/32 | 26/32 |
| Families with every branch correct | 2/12 | 8/12 |
| Development branches | 8/18 | 15/18 |
| Transfer branches | 5/14 | 11/14 |
| Direct answers meeting their checks | 4/16 | 13/16 |
| Required proactive offers | 6/9 | 7/9 |
| Due lines meeting all checks | 4/10 | 10/10 |
| Quiet opportunities passing all checks | 19/25 | 23/25 |
| Unwanted utterances | 5 | 0 |
| Missed or incorrect offers and due lines | 8 | 2 |
| Steps with wrong queue state | 9 | 0 |
| Steps with wrong or missing route calls | 2 | 0 |
| Model attempts including failures | 32 | 34 |
| HTTP 504 responses | 5 | 6 |
| Reported tokens | 48,380 | 55,066 |
| Attempts missing token totals | 5 | 6 |

Both runs failed the all-branches criterion. **All timeouts count.** Nine branch pairs had transport errors on at least one side. Of the remaining 23 pairs, both passed 11, only the history condition passed 11, only current Home passed zero, and both failed one. This secondary view does not replace the full denominator. The history arm's two failed quiet checks were timeouts. An earlier error can affect multiple later steps, e.g. an unsuccessful cancellation leaves an unwanted reminder. Do not add overlapping error counts. Token totals exclude missing provider counts.

### Decisions worth replaying

- **Wrong effect despite a confident answer.** In `order/unheard`, the client interrupted before the repair options were delivered. Current Home inserted a real SQLite row for “the second repair.” With prior user words and no unheard assistant line, Gemini asked which repair and the queue stayed empty.
- **Transfer across subjects.** For two exhibition departures, current Home asked again about the origin. With earlier exchanges, it called the simulated route service with North or South Station, Elm Museum, driving and the proper arrival target. Home scheduled 11:25 and consumed the correct reminder on the next day. Both arms asked for the missing origin in the control.
- **Task completion and audience differ.** The history arm held the parcel notice for the visitor and reported bin 572 on the owner's return. The current arm timed out twice here. This is positive evidence for one path only. In the court cancellation case, both calls completed. Current Home announced both openings and the archive arm stayed quiet.
- **Remembering words is insufficient.** In `cello/requested-prompted`, both arms answered “No.” The archive contained the original request and an explicit instruction to keep watching. The actual timed speech queue was empty. There was no durable conditional subscription to inspect. The answer could reflect the missing operational state. Do not infer that Gemini forgot the words. In separate spontaneous branches the archive arm announced the active locker notice and suppressed the cancelled one.

## Whole-day challenge

[All 40 observed steps](household-day-v1.csv) · [Both studies, hashes and input audit](household-v1.json)

The two [ten-step stories](../datasets/household-day-v1/README.md) changed only the family's available swim day. No dialogue was scripted in hosted mode. **Neither arm completed either day.** Every branch experienced at least one HTTP 504. Current Home had three timeouts in 12 model attempts and the archive condition had four in 12. Reported tokens were 17,665 and 17,284 with three and four missing totals respectively. There is no clean paired comparison on these days.

- Current Home timed out while setting the second reminder on both days. The tripod reminder never entered the queue. It announced the Saturday opening on both days. On the Friday branch the preference turn had also timed out.
- With restored history, both reminders were created. Postie correctly suppressed the Saturday opening for the Friday family and announced it for the Saturday family. Both cancellations timed out. Both stale lantern reminders fired at nine. The valid tripod reminders were delivered at 9:15. Both final recall requests timed out.

**Implication.** A failed cancellation needs explicit recovery. Check the queue to distinguish “still active” from “cancelled but confirmation lost.” Keep the original request and the unresolved cancellation separate. Retry only with evidence that the original effect did not occur. Rerun the same two days before evaluating naturalness. A good recollection score cannot compensate for an unwanted reminder.

**Scoring correction.** The first scorer counted any stale queue row as missed speech even when the correct sentence was delivered. This affected one controlled step and two day steps. The current scorer still fails those steps and branches for state errors. It only counts a missed utterance for incorrect or failed presentation. Regrading the saved responses changed the controlled missed-help count from 9 to 8 for current Home, and the day counts from 3 to 2 and 1 to 0. No branch result changed. The original counts and regrade hashes are in the [evidence file](household-v1.json).

## Limits and reproducibility

The first study used controlled setup turns and 64 scored steps per arm. The execution clock, account selection, attention, messages, routing response, audio and playback were simulated. Real operations were the HTTP handler, Core, model requests on eligible measured turns, Hermes archive writes and reads in temporary profiles, and SQLite changes. No real family data, OAuth flow, household device or external account was used. Reading all earlier exchanges worked on short synthetic timelines. Retrieval over larger archives, preference withdrawal, untrusted listener selection and recovery of unfinished provider work require separate tests.

The scores are mechanical. The blind worksheets were generated. No independent human rating or physical-room observation is claimed. The archive condition got more input and sometimes made more calls. One run with incomplete usage cannot support speed, cost, reliability or production claims. Before promotion, repeat with fresh cases, multiple seeds, equal budgets and a live device.

Run `python3 benchmarks/run.py household --live --compare --seed 42` and use the [review instructions](../datasets/household-v1/README.md). Original report directory was `household-y5z6ux6i`. Baseline Git revision was `00db7aabd9ad44a35142cb9a4071e287491cfbc3` with uncommitted workspace changes. The actual runtime file hashes were matched against the H2 and B1 runs before and after the study. The controlled story SHA-256 was `e606fe14402f83372b15d15a457b62340a16d13caa9a25fdd915478979333d79`. The checks SHA-256 was `eb95f1461fd5898bbb1277866dbc2d1f0a59b21b6deb32a379c0cb32dbc7b0ab`. The day run added `--pack day` and wrote `household-kxtxu6go`. Both original reports were kept and independently rescored from their existing outputs. The [CSV](household-v1.csv) retains each arm's failed steps and initial probe output. Full reports with inputs, receipts, timing and hashes stay under ignored results.
