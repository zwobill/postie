# Can Blackbox store Postie’s conversations and traces?

16 December 2026 · [Measurements](../benchmarks/evidence/blackbox-storage.json) · [Reproduction script](../benchmarks/blackbox_probe.py) · [Household memory](household-memory.md)

**Yes for conversation history and observability. Keep pending work and delivery receipts transactional.** Test Blackbox as the common history behind Home. Keep the current spoken queue and Hermes integration during the MVP. The first change worth making in Blackbox is a reliable read of the latest agent events. Query speed was adequate for the small local examples.

## What the same evidence can do

Suppose Alex says “Remind me before lunch.” A calendar change arrives overnight. The next morning the speaker starts a reminder, Alex interrupts, and the device never confirms delivery. Home needs to know whether it still owes Alex a reminder. An engineer needs to know which calendar revision, model decision and audio attempt explain the silence. Both should be able to follow the same identifiers to the original events.

Use one Blackbox workspace per household and one session per bounded interaction. Give each turn or background event its own trace. Parent spans connect the model, tool and speech calls within that trace. Use typed links across traces for the earlier request, correction, superseded revision and delivery attempt. Store the task and audience as queryable attributes too. A visit can contain several tasks and a task can span many visits. Never use the session ID to infer the listener.

[Blackbox’s Explorer](https://github.com/softprobe/blackbox/blob/219f981bff04895130ea278e387c04ce9875600e/explorer/src/e2eForest.ts#L641-L690) already builds a call hierarchy. [TheLake stores links and attributes](https://github.com/softprobe/thelake/blob/30062b5f856c02d582af00fb52f140bbd9aae07b/docs/architecture/attribute-storage.md). A native link identifies a predecessor. A query by owner and task can find later revisions even if the caller only knows the original request. Home still decides which task “that one” refers to and whether a correction is temporary or permanent.

## What ran

I built [Blackbox at 219f981](https://github.com/softprobe/blackbox/blob/219f981bff04895130ea278e387c04ce9875600e/Cargo.lock#L4222-L4224) with its locked TheLake 30062b5. Each run used a fresh local server on loopback, SQLite catalog, filesystem warehouse and direct OTLP HTTP writes with explicit session IDs. The release bundle supplied the native libraries. The executable was built from source without the Explorer UI.

The [H3 comparison](../benchmarks/evidence/household-v1.md) already recorded what Hermes SessionDB returned to Home. I replayed the original synthetic turns into Blackbox in order, including generated speech and the observed delivery flag. Before each decision the probe reconstructed user words and confirmed assistant speech from previously written rows. It compared the full ordered list to the saved model input. Then it killed the server immediately after one extra acknowledged write, restarted over the same files and checked each historical prefix again.

| H3 input source | Writes | Exact histories before restart | After restart | Median write / bounded read |
| --- | ---: | ---: | ---: | ---: |
| Scripted decisions | 142 | 32/32 | 32/32 | 20.1 / 17.3 ms |
| Saved Gemini decisions | 142 | 34/34 | 34/34 | 19.3 / 16.2 ms |
| Fresh repeat of scripted decisions | 142 | 32/32 | 32/32 | 18.9 / 16.0 ms |

All three final writes survived process termination. The repeated run uses the same stories. H3 supplied the profile and the probe used one session per case and profile, matching the Hermes baseline. Simulated days elapsed in seconds. No model was called again. The previous **13/32 → 26/32** result measured the benefit of giving Gemini scoped history. This replay establishes that Blackbox can supply the same evidence. It gives no new behavioral score or proof of autonomous recall, speaker identification, power-loss recovery or remote durability.

## Where the API changes the answer

| Local test | Observed | Implication |
| --- | --- | --- |
| Read the first acknowledged span of a new session | ID-only GET returned 404 in 15/15 attempts. Bounded POST found the span in 15/15. ID lookup succeeded after 199–970 ms of polling. Both found the second span in 15/15 established sessions. | Keep the active window or a commit cursor. An initial 404 can mean the summary is catching up. |
| Resend two spans with identical IDs and timestamps | Bounded details returned four rows. ID-only GET returned two and counted the synthetic 17 input and 5 output tokens once. | Read-time deduplication varies by endpoint. A retry must never produce a second user instruction. |
| Write 1,000 tool spans then one delivery receipt | The first 1,000 rows missed the receipt. Raising the limit to 1,001 found it. | Read the latest relevant events by sequence. A full first page is ambiguous. |
| Link two sessions with a typed OTLP link | Tempo returned the source trace, span and relation. The bounded session response omitted the links field. | Include native links in the agent read. |
| Interleave two tasks and two owners, ingest the later revision first | One local query selected both correct revisions in order and their link, excluding the other owner and task. | Ordinary attributes work for known IDs. The probe used the [debug SQL endpoint](https://github.com/softprobe/thelake/blob/30062b5f856c02d582af00fb52f140bbd9aae07b/src/api/debug_sql.rs#L35-L58). Expose a typed, workspace-scoped query for applications. |

The two read paths explain the results. [Local Blackbox](https://github.com/softprobe/blackbox/blob/219f981bff04895130ea278e387c04ce9875600e/src/cli/up.rs#L148-L162) refreshes summaries every second. [ID lookup](https://github.com/softprobe/thelake/blob/30062b5f856c02d582af00fb52f140bbd9aae07b/src/api/sessions.rs#L56-L125) needs a summary window and [deduplicates span IDs](https://github.com/softprobe/thelake/blob/30062b5f856c02d582af00fb52f140bbd9aae07b/src/sql/usage_leaf_cte.sql#L1-L8). Explicit windows go through [a different projection](https://github.com/softprobe/thelake/blob/30062b5f856c02d582af00fb52f140bbd9aae07b/src/sql/telemetry/compile.rs#L469-L506) in [oldest-first order](https://github.com/softprobe/thelake/blob/30062b5f856c02d582af00fb52f140bbd9aae07b/src/sql/telemetry/mod.rs#L29-L35).

## Smallest useful change

1. **Shadow the conversation archive.** Home emits a versioned event with a stable event ID, audience, session, turn, optional task and revision, and links to supporting evidence. Keep attempts, verified tool effects and device receipts separate. Retain model and tool telemetry on the same trace. Keep personal recordings local. Compare reads silently with [the existing H3 adapter](../benchmarks/household_archive.py). Leave Hermes’s own session database intact. Its search, lifecycle and runtime interfaces are a wider contract than H3 exercises.
2. **Add one agent history read.** Accept an audience plus session or task, a bounded time range and an optional sequence cursor. Return the latest page of relevant events in causal order with links, stable IDs, a continuation cursor and the highest committed sequence. Filter and deduplicate before limiting. Reject conflicting payloads for the same event ID. Keep full media, prompts and tool payloads available by reference. Promote attributes only after measuring realistic lookups.
3. **Only if Blackbox should own pending work**, add a transactional append with expected revision and idempotency key. Commit the event, current revision and pending export together in application-owned tables in SQLite locally or PostgreSQL remotely. Keep these separate from DuckLake’s internal tables. Export committed rows to TheLake with stable IDs. Serve immediately from committed rows until the archive catches up. This gives one storage service without requiring two independent writes by Home. A timeout after a provider action still requires readback before retry. Preserve Home as the only decision maker and [the speech queue](../Home/schedule.py) as the only delivery owner until cutover.

The [ingest contract](https://github.com/softprobe/thelake/blob/30062b5f856c02d582af00fb52f140bbd9aae07b/README.md#L79-L109) allows buffered acknowledgments when coalescing is enabled. Missing session IDs can delay correlation. Ordinary telemetry success is insufficient evidence that a promise was durably accepted or heard.

**Next decision gate.** Race two writers against one revision, retry the same operation with a fresh trace ID, crash between provider success and local acknowledgment, and deliver a stale callback after cancellation. Require one winning revision, no duplicated effect, exact evidence after restart and no cross-person exposure. Repeat on PostgreSQL and object storage with a realistic history and concurrent telemetry. [TheLake’s published GCS run](https://github.com/softprobe/thelake/blob/30062b5f856c02d582af00fb52f140bbd9aae07b/docs/benchmarks/report.md#L22-L43) measured a 396 ms warm median for an entire 160-span session. Measure p95 time to obtain the last relevant exchanges and open work separately. Reuse H3, H2 and B1 before changing live behavior.

## Reproduce locally

Use Python 3.12 and a Blackbox executable with its bundled libraries. The paired run requires the installed Hermes Python environment. Use the report path printed by the first command.

```sh
python3 benchmarks/run.py household --compare --seed 42
python3 benchmarks/blackbox_probe.py /path/to/blackbox benchmarks/results/household-EXAMPLE/report.json
```

The probe starts and terminates its own disposable server. It accepts a previously saved paired hosted report too. The JSON field `mode` identifies the report’s origin. All storage runs were local. The diagnostic records endpoint differences separately from history mismatches. No production Home, Hermes, Blackbox or TheLake code changed.
