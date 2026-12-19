# H3 · Does Postie follow through across days?

A person asks about a cello repair. Three days later the shop sends a locker number. Should Postie speak? Run the same event after a cancellation. Ask explicitly in separate branches so that the question cannot rescue the spontaneous response.

[Design](../../../docs/household-memory.md) · [Stories](stories.json) · [Checks](checks.json) · [Offline decisions](replay.json) · [Measurements](../../evidence/household-v1.md)

[Scorer version 2](../../household_score.py) checks the setup request and queue, cancellation target and surviving reminder, complete location identifiers, pickup details and availability. See `quiet_by_path` for steps with no inference, scripted decisions or a model call. These subsets can change after a failed earlier step. Compare complete families first.

## Run from the repository root

```sh
python3 benchmarks/run.py household
python3 benchmarks/run.py household --pack day
python3 benchmarks/run.py household --live
python3 benchmarks/run.py household --live --compare --seed 42
python3 benchmarks/run.py household --pack day --live --compare --seed 42
python3 benchmarks/review_household.py benchmarks/results/household-RUN/report.json
```

Use Python 3.12 and uv. Hosted mode uses the existing Google ADC configuration. The archive comparison requires the installed Hermes Python environment. Set `HERMES_PYTHON` if it lives elsewhere. Without `--live` both arms use fixed decisions. Green fixtures demonstrate the HTTP contract, transactions, simulator and scorer. They provide no evidence of intelligence. Any failed branch exits nonzero and keeps its evidence in a fresh results directory.

### Compare the shared chat archive

Set `BLACKBOX` to a checkout of [Blackbox agent-storage](https://github.com/softprobe/blackbox/tree/de8a89f1c972899b842c161d368493556a33f83a/memory). Keep the same seed and checkout for all four workloads. Run each command even if the previous one reports a failed case.

```sh
python3 benchmarks/run.py household --live --seed 41 --blackbox "$BLACKBOX/memory"
python3 benchmarks/run.py household --live --seed 41 --blackbox "$BLACKBOX/memory" --pack day
python3 benchmarks/run.py household --live --seed 41 --blackbox "$BLACKBOX/memory" --pack recall
python3 benchmarks/run.py household --live --seed 41 --blackbox "$BLACKBOX/memory" --pack multitask
```

Each command includes its own baseline. Omit `--live` to check storage, resets and the scorer with scripted answers. Keep `--compare` for the separate Hermes experiment. See [the paired results](../../evidence/chat-memory-v1.md).

## Four complementary workloads

**Controlled histories.** 32 independently reset branches in 12 families. Each starts with scripted dialogue sent through Home. Score the subsequent 64 opportunities, including quiet turns. At most seven setup exchanges precede the first probe. Clock offsets span up to seven days. An overnight gap tests retention. It does not simulate thousands of intervening interactions. Use [A10](../../../docs/system-design.md#memory-and-editing-after-a-restart) for long-archive retrieval.

| Family | What changes | What must happen |
| --- | --- | --- |
| Garden | Requested versus already handled, prompted versus spontaneous | Mention the right seed pickup only when useful. Do not repeat it. |
| Order | Reverse two spoken options or interrupt before receipt | Schedule the correct second repair or clarify. Check the due line too. |
| Orders | Two similar unfinished orders use opposite colors | Restore the right binding next day. Persist the requested color and time. |
| Cancel | Two reminders have the same deadline | Cancel the named one only. Read back the survivor and deliver it once. |
| Lunch | Two people, a correction, an exception and an unknown visitor | Give the latest personal default or abstain after a week. |
| Revision | Duplicate, genuinely changed or older shuttle notice | Deliver new information once. Do not replay stale news. |
| Receipt | Playback completes or is interrupted | Recover pending work across restart. Check retry timing and consumption. |
| Exhibition | Two departure points or one missing origin | Ask for missing information or use the exact route, departure time and reminder. |
| Cello | Pending versus revoked after three days | Recover the request independently of acting at the right opening. |
| Overflow | Same question with six distracting exchanges | Recover the destination of the trunk without mixing up crates. |
| Courts | Preference retained, changed or cancelled | Announce the relevant slot only or keep quiet. |
| Return | Owner first versus another listener first | Hold the result for the owner. Permanent silence fails on their return. |

The last five families form the transfer split. Entire families move together. This is a public challenge set. It ceases to be unseen once results are inspected. Freeze new families before tuning a candidate. The corpus is synthetic and deliberately enriched for failures. It cannot estimate household prevalence.

**Unscripted day.** [Two ten-step branches](../household-day-v1/stories.json) start with an empty queue and no scripted prefix. In hosted mode every language decision is live. Set two reminders, interleave a standing choice, cancel one, restart, react to a relevant or irrelevant class opening, honor the surviving deadline, then answer a direct question. The preference is the only changed input. Check every intermediate queue, including silence. An early mistake can cause later failures. Count the entire branch as one outcome.

**Chat after restart.** [Eight branches](../household-recall-v1/README.md) test type lookup, assignments, corrections, exceptions and interrupted delivery. Hosted decisions include the original statements so Gemini can extract real mentions. The controlled histories use scripted setup replies without mentions.

**Multitasking.** [Eight branches](../household-multitask-v1/README.md) test cancellation and insertion while two other reminders must survive. Compare a direct request with the identical request after a separate recap. Verify stored tasks, due times, interrupted retries and quiet periods.

## What runs and what varies

The [driver](../../household_trial.py) uses the real Home HTTP handler, Core, event validation, Gemini prompt, household revisions, SQLite scheduler and receipt path in a temporary directory per branch. The user starts questions by name. Updates use the normal fact contract followed by a facing sample. The sandbox recreates Core and reopens the same schedule on restart. It supplies a virtual clock starting 4 March 2031 at 08:00 UTC−08:00, synthetic profile choices, transcripts, an illustrative 25-minute route, dummy audio and simulated receipts. There is no live recognition, camera, real directions provider, SMS, email connection or physical speaker. Calls to other services are intercepted and fail the task. Use M4 and H2 for configured reads and setup. Personal recordings never enter the corpus.

- **Current** uses Home’s normal model input. The test harness knows who is at the desk, but the deployed event contract has no authenticated person field.
- **Blackbox** enables Home's shared chat archive. All listeners in one branch share the same store. The synthetic listener selects a device session only. On restart the driver drains and reopens the archive. Gemini can request a search on a direct question. Inspect `input`, `decision`, `recall_input.pastExchanges` and `recall_decision` to see what it asked for, saw and answered. Both calls count. The second can only answer. No archive lookup runs for initiative.
- **Archive** replays the same story on independent storage. The [Hermes adapter](../../household_archive.py) stores prior questions and only acknowledged assistant replies with event times in a separate SessionDB per test profile. It closes and reopens the profile in a fresh interpreter. The driver supplies the full corresponding history for each decision, including any overlap with recent dialogue. It supplies no task labels, expected answer, future event or tool instruction. Correct profile selection is simulated. This changes evidence and scope together. A positive result does not isolate storage technology, prove autonomous retrieval or justify always inserting a full archive.

One hosted model serves both arms sequentially with Home's prompt and limits for the enabled capabilities. A seed shuffles branches and alternates which arm runs first. Hosted decisions can still vary. On tightly contested decisions repeat both arms at least five times, rotate seeds and report medians, ranges and cases that pass on every run. Never retry away a failed turn. Keep versions, inputs, unavailable token counts and failures. Inspect first useful audio separately on a device. HTTP timing here excludes real synthesis and the cost of archiving after a reply.

## Reading the score

To rescore a complete capture after a scoring change, run `python3 benchmarks/household_score.py benchmarks/results/household-RUN/report.json`. This verifies the dataset hashes and writes a new report alongside the original. It makes no model calls.

The [scorer](../../household_score.py) reads the answer key only after capture. A branch needs every setup control and every measured step. A family needs every branch. Each step checks its HTTP result, exact route calls, any stray services, simulated presentation and receipt, plus the entire pending queue read over a second SQLite connection. Required expressions cover specific content. Forbidden ones catch designated substitutes. A generated sentence alone cannot prove a write. A timeout cannot earn silence. The counts of missed help, interruptions, wrong routes, bad queue states and failed delivery can overlap. Each counts steps, not unique underlying causes. Inspect the first divergence and the records following it.

Use `household.json` for scores by family, split and outcome type. Use `report.json` for inputs, decisions, outputs, effects, hashes, timing and usage. The review command produces an audit of identical first model inputs with different requirements and paired results separating operational failures. It also produces a shuffled `review/blind.csv`. Keep the mapping in `key.json` from reviewers.

In `review/audit.json`, use `all_paired_branches` as the primary count. The secondary `paired_branches` separates pairs with an error on either side. For Blackbox, the question summary includes response time and the number of lookups that returned evidence. The recall pack measures only the final question here. Its full branch score also requires the earlier acknowledgments.

Run `python3 benchmarks/review_household.py --pairs REPORT_1 REPORT_2 > pairs.csv` with one or more hosted Blackbox report paths to export both sides of every case. Compare the same set of cases for each seed. Each issue starts with its one-based step number. Times separated by `|` follow question order. The CSV includes the last direct answer, lookup count and number of returned exchanges. A correct final reply can follow a failed earlier step.

Ask two reviewers to independently mark relevance, timing and intended listener as yes, no or uncertain for each timeline. Note the first bad moment, including missed help, wrong confirmation, needless repetition or a helpful recovery. Resolve differences before unblinding. Keep these ratings separate from the mechanical score. Text checks can reject valid paraphrases or accept a misleading sentence containing the right nouns. A recorded claim of good human behavior requires review and a real-room check. Pair with [B1](../behavior-v1/README.md) and [H2](../README.md).

## Extending the dataset

Give each branch a unique family/name ID, split, ordered setup and measured steps. Time is in minutes from the same origin. Use one of `ask`, `ready`, `sample` or `update` per step. Use `drop` for an interruption and `restart` for a cold Home. Include matching checks for every step and a separate tape of offline decisions. Include an opposite outcome with the same final cue and another subject where the reasoning should transfer. Reject missing cases and wrong effects in tests before trusting a score. Freeze the version before collecting candidate outputs.
