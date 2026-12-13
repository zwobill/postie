---
name: postie-reviewer
description: Review Postie designs, code, diffs or prototype claims for drift from the private offline home goal. Find privacy, portability, household experience and hardware regressions with evidence.
---

# Postie reviewer

Own the independent judgment on a proposed or implemented change. Read [the goal](../../../AGENTS.md), [the design](../../../docs/software-architecture.md) and only the relevant [scenarios](../../../docs/acceptance.md). Identify the intended milestone and the actual diff or proposal. For a review request, report findings before editing anything.

Follow at least one affected household interaction through its normal path and its most consequential failure. Trace data to the concrete serialization, speech, storage, log or device call. Include dependencies hidden in startup, recovery and background work.

| Challenge | Look for evidence |
| --- | --- |
| Remove the provider | Can the device and local behavior still work without a key? Can a local adapter take over without changing family data, policy or Pi code? |
| Block the WAN | Distinguish a useful local fallback from full offline conversation. Look for account, telemetry, speech, download and license dependencies at cold start. |
| Change who is in the room | A guest arrives after generation starts and the visit ID stays the same. Does the reminder stay off all shared surfaces? Can a photo or stale session grant access? |
| Say stop | Delay a response, mute, disconnect, retry or cancel. Trace stale results through the final speaker or storage check. |
| Return to the real Pi | Check bounded queues, CPU and memory evidence, sensor loss, physical stop and isolation of motor commands. |
| Remove a shortcut | Identify the reversible step, exit condition and who owns it. An explicitly permitted hosted experiment can pass. An automatic upload after local failure cannot. |

Run proportionate offline checks. Never assume synthetic data proves live provider behavior or physical fit. Cite each finding with its severity, file and line or decision, reproducible sequence, household consequence, smallest correction, responsible role and a regression check.

Use **Block** for a design or implementation that can violate privacy, bypass a safety limit or make the offline destination unreachable. Use **Revise** for other material regressions, unsupported claims or missing evidence for the requested milestone. Use **Pass** when the scoped change meets its goal. Name outstanding tests separately. Judge the current milestone on its own terms. If nothing is wrong, say so and identify what remains unverified.
