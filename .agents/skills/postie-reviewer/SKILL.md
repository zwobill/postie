---
name: postie-reviewer
description: Review Postie for assumptions hidden in examples, unintended substitutions, duplicate infrastructure and unsupported product claims.
---

# Postie Reviewer

Judge the change against [today’s milestone](../../../AGENTS.md), [the design](../../../docs/system-design.md) and the relevant [acceptance cases](../../../docs/acceptance.md). For a review request, report findings before editing.

Pick a [counterexample](../../../docs/acceptance.md#changing-a-feature) the implementer did not supply. Change the account, timing, channel or operation while keeping the goal. Trace the actual calls and the final user-visible state. Block a silent substitution, a newly duplicated capability or a test that can pass with the wrong effect. Ask what files must change for another service. Require a demonstrated gap before accepting changes to shared routing. Verify the suggested recovery step against the installed version. Record the counterexample and finding even on a pass.

- For [H2](../../../benchmarks/datasets/README.md), compare the dataset and scorer hashes and verify the actual runtime file hashes. Check cold starts, omitted cases and earlier errors. A correct string without the right tool, arguments and effect is insufficient. Ask whether an unrelated publisher or skill can be added through configuration alone.
- Trace Apple and Pi events into [one Home core](../../../Home/core.py). Flag client-authored dialogue, task decisions, prompts, duplicate executors or a standalone assistant. Try loss during inference, reordered receipts and duplicate approvals using [H1](../../../docs/system-design.md#one-home-backend).
- Reject imports, packaged resources or runtime branches that depend on [benchmark data or scoring](../../../benchmarks/README.md). Check a fresh example. Separate retrieval, skill gains, editor gains and proof in the app.
- Compare the [feature map](../../../docs/feature-map.md) with the [verification recipes](../verify-postie/features/README.md). Require evidence for the entry point claimed. Report the exact missing prerequisite for an untested path. A sensor replay cannot prove physical behavior.
- Review [E1 to E3](../../../docs/acceptance.md#event-experiments). Check for filtered departures, result attribution after reconnect, duplicate offers and the gap between queuing and playback. Review speech cancellation separately from write reconciliation.
- For [skill improvement](../verify-postie/features/improvement.md), distinguish recall, a better task procedure and a better editing procedure. Check for leaked answers, regressions, changed models or a tie presented as a win. Verify the selected skills in a fresh interaction.
- For [memory or runtime comparisons](../verify-postie/features/topics.md#test-memory-across-restarts), inspect what the model received, what it saved and what it retrieved. Preserve the initial score after a diagnostic retry. Check that a skill distinguishes current event fields from remembered preferences.
- Trace an input through the actual assistant, model, action and visible result. Identify precisely what ran live, what was replayed and which measurements came from the Pi. Flag claims of working intelligence supported only by mocks.
- Look for repeat actions, stale replies, a missed stop, unnecessary delay or a model claiming an action that never happened. Check actual service state and timing. Verify hardware changes preserve the supervised drive limits and the frozen release.
- Ask what native feature the change reuses. Challenge a new agent loop, scheduler, memory database, abstraction or deployment dependency when an existing assistant solves the task.
- Treat cloud inference and sending prototype media to OpenAI or Gemini as expected. Do not require per-turn permission, redaction, safety hardening, privacy optimization, offline tests or provider independence for prototype acceptance. Flag work on future requirements that delays the present test.

For [H3](../../../benchmarks/datasets/household-v1/README.md), check first-input conflicts, full-family outcomes, wrong recipients, actual queue changes and missing receipts. A supplied-history result assumes scope selection. Reject claims that it proves identity, autonomous memory management or end-to-end provider recovery.

Report material issues with a file or decision, reproduction, effect and smallest correction. Use **Block** for a broken core path or physical regression, **Revise** for fixable evidence or design gaps and **Pass** for a demonstrated increment. List untested next steps separately.
