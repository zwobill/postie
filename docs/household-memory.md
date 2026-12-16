# How Postie should carry work across days

Design decision · 16 December 2026 · [Working memory research](working-memory-research.md) · [Connections and ownership](tasks-and-connections.md) · [H3 evaluation](../benchmarks/datasets/household-v1/README.md) · [First results](../benchmarks/evidence/household-v1.md)

The [Blackbox storage evaluation](blackbox-storage.md) tests whether the same archive can support conversation recall and observability. Hermes SessionDB remains the reference for the original H3 comparison.

## What a family should be able to rely on

On Tuesday Alex asks for a train ticket in work mail. Sign-in is missing. Before connecting, Alex asks for a reminder about a different trip. On Wednesday access comes back while Ren is talking. Postie should finish the authorized read once, keep the reminder and wait for Alex to give the platform. If Alex switched accounts, the old connection must do nothing. If two trips fit “the other one”, ask which trip. If Alex chose personal mail just for this trip, keep the usual default. A library hold on another provider should need a different skill and tool configuration only.

The wake phrase simplifies who starts a voice conversation. It tells us neither whose account to use nor which task “it” means. A speaker tap, a face, a phone session and a named household member are different evidence. Calendar changes, deadlines, messages and tool completions must continue even while the room is quiet.

## Decision before implementation

**Use one Home coordinator. Rebuild conversational focus from evidence on each decision.** Reuse Hermes for scoped history, notes and skills, plus the current scheduler for promised speech. Add durable records in Home only for obligations that otherwise disappear. Use the hosted model for interpretation. Keep execution and delivery independently verifiable. This is the proposed next increment. Today's Home stores eight delivered lines per visit, one pending proposal and a persistent spoken queue. Its service worker disables memory. It has no selected-person field or durable service continuation.

Two possible interfaces expose the tradeoff.

| Design | What a caller must do | Failure to test |
| --- | --- | --- |
| Assistant owns each thread | Bind a visit to a runtime session, map an utterance to a thread, resume a board card by ID, then translate progress back to a visit. | “Yes” after a switch, old unblock after account change, result delivered to a new person. |
| **Home owns explicit requests** | Present one event. Home selects evidence and checks a proposed reference. A worker returns an outcome bound to one attempt. | A missed commitment when evidence was omitted, a bad interpretation even with all words supplied, or an unnecessary interruption. |

The [local parcel and Kanban trials](tasks-and-connections.md#what-we-checked) lost the original goal across restart and allowed a stale unblock by ID. The [A9 comparison](system-design.md#memory-and-editing-after-a-restart) reported 24/24 Hermes and 22/24 Freehand checks on scripted memory and skill handoffs. That supports reusing the installed runtime for retrieval. It does not validate household task management. Start with a single decision over the available evidence. Defer per-topic agents, an embedding service and a separate task scheduler.

## State, lifetime and contracts

| State | Sole authority | Minimum representation and rule |
| --- | --- | --- |
| Turn and focus | Home session | `Focus(visit, deliveredQuestion, orderedOptions, requestRefs)`. Derived from actual receipts and active requests. Discard on loss. A new notification cannot become the answer to “yes.” |
| Explicit unfinished work | Home in the existing state directory | `Request(id, revision, scope, sourceRef, goal, choices, dependencies, phase, attempt, resultRef)`. Store a reference to an existing reminder, list or reservation. An offer creates no obligation. |
| Standing preference and correction | Scoped Hermes profile | `Preference(purpose, value, sourceRef, supersedes, validFrom, withdrawn)`. Keep original utterances in SessionDB. A correction points at the previous source, a withdrawal retires it. A one-off exception stays on the request. Rebuild a bounded note from current values only. |
| Current event or service fact | Publisher or service | Source, object, revision, observation time, expiry and readback. Refresh mutable details before acting. Reject older revisions and preserve withdrawals. Home Assistant owns its own effects. |
| Procedure and capability | Hermes skill and configured adapter | Resolve tool, operation, selected account and live availability. A skill explains how. Installing it proves no account access. |
| Execution and speech | Effect owner, then Home and playback client | A result requires tool evidence. A spoken result requires a matching receipt. A due reminder uses [Schedule](../Home/schedule.py). Never duplicate a scheduler or retry a write solely because a sentence was interrupted. |

Start with an explicitly selected profile or a shared household scope. Choose scope **before** opening an archive. A missing identity permits only shared evidence. Recheck scope when the listener changes. A request that needs personal context waits for a selection. No face-based identification. Never restore an earlier implicit approval. Preserve source words, effective time and who made the choice. For a known task prefer its explicit choice, then the current personal default, then a shared default. If sources conflict without a clear correction, ask once. An explicit “forget” removes the item from active recall and prevents retrieval of the old value.

### One decision and one effect owner

1. `observe(event) → evidence`. Direct controls and deadline checks keep their existing paths. Accept a publisher change once per source, key and revision. Recheck affected requests on recovery. No repeating model poll for every task.
2. `assemble(scope, event, visit) → context`. Include the last delivered question and options, open request references, applicable explicit choices, current scoped preferences and changed facts. Use the original exchanges for short histories. Test retrieval under longer histories. When evidence is missing, return uncertainty. A short note is a clue, never proof.
3. `decide(context) → proposed(requestRef?, revision?, operation?, arguments, nextCondition?, speech?)`. A single model can suspend, resume, ask, wait or propose an action. A reference must resolve in the permitted set. A future household model can use the same contract. The client has no topic or service logic.
4. `claim(id, revision, attempt, operation, account) → work?`. Atomically claim the matching waiting revision. On a switch or cancellation advance the revision and retire stale attempts. Recheck availability after restart. Execute slow reads off the speech turn using the configured worker. Validate its operation, target, arguments and readback. Reconcile an unknown outcome with the effect owner before retrying.
5. `accept(outcome) → resultRef?`. A valid result persists while presentation waits. Recheck audience, relevance and speaker availability at a natural opening. Reject stale visits and replays. Record delivered only after a matching receipt. Loss invalidates speech, leaving verified work intact.

The useful states are open, waiting, running, verified and closed. Cancellation ends eligibility. A timeout with uncertain execution requires reconciliation. Progress on one request cannot replace another. Model-authored summaries and proposed future conditions are optional experiments. They cannot alter revisions, confirmations or a source record.

### What happens when work collides

| Incoming evidence | Update to durable work | Visible result |
| --- | --- | --- |
| Work mail needs setup while the speaker is asking about dinner | Park the ticket request with its exact account, operation and attempt. Leave dinner in focus. | At the next suitable opening give one working setup step. |
| Sign-in finishes on the wrong account or an earlier attempt returns | Leave the current request unchanged. No read. | No success announcement. |
| Correct sign-in finishes twice during someone else's turn | Claim once. Refresh and record the verified result for the original requester. | Keep the conversation going. On the requester’s return, offer the result once if still useful. |
| The user interrupts the announcement | Keep the verified result. Mark presentation incomplete. | Stop immediately. Reconsider the result at a useful opening without repeating the read. |
| The provider revises the appointment after a departure estimate | Invalidate the dependent estimate. Recompute only when the original request still applies and the required inputs are known. | Report a useful change to the intended household member. An identical update is quiet. |
| “I took care of the violin” while a dentist reminder is also open | Resolve what that means for the violin request. Ask if ambiguous. Apply a confirmed cancellation to that reference only. | Keep the dentist reminder and check the actual queue before confirming. |

This separation follows [Pro-Memory](https://arxiv.org/abs/2611.05731), which distinguishes retaining a future intention from recognizing an opportunity to act. [Capture Is Easy, Forgetting Is Hard](https://aclanthology.org/2026.realm-1.43/) motivates retiring individual commitments with the right evidence. For example, a cancelled shuttle feed event and a user's decision to stop watching the shuttle have different owners. A fresh service revision can replace the former. It cannot reinstate the latter.

### Smallest implementation slice to test next

Start with a household-scoped request tied to an existing publisher. A person asks, “When the repair is ready, tell me which locker.” Let the existing model decision propose a pending request with the original words and a reference to the item. It must also be able to revise or cancel just that request. Persist the change before confirming it. Use a stable request ID and compare the expected revision in the same transaction. Recovery reads the current records, including which changes have been consumed. A superseded revision cannot resurrect an old request.

On the later fact, supply the active request, its source and the fresh fact together. A model can judge whether the fact satisfies the request. Mark the result ready independently of the decision to speak. Use the existing receipt to close the right revision. A withdrawn notice should invalidate the proposed announcement. After restart, ask the publisher for its latest state or wait for a fresh observation. An archived message is insufficient evidence of current availability.

Keep source words available for corrections and ambiguous references. Never extract a lasting preference from a one-off choice or from Postie's own suggestion. Test a stored default, later correction, single exception and withdrawal on isolated profiles before wiring personal recall into Home. Extend to tool completions only once the worker returns structured evidence. There is no reason for a locker, library, calendar or mail-specific case in Core.

## Why these tests

- [TriggerBench](https://aclanthology.org/2026.emnlp-main.1319/) separates explicit recall from spontaneous action. Fork before the cue and vary cancellation or resolution. Never let a direct question prime the proactive trial.
- [PM-Bench, Table 2](https://proceedings.colm.cc/paper_files/paper/2026/file/d4ecde5d18d36150c529d1b9c5f0d727-Paper-Conference.pdf#page=8) reports 60.0% macro Set-F1 for the baseline, 62.8% with a task ledger and 65.1% with optional monitoring. The ledger reduced false positives from 199 to 134 but lowered cross-day hits from 44.6% to 37.5%. An automatic 30-minute check produced 489 false positives. Measure both neglected work and intrusive speech.
- [SocialMemBench](https://arxiv.org/abs/2605.17789) found full context ahead of four memory frameworks on synthetic social-group questions. [LongMemEval](https://arxiv.org/abs/2410.10813) covers updates, temporal reasoning and abstaining. Keep a source-text control, conflict cases and unknown owners. Neither study validates a household backend.
- [Mem2ActBench](https://aclanthology.org/2026.acl-long.370/) tests whether memory affects tool selection and arguments. [τ-bench](https://arxiv.org/abs/2406.12045) checks database state. Inspect every call, persisted queue, due time and receipt. A false confirmation must fail.
- [Hermes](https://hermesagent.com/docs/user-guide/features/memory) provides notes and session history. [HiAgent](https://aclanthology.org/2025.acl-long.1575/) motivates an editable summary per subgoal if long histories start to interfere. Compare it against the original words before accepting the extra machinery.

## What the first run changed

The [first H3 comparison](../benchmarks/evidence/household-v1.md) found nine sets of identical first inputs spanning 21 branches with different requirements. The supplied-history diagnostic separated all nine sets. On the same 32 branches, current Home passed 13 and the scoped archive condition passed 26. Nine pairs had at least one timeout. In the other 23 pairs, the archive condition alone passed 11, both passed 11 and both failed one.

**Prioritize scope and original evidence.** Preserve the actual user words and separately mark which options were heard. The archive condition correctly selected the order color after a distraction, used the correct origin to plan travel and refrained from repeating a cancelled court alert. For short histories start with source text before adding a retrieval model.

**Give conditional work a durable status.** Even with all the original exchanges, the model denied an expected cello alert. A timed reminder list cannot establish whether a conditional request is active. Verify that a request is actually registered before confirming it, then supply that status when answering. The next comparison should vary only this record while keeping the restored evidence identical. A status feature has to improve both direct answers and action at the later opportunity.

**Keep the full day as a release check.** Neither version completed either [unscripted day](../benchmarks/evidence/household-v1.md#whole-day-challenge). In the archive arm the assistant remembered which class to announce but failed to cancel an unrelated reminder after a timeout. On a failed change, read back the authoritative queue. If the old entry is still active, say so and keep a reference to the unresolved change. If the operation already succeeded, report that result without repeating the action. Measure recovery before adding a more complex retrieval layer.

## Evaluation and decision rule

Freeze the stories, separate scoring keys and scripted setup before testing. H3 first measures today's HTTP path. A paired diagnostic changes only what earlier utterances the model sees. Use the same current model, events, disconnected tools, scripted lead-ins and virtual clock. Count the complete branch, every sibling in a family, and error types separately. Keep failed requests and charge every model attempt. Record where two histories yield indistinguishable model input but require different outcomes. That is an evidence gap regardless of model quality.

A single run is diagnostic. Promote no memory backend from it. Before adoption repeat counterbalanced runs at least five times, publish per-family ranges and all-run success, and reserve new household stories untouched by tuning. Require improved complete families on new material, no new wrong actions or wrong recipients, and no increase in missed help or unwanted interruptions. Resolve ties in favor of less machinery. Keep H2 and B1 intact. Have blind human reviewers check usefulness and timing. Verify one actual device playback and one end-to-end provider read before calling the path live.

Build in order of measured failure. First fix evidence that never reached the model. If the right evidence arrived and decisions still fail, compare an editable focus note or a nominated future condition separately. If the decision is correct but nothing happens, address the executor or delivery path. Require a later integrated trial for account changes, valid and obsolete callbacks crossed with right and wrong listener, returning owner, recovery after uncertain execution and provider readback. Do not invent a successful provider call in a transcript test.
