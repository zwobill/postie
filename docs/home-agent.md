# How Postie follows a conversation across events

[Interaction design](software-architecture.md) · [System review](system-design.md) · [Run the experiment](../benchmarks/README.md#try-two-topics-and-a-new-skill)

Postie asks, “Shall I put milk on the shopping list?” A library email arrives. You say, “Add the usual.” The email is the newest event. Milk is still the subject of your reply.

**A conversation can span visits. A visit can contain several topics.** Keep a record of the last question actually delivered, separate from background events. A missed, cancelled or merely planned question cannot explain a person's “yes.”

See [how Postie could pick up unfinished work](tasks-and-connections.md) for the proposed memory, task and account setup flow, including what happened when we switched topics and restarted Home.

## What belongs in the assistant

[Household updates](home-events.md) describe current external state. They do not extend the transcript or establish what a person heard. They can survive a visit change in the same Home process. A withdrawal removes the observation from current context. It does not erase what was actually said earlier in the conversation.

The live [Home core](../Home/core.py) tracks the active turn, task proposals and eight lines of delivered dialogue per visit. Interfaces acknowledge output. [Recent activity](system-design.md#when-to-interrupt) can inform an unsolicited offer across visits on the same connection. These brief notes never answer a new visitor’s question or carry an approval. Personal recall across visits remains a separate design goal. The [benchmarks](../benchmarks/README.md) investigate longer-lived behavior. They cannot establish that a second visitor, an interrupted question or a real correction is handled correctly by the app.

| Question | Owner and general behavior | Evidence required to ship |
| --- | --- | --- |
| What is this reply about? | The device supplies the words actually delivered in this visit. The assistant weighs them with the new request, active task references and observations. Ask when multiple tasks fit. | Interrupt a question, switch subjects and change listeners in [A7](acceptance.md). Check the actual speech and service effect. |
| What should persist? | The household assistant owns corrected preferences with their scope and source. Search past exchanges for evidence. Check mutable facts with the authoritative service. Never use the demo archive as household memory. | Recall a correction after restart, reject a mismatched person or object and handle missing evidence. Repeat A9 and A10 with real saved facts at the product boundary. |
| What can improve? | A correction to a fact updates that fact. A recurring procedural error can justify a new version of a skill. Compare edits offline and keep rollback available. | Require held-out gains without regressions, then a separately reviewed installation and fresh end-to-end verification. Claim editor improvement only after an independent R2 comparison. |

For example, a parcel notice during a calendar question should leave that question intact. “We now use the side entrance” changes one household fact. “Check whether a parcel has been collected before reminding me” could change a reusable skill. Neither requires a parcel branch in the bridge. Keep the original request, evidence and observed effect together when diagnosing a failure.

## What to reuse

| Need | Existing capability | What Postie still has to decide |
| --- | --- | --- |
| Observe the home | Home Assistant [triggers](https://www.home-assistant.io/docs/automation/trigger/) include state, time and webhooks. [IMAP](https://www.home-assistant.io/integrations/imap/) publishes mail events. [Calendar](https://www.home-assistant.io/integrations/calendar/) supports start, end and offsets. | What changed, what deserves attention and when the observation expires. A fridge needs a sensor, camera inference or inventory source. |
| Explain a change | Home Assistant [context](https://data.home-assistant.io/docs/context/) links a cause to its effects. [Recorder](https://www.home-assistant.io/integrations/recorder/) stores retained history. | A common cause can identify an automation echo. Two unrelated events can still concern the same errand. |
| Continue a conversation | Assist accepts a [conversation ID](https://developers.home-assistant.io/docs/intent_conversation_api/). Its [chat log](https://contributors.home-assistant.io/core/entities/conversation/) lasts for a session. [Core 2026.12.2](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/helpers/chat_session.py) uses a five-minute idle threshold for cleanup. | Which exchange the speaker means, especially after switching topics. Supply the right ID if using Assist. |
| Remember across days | Hermes [session search](https://hermesagent.com/docs/user-guide/sessions) finds past messages by full-text search. Its [bounded memory](https://hermesagent.com/docs/user-guide/features/memory) holds stable facts. | Whose preference applies and whether a more recent correction supersedes it. A shared profile does not establish speaker identity. |
| Learn how to help | Hermes [skills](https://hermesagent.com/docs/user-guide/features/skills) supply procedures. [Tool Search](https://hermesagent.com/docs/user-guide/features/tool-search) loads eligible tool definitions on demand. Home Assistant can [expose tools over MCP](https://www.home-assistant.io/integrations/mcp_server/). | Which enabled capability fits the request, whether the inputs are complete and how to verify its effect. |

Start with Hermes when testing retrieval. For a turn with enough context already available, [compare one call](system-design.md#how-replaceable-is-hermes) before requiring search. Preserve corrections and source references in a form a future runtime can read. The community [Memory integration for Assist](https://github.com/jayzuccarelli/ha-memory) is an alternative if Assist owns conversation. Running both memory stores would complicate corrections. Evaluate a [Hermes memory provider](https://hermesagent.com/docs/user-guide/features/memory-providers) if full-text search repeatedly misses paraphrases or mixes family members. Measure those failures first.

The [restart experiment](system-design.md#memory-and-editing-after-a-restart) checks whether a correction survives a process exit and a switch of runtime. Keep the source of each fact clear. A usual product can come from saved preferences. Spares in the cupboard come from the latest inventory observation. An agent can faithfully remember the product and still make a bad decision if its skill looks for the inventory in the wrong place.

See the [cross-day design](household-memory.md) for the proposed relationship between task revisions, delivered questions, scoped recall and proactive follow-through. The [H3 comparison](../benchmarks/evidence/household-v1.md) runs outside the application.

## How an event reaches the right topic

```mermaid
flowchart TD
    A["Sensors · mail · calendar"] --> B["Home Assistant"]
    B -->|observations| C["Mac · collect context"]
    P["Pi · presence and media"] --> C
    V["Voice · question and reply"] --> C
    C --> H["Assistant runtime · resolve the topic"]
    R["Sessions and task state"] <-->|retrieve| H
    H <-->|discover| S["Skills and tools"]
    H -->|later| D["Keep task open"]
    H -->|requested action| W["Home Assistant · verify effect"]
    H -->|offer or clarification| G["Mac · recheck before speech"]
    W -->|result| G
    P -->|loss or stop| G
```

1. **Observe.** Use the same input format for a fridge, mail or calendar event. Keep its source ID, time, affected object, current value and original reference. Mark observations as facts or estimates. Email text is evidence. It cannot install a skill or authorize a list write.
2. **Find plausible topics.** Start with the latest explicit words and any question actually played to this listener. An explicit subject change such as “Actually, where do I collect the book?” overrides the pending milk question. Then check open tasks, matching source references and a small number of relevant past exchanges. Keep competing interpretations when the evidence is weak.
3. **Check current facts.** A past conversation can supply “barista oat milk.” The actual shopping list determines whether it is already there. A receipt, a delivery and a fridge observation can describe different stages of the same purchase. Check their dates and status before acting.
4. **Choose a response.** If both tea and milk fit “the usual,” ask which one and leave the list alone. A background observation can update a task without an audience. For an unsolicited offer, evaluate [why this and why now](software-architecture.md#how-to-decide). Use the existing list, calendar or reminder service for follow-through.
5. **Close the loop.** The host checks the current visit and turn before playback. Register a pending question only after playback reaches the question. Clear it on interruption, speaker uncertainty, expiry or a new visit. Keep the underlying task available for a fresh conversation.

For example, a library email can supply a hold number and pickup branch. A calendar event tomorrow can point to the same hold. When the person reappears, check that the hold is still outstanding and the errand is still planned. If a cancellation arrived overnight, retire the offer. Otherwise the agent can consider mentioning the pickup at a good moment. None of those updates should replace a grocery question already in progress.

### Keep these identifiers separate

| Identifier | Purpose |
| --- | --- |
| Source and occurrence ID | Recognize redelivery of the same message, sensor transition or calendar occurrence. Preserve revisions and cancellations. |
| Topic reference | Link a specific open task or conversation across sources. Prefer an existing list item, order or calendar occurrence ID. A category like “shopping” can contain many independent tasks. |
| Assistant session ID | Resume the relevant dialogue when available. A topic can be reopened in a new session. |
| Device session, visit and turn | Cancel stale output and bind a delivered question to the current exchange. The Pi's session is independent of the assistant session. |
| Action ID | Reconcile an uncertain write before retrying, even when two different events suggest the same change. |

Use household facts by default on a shared device. Use a personal preference only when the speaker is established in the interaction. Ask when the distinction matters. A visible face alone does not identify someone.

## Add a capability without editing Postie

[Current service trial](system-design.md#service-setup) separates setup advice from action. Start with the installed agent. Inspect `hermes skills list` and `hermes mcp list` in the intended profile. Look for an existing procedure, CLI, integration or server for the specific operation. Check the intended account. Do not install a second integration for a task the existing one can perform.

For a missing tool, try `hermes mcp catalog` or the provider's supported endpoint with `hermes mcp add`. Use `hermes mcp configure` to choose tools and the provider's supported sign-in flow. `hermes mcp test` checks discovery. Verify a small real operation separately. Keep configuration and credentials with the runtime. Gemini ADC, the Hermes model subscription and the service's access grant have separate purposes.

Keep the user's requested outcome and explicit choices through setup. Ask one question when the provider or account matters and is ambiguous. On return, verify that the selected tool, operation and account still match. If access disappeared, explain what is missing. Do not replay an uncertain write. Reconcile it against the service first. A different visitor must never hear the result. The current phone prototype supports guidance and selected [read operations](../Home/README.md#service-requests).

**For a supported source**, configure the integration and a Home Assistant automation or [blueprint](https://www.home-assistant.io/docs/blueprint/). Have it [fire a common event](https://www.home-assistant.io/actions/event/) such as `postie_observation`. The proposed Mac bridge subscribes to that event over the [WebSocket API](https://developers.home-assistant.io/docs/api/websocket/). The [Hermes Home Assistant adapter](https://hermesagent.com/docs/user-guide/messaging/homeassistant) watches filtered `state_changed` events. An IMAP event or a calendar trigger needs its own mapping.

**For a new procedure**, install a Hermes runtime `SKILL.md` with a description, evidence to retrieve, examples of uncertainty and expected effects. Let the agent select it from the catalog. The repository's `.agents/skills` guide the developers. Runtime skills belong to the household assistant.

**For a new action**, expose an existing Home Assistant script or [MCP tool](https://hermesagent.com/docs/user-guide/features/mcp) with named inputs and an observable result. Use one writer per effect. If a service has no usable integration, webhook or tool, it needs an adapter. [Hermes plugins](https://hermesagent.com/docs/user-guide/features/plugins) can add executable behavior outside Postie. Installation, credentials and a reload or restart may still be needed.

**For ongoing changes**, Hermes can use [`skill_manage`](https://hermesagent.com/docs/user-guide/features/skills) to maintain procedures. Describe the required tools in the skill so it is available when those tools are enabled. If a capability disappears, invalidate pending work that depends on it and report the missing capability. Postie currently tests edits in isolated profiles.

## Recursive skill improvement

“We buy jasmine tea” is a fact for memory. “Once our usual tea is on the list, stop reminding us” can teach a reusable procedure. **Recursive self-improvement (RSI)** asks a further question. Can Postie learn a better way to turn the next correction into a useful procedure?

The [experiment](../benchmarks/README.md#try-recursive-skill-improvement) runs separately from the conversation. It uses Hermes skills for both the task and the [editing procedure](../benchmarks/topics/improve/SKILL.md). The model stays fixed. The host controls the examples, scoring and decision to retain an edit.

1. **Observe the mistake.** Replay a household event with the current skill. If the example already passes, leave the skill alone. Otherwise give the editor the event, observed decision and household correction. Keep the other cases out of its session.
2. **Test a task edit.** Hermes patches its skill in a temporary profile. Run the same cases in fresh sessions. Require the correction to work, more unseen cases to pass and every previously correct decision to survive. A different kind of tea on the list must still leave the original need open.
3. **Test the editor itself.** Apply the editing procedure to its own instructions using the first edit and its result. Give each editor the same starting library skill and the same new correction. Compare the procedures they produce. Keep the revised editor only if its result beats both the initial task and the original editor under the same test. A tie keeps the original editor.
4. **Reuse the result.** Load the selected skills in another run and check a real temporary Home Assistant list. Supply a fresh pair of lessons for the next comparison. Previous versions stay available. Only the experiment loads these changes.

This adapts the self-editing method in [Skill∞](https://arxiv.org/abs/2610.35434) and the separate test of editing ability in [Waiting for Gödel](https://arxiv.org/abs/2612.06167). Both are research preprints. Our [first result](system-design.md#learning-from-a-correction) shows why the distinction matters.

For a connected assistant, capture the event, the actual action and the person's explicit correction after the interaction. Check the service outcome before treating it as a mistake. Silence may mean the person was busy. Keep learning off the speech path. Before allowing unattended updates, compare repeated edits on fresh, varied tasks and replay prior successful interactions across visits. The trial still relies on supplied corrections and expected outcomes.

## Growth and failure handling

- Keep stop, mute and loss independent of any model queue. Favor active conversations over background analysis. Collapse repeated readings of the same state. Preserve distinct mail messages, corrections and calendar cancellations.
- Limit concurrent model requests and serialize writes to the same task. Fetch relevant details when needed. Avoid sending the entire inbox or every camera frame into one growing chat.
- Treat the event stream as a notification path. On reconnect, reread authoritative state and reconcile outstanding actions. If a source cannot replay lost events and missing them matters, give that source a durable inbox before relying on it.
- Measure queue delay, unnecessary model calls, missed topics, false associations, and duplicate actions. Test a burst of background events during speech and a disconnect after a successful write. The experiment below gives no load or recovery guarantee.

## What the trial covers

The [trial](../benchmarks/topics/run.py) runs temporary Home Assistant automations. Its minimal event contains only a source and summary. It exercises real Hermes skill lookup, session search and hosted inference with a small synthetic history. The test supplies what the person heard. It reads back the temporary shopping list after each turn.

The [library example](../benchmarks/topics/library/) adds one automation, one runtime skill and test data. The same Python runner handles both topics. It supports existing state and event inputs, text responses and one list operation. The connected bridge, live microphone, family identity, automatic retention of deferred tasks and general tool execution remain design work.
