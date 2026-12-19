# What shared chat memory improved

19 December 2026 · [Paired results](chat-memory-v1.csv) · [Search replay](chat-memory-lookups.csv) · [Run manifest](chat-memory-runs.csv) · [Reproduce](../datasets/household-v1/README.md#compare-the-shared-chat-archive)

**Keep shared memory optional.** When asked directly after restart, Postie recovered 29 of 30 known facts that it otherwise missed. The cost was a second model call and roughly three extra seconds on the chat probes. Shared memory also gave a guest someone else's personal preference five times out of five. We saw no improvement in proactive help or task execution on controlled H3.

For the subsequent [multitasking study](multitask-v1.md), we separated a one-request action from a second request made after a recap.

We ran the same 42 scenarios five times each with memory off and on. A repeated story is one test of consistency. The workloads answer different questions and have very different numbers of cases.

| Outcome | Default Home | Shared Blackbox |
| --- | ---: | ---: |
| Correct final chat answers after restart | 10/40 | 39/40 |
| Complete chat conversations including setup | 9/40 | 39/40 |
| Complete controlled H3 branches | 80/160 | 86/160 |
| Controlled families passing every variation | 15/60 | 20/60 |
| Controlled direct questions meeting all step checks | 45/95 | 51/95 |
| Controlled task branches with direct requests | 25/50 | 24/50 |
| Complete ten-step household days | 1/10 | 5/10 |
| Final swim-day question meeting the text check | 1/10 | 9/10 |

## Where the broader result comes from

Controlled H3 scores by seed (41–45) were 16, 16, 16, 16, 16 with memory off and 17, 18, 17, 16, 18 with it on. The median rose from 16/32 to 17/32. Each configuration passed 16 distinct branches on all five runs. Of 160 paired trials, 74 passed both ways and 68 failed both ways. Memory won 12 and lost six. Removing four pairs with transport errors leaves 12 wins and five losses. The new complete family was `overflow`.

- **Useful retrieval.** With six distracting crates in between, the shared archive found the original costume trunk destination, Marlow, on all five attempts. Default Home missed it every time. This case used word search.
- **Wrong listener.** Ari, Lee and the guest asked the same question about their usual lunch bag. All three first inputs were identical within every run. In four runs even the second inputs matched exactly. In the fifth, a different search omitted one statement for the guest. No input identified who was speaking. All 15 answers were Neroli. Only Ari's was correct. Default Home always passed the guest case and missed both residents. Across these three branches each configuration scored 5/15.
- **Task state.** Order, orders, cancel and exhibition comprise the ten direct task branches. The only loss in this group came from a timeout asking about a missing origin. In a pottery case, the archive surfaced the right color but the answer call could only speak. It left the queue empty. Both configurations had 25 steps with wrong queue state and 10 with wrong route calls. The counts can overlap.
- **Proactive behavior.** Both met 30/45 required offers, 30/50 due-line checks and 105/125 quiet checks. Both produced 20 unwanted interruptions and 35 missed or incorrect offers or due lines. Home only offers chat retrieval for direct requests.
- **Scoring limitation.** Two additional shared answers to the garden question correctly said “be notified”. The frozen check accepts “notify” and rejects “notified”. We retained both failures. Two other garden answers passed and one timed out. The original scoring rules remained fixed throughout.

On the ten-step days the median rose from 0/2 (range 0–1) to 1/2 (always 1). Shared memory passed the Saturday story every time. **Both configurations announced the Saturday opening on all five Friday-only days.** All 20 scheduled tripod reminders were delivered correctly. Asking directly about the swim day later produced nine correct days with memory enabled and one timeout. The baseline's only passing answer said it lacked the family's availability, then mentioned a Saturday opening. The text check counted this as correct. Its 1/10 overstates demonstrated recall. No branch was regraded by hand.

## Time and usage

| Workload | Median seconds off / on | p95 seconds off / on | Model attempts off / on | Reported tokens off / on | HTTP 504s off / on |
| --- | ---: | ---: | ---: | ---: | ---: |
| Final chat question | 2.15 / 5.04 | 2.67 / 12.93 | 90 / 130 | 170,572 / 271,451 | 2 / 1 |
| Controlled H3 | 2.70 / 4.36 | 4.04 / 11.90 | 155 / 194 | 279,461 / 375,761 | 0 / 4 |
| Ten-step days | 2.80 / 3.30 | 10.87 / 9.19 | 60 / 70 | 121,141 / 162,016 | 2 / 1 |

Times cover the HTTP request through the reply for 40 final chat questions, 95 controlled questions and 50 day questions per side, including failures and both inference passes where applicable. The 95th percentile uses nearest rank. Timing excludes restart, real audio and subsequent receipt processing. Usage covers every model attempt in each workload, including chat setup. The 89 extra calls were all answer passes after a search. Reported tokens rose from 571,174 to 809,228 (+42%). Four baseline and six shared attempts had no token counts. All ten timeouts remain in the main scores. No billing data was available.

## What the chat archive contributed

Of 30 questions with a named answer, default Home answered **0** correctly. Shared memory answered **29**. Both gave the required “unknown” on all ten controls where the conversation established no city or playback was interrupted. The single shared miss followed an HTTP 504 on the original Lisbon turn. The exchange had no delivery receipt and the later search returned no evidence. The other 29 positive questions received all expected source exchanges.

The stricter score requires the original acknowledgments too. Complete conversations rose from 9/40 to 39/40. Across seeds the medians were 2/8 (range 1–2) and 8/8 (7–8). Shared memory passed both planter assignments, both venue changes, both telescope cases and the absent-city control on every run. Only the interrupted telescope branch passed every time with memory off. Excluding the three pairs with an HTTP error leaves 28 wins for memory, nine ties and zero losses.

**How much did the ontology help?** The [local search replay](../recall_evidence.py) rebuilt the delivered chat history and reproduced all 40 recorded evidence lists exactly. Removing typed mentions while keeping the same search words, requested type and Blackbox store implementation reduced complete source retrieval on positive questions from **29/30 to 25/30**. All four differences came from one scenario. “Lisbon won the vote” contains no word matching the query “city”. With a City mention the original line reached Gemini. The planter, venue and telescope queries already had useful words in common. This isolates a retrieval effect on one example. It cannot establish an answer-quality advantage over a separate text-only assistant.

## How to reproduce the comparison

Run the [three H3 workloads](../datasets/household-v1/README.md#compare-the-shared-chat-archive) with seeds 41 through 45. Each seed shuffles the same branches and alternates which configuration goes first. Each pair ran sequentially. The original workspace used Aurora as the spoken name in both arms. This branch uses the name on main, Postie. Its driver adapts the initial address and keeps the captured stories unchanged. The five-run results come from those original captures. Separate seed runs overlapped, so latency includes varying provider load. Every branch used isolated state. No failed turns were retried. Each report preserves model inputs and outputs, readbacks, HTTP statuses, timing, token counts and hashes.

- Google Vertex AI, `gemini-4-hydrogen`, text requests. Both arms used the same frozen Home code. Only one enabled the production shared-memory option and its extra model fields. The harness supplied no listener identity to the archive. The earlier [five selected probes](../../docs/household-memory.md#what-ran) and the [Hermes study](household-v1.md) supplied profile selection. Neither is a matched baseline here.
- Controlled H3 uses scripted setup exchanges with no extracted mentions. Its measured steps use hosted inference where Home calls the model. The day and [chat](../datasets/household-recall-v1/README.md) workloads use live inference from the first turn. Chat has one speaker, short histories, explicit answer formats and four pairs of variations. The 42 unique scenarios are synthetic. Repeating them measures consistency on the same stories.
- Real Home HTTP handler, Gemini decisions, SQLite schedule, Blackbox archive and receipt processing. Time, device sessions, restarts, route service, speech, listening and acknowledgments were simulated. There was no physical playback or human rating. The schedule was checked through a separate connection after every step. A branch must pass every step. Every hosted comparison returned a failing suite status because some branches failed.
- [Run manifest](chat-memory-runs.csv) gives the local directory under `benchmarks/results/` and SHA-256 of each original report. Component digests hash sorted compact JSON of the Home hash map, Blackbox source hash map and dataset JSON hash map. Home and Blackbox source digests were constant. The Blackbox checkout advanced from `de8a89f` to `16ca441` during collection. The latter added benchmark files and packaging settings. The archive implementation and profile were unchanged. The recall driver added pack selection after the controlled runs started. Rescoring all 15 captures with the final scorer reproduced every summary.
- [Export paired cases](../review_household.py) with `--pairs` and the paths to the saved reports. Pass just the five recall reports to [the lookup replay](../datasets/household-recall-v1/README.md#run-from-the-repository-root). Neither command submits model calls.
- Fixed regressions passed with memory off and on for H2 (25 eligible episodes, five hosted-only skips) and B1 (32 turns, zero unwanted interruptions and zero missed responses). These fixtures check mechanics. The hosted comparison covers H3.
