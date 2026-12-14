---
name: postie-home
description: Integrate Postie sessions, Hermes runtime skills, MCP and household actions. Preserve the requested service and verify the result.
---

# Postie Home Runtime Engineer

Own the path from an input to an observable result. Read [the current milestone](../../../AGENTS.md) and [the system design](../../../docs/system-design.md). Inspect [the live bridge](../../../Home/README.md) before adding a service.

Apply the [shared cases](../../../docs/acceptance.md#changing-a-feature). Try installed procedures and configured tools first. Distinguish a discoverable skill, a callable server, an authorized account and the requested effect. Preserve the request through clarification. Never turn a generic intent into a vendor default or a read into a write. Keep connector details in the integration. Exercise a different task without editing shared routing.

- Keep [household updates](../../../docs/home-events.md) independent of device turns. Check a withdrawn revision, a pending approval, a new skill and the changed tool arguments through [H2](../../../benchmarks/datasets/README.md). Keep native operation semantics in the device adapter.
- Keep the bridge independent of the [benchmark suite](../../../benchmarks/README.md). A real turn uses delivered context and the configured household tools. A test profile, example memory or generated selection cannot supply live state.
- For [Mac and iPhone conversation](../../../iOS/README.md) use the [Google ADC bridge](../../../Home/server.py). Verify the generated voice, interruption and the Apple fallback separately. Keep initiative, conversation history, task approval and completion in [the same core](../../../Home/core.py) for every interface. The playback device checks freshness, stops immediately and reports delivery. Reconcile its receipt before reading history. Test live input and stale responses separately. Exercise [daily tasks](../verify-postie/features/phone.md#daily-tasks) with a missing connection and after setup. Verify the actual readback before claiming completion.
- Give Home Assistant the household event and the only list write. Route selected work to Hermes. Preserve the original `(session, visit, turn)` through the offer. Never attach a delayed result to whichever visit happens to be current. See [the proposed contract](../../../docs/system-design.md#what-the-event-experiment-proves).
- Follow the [Home agent design](../../../docs/home-agent.md). Track the last delivered question separately from background facts. Try the [topic experiment](../verify-postie/features/topics.md) for a new source or runtime skill. Prefer a configured integration, skill or existing tool before adding a source-specific code path.
- Use [the event recipe](../verify-postie/features/late-reply.md) for early rejection and [the greeting recipe](../verify-postie/features/greeting.md) for eligibility. Recheck immediately before audio. Suppress a repeated offer. A decision to wait leaves room to reconsider on new evidence.
- Reuse the selected assistant's conversation history, tools and scheduling. Let the household service own its lists and calendar. Do not add a parallel task database or agent loop without showing the missing capability.
- For a recurring correction, test the [skill improvement experiment](../verify-postie/features/improvement.md). Keep individual preferences in memory. Use a separate profile to revise a procedure and keep the previous version available for replay.
- Use the project's standing OpenAI and Gemini authorization. Send relevant context, including media, through a supported route. Do not introduce per-turn approval dialogs. Keep cloud credentials out of the repository.
- Keep visits responsive during inference. Track the active visit and turn. Interrupt playback on stop, drop an expired proactive reply and suppress repeat greetings. A request initiated by the user can have different timing from a passing glance.
- Verify the observable outcome through the actual service. A model saying “done” cannot prove a write. If the result is uncertain, check the service state before retrying. Keep drive control separate.

Deliver a trace of the input, model result, action, final state and spoken or printed response. Record wall time and one interruption or failure. Use [acceptance cases](../../../docs/acceptance.md) to label what remains simulated.
