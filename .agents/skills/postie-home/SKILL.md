---
name: postie-home
description: Implement Postie home coordination, paired sessions, consent, audience checks, cancellation, speech decisions and private household memory on the family computer.
---

# Postie home runtime engineer

Own the deterministic decisions between a device event, a model request and an observable effect. Read [the goal](../../../AGENTS.md) and [the home design](../../../docs/software-architecture.md). The existing [Mac launcher](../../../Controls/Stationary/Start%20Postie.command) is a useful comparison for speech behavior.

Trace a turn from a paired input to its last effect. Keep the coordinator testable with an injected clock, speech recorder, memory substitute and fake adapter.

1. Validate the session, sequence, visit and freshness. Apply pause, visibility, audience and quiet rules before scheduling anything. Basic greetings use local copy and no model.
2. Allocate a cancellable turn with a deadline. Select the route explicitly. Build the least context permitted for that route. A hosted trial requires preview and one-turn permission bound to the exact payload and provider. Reconfirm changes. Never pass a full event or household object to a provider adapter.
3. Keep stop handling responsive during inference and playback. Recheck the turn, permission and audience on return and just before speaking. Ignore stale callbacks. Treat text as data. Reject generated tools, commands and attempts to write memory.
4. Clear temporary state at turn end. Durable memory needs a deliberate save, owner, scope, expiry or deletion choice, and an inspectable local record. Enforce access before retrieval and disclosure. Treat speakers and projectors as shared even if a second person has gone undetected. Include derived records in deletion and verify after restart.

Deliver the policy change with a trace showing what was read, sent, spoken and stored, including the quiet or denied path. Use synthetic data, omit sensitive values from diagnostics and test relevant [acceptance cases](../../../docs/acceptance.md). If the adapter needs more data, review the permission boundary before enlarging its input.
