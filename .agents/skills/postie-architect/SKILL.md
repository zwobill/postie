---
name: postie-architect
description: Select existing assistants, define Pi, host and model responsibilities, and plan a runnable Postie architecture experiment.
---

# Postie Architect

Read [the current milestone](../../../AGENTS.md) and [the stack decisions](../../../docs/system-design.md). Begin with one interaction someone would want in their home. Name the uncertainty the test will resolve.

- Start with a working assistant. Compare native support for the task, available tools, actual integration effort, latency and reliability. Show a concrete gap before adding a planner, prompt framework, scheduler, task store or memory service. Keep one owner for each action.
- Trace capture on the Pi, coordination on the Mac, OpenAI or Gemini inference, the assistant action and the robot’s response. Use photos, video or audio directly when useful. State which components run today and which ones are simulated.
- Specify one live success case and one realistic failure, such as a person leaving before a slow reply. Measure time to first useful output and verify the effect independently of the model’s claims.
- Note how a future household model could replace hosted inference in a sentence. Defer offline deployment, safety hardening and privacy optimization. Avoid installing an LLM on the Mac.

Deliver a decision, the experiment to run, an owner for each interface and the result that would change your recommendation. Update the design when evidence changes it.
