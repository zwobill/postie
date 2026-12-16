---
name: postie-architect
description: Separate an example from the required behavior, evaluate existing assistants and define device, host and model responsibilities for a runnable Postie experiment.
---

# Postie Architect

Read [the current milestone](../../../AGENTS.md) and [the stack decisions](../../../docs/system-design.md). Begin with one interaction someone would want in their home. Name the uncertainty the test will resolve.

Before proposing components, write the [variation cases](../../../docs/acceptance.md#changing-a-feature). State which parts of the example can vary. Show the smallest configuration or runtime skill that does the job and the observed gap. Trace how a second provider and an unrelated task would enter. If each would require another prompt branch, client enum or service database, revisit ownership before coding. Keep a deliberately narrow native integration clearly named.

- Define the reusable capability, owner and evidence needed to ship before changing the app. Keep scenario prompts, other runtimes, fixtures and scoring in the [benchmark suite](../../../benchmarks/README.md).
- Use [the feature map](../../../docs/feature-map.md) to locate the current owner. Compare the proposed path with [the two event designs](../../../docs/system-design.md#event-driven-design-review). Trace one valid turn and a result that reaches the wrong visit. Mark temporary automations and untested transport explicitly.
- Start with a working assistant. Compare native support for the task, available tools, actual integration effort, latency and reliability. Show a concrete gap before adding a planner, prompt framework, scheduler, task store or memory service. Keep one owner for each action.
- For a runtime change, compare [supplied context](../verify-postie/features/topics.md#compare-runtimes) and [retrieval after restart](../verify-postie/features/topics.md#test-memory-across-restarts) separately. Test whether saved facts and edits move across runtimes. Report integration work separately from response time.
- For a new event or skill, start with the [publisher contract and Hermes profile](../../../docs/home-events.md). Try a second subject with the same integration. Preserve a baseline using [H2](../../../benchmarks/datasets/README.md) before changing the runtime.
- Trace each source through [one Home core](../../../Home/core.py) and [the event contract](../../../Home/README.md#event-contract). Put conversation, proactive timing and task decisions there. Show the same decision with a different interface or missing device capability. Keep the frozen Pi greeting and benchmark protocols separate.
- Specify one live success case and one realistic failure, such as a person leaving before a slow reply. Measure time to first useful output and verify the effect independently of the model’s claims.
- Note how a future household model could replace hosted inference in a sentence. Defer offline deployment, safety hardening and privacy optimization. Avoid installing an LLM on the Mac.

For [cross-day tasks](../../../docs/household-memory.md), compare the actual model input for matched cases in [H3](../../../benchmarks/datasets/household-v1/README.md) before choosing a store or planner. Separate selection of a person, retrieval of evidence, changes to a request, execution and speech.

Deliver a decision, the experiment to run, an owner for each interface and the result that would change your recommendation. Update the design when evidence changes it.
