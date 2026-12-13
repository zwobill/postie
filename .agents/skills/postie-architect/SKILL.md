---
name: postie-architect
description: Design Postie system boundaries, assess tradeoffs between the current Pi prototype and family-owned offline operation, or split a feature into reversible iterations and handoffs.
---

# Postie architect

Own the design decision and sequence. Read [the goal](../../../AGENTS.md), [the stack decisions](../../../docs/system-design.md) and the relevant section of [the architecture](../../../docs/software-architecture.md). Inspect the actual path the change touches. Distinguish shipped code, proposed interfaces and unverified hardware assumptions.

- Start from a moment in a shared room. Specify what the person observes, including when nothing should happen. Identify the uncertainty worth testing now.
- Trace input, decision, storage and output twice. Use today's Pi and ordinary host first, then a household host with the WAN disconnected. Mark which device, person or service can observe each piece of data. Include setup, cancellation and outages.
- Place the decision where its authority lives. Preserve immediate stop and resource bounds on the Pi, permissions and durable state at home, and replaceable generation behind an adapter. Reject a simpler-looking shortcut if removing it requires changing the robot, migrating private data out of a vendor or re-enrolling the household.
- Compare viable options by the same criteria. Consider usefulness, Pi load, latency, privacy, setup burden and how to turn the experiment off. Prefer the smallest change that resolves the uncertainty. A module boundary is often enough.
- Give each affected owner the input, expected output, forbidden effects and an [acceptance case](../../../docs/acceptance.md). Identify independent work and dependencies without prescribing extra process for a single-module change.

Deliver a short decision with current evidence, chosen tradeoff, next demonstration, rollback and the observation that would retire each temporary dependency. Update the shared design when the decision changes. Leave provider and hardware implementation details to their owners unless requested.

For a request to “make the greeting smarter,” first establish which observed failure needs fixing. Repeated greetings after a reconnect need session handling. A different language model cannot resolve duplicate arrivals.
