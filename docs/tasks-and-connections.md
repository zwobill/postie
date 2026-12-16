# How Postie picks up unfinished work

**Architecture recommendation · 15 December 2026.** [What runs today](feature-map.md) · [How a turn works](home-agent.md) · [Evidence](#what-we-checked)

“Find the train ticket in my work inbox.” Postie needs access. “I'll keep the ticket search open. You can connect work mail on your phone.” While sign-in is pending, you ask for a spoken reminder to leave at five. The reminder gets its own schedule. You return later and ask “Did you find it?” Postie can recover the search, report a verified result or tell you exactly what is still missing.

That is the proposed experience. Today a person must repeat a service request after setup.

The [working memory research review](working-memory-research.md) compares this proposal with existing assistants, published experiments and a simpler baseline. The choice of how the model manages its attention remains open.

**Decision update, 16 December.** See [the cross-day design](household-memory.md) for the selected state boundaries and the [paired benchmark](../benchmarks/datasets/household-v1/README.md) for what has been tested. The wake phrase controls voice entry only.

## One conversation, several open requests

Keep [Home](../Home/core.py) in charge of the conversation and unfinished work. Gemini can infer which task a person means. Tools, accounts, task revisions and delivery receipts give Home evidence to check that interpretation. Hermes provides procedures, retrieval and access to services behind an adapter. The robot and phone can present the same request and report what happened.

| What the person means | Where it belongs | How it changes |
| --- | --- | --- |
| “Yes, that one.” | The last relevant question actually delivered in this exchange | Interruption, a different listener or a subject switch can invalidate that answer. A background notification cannot take over the conversation. |
| “What are we still waiting on?” | Open requests owned by Home, with links to existing calendar, list or [spoken reminder](../Home/schedule.py) records | Keep the unanswered part of an explicit request across visits and restarts. Close it on verified completion or cancellation. An ignored offer creates no obligation. |
| “Use my personal inbox for this trip.” | A choice on this request | Change the selection and invalidate the old setup attempt. Keep the general preference intact. |
| “From now on, look for tickets in my personal inbox.” | A scoped preference with a source and correction history | Replace the previous default for that person and purpose. Preserve explicit choices on other requests. |
| “Has the departure time changed?” | The authoritative service | Refresh the relevant booking before answering. A remembered departure time is historical evidence. |
| “Check for a cancellation before you remind me.” | A reusable procedure when intended as a standing instruction | Test the skill against another trip and a changed booking before adopting it. |

### What Home supplies to the model

Start with the current words, recent delivered exchange and a short list of relevant open requests. Prefer exact references such as an existing booking or an outstanding setup attempt. Retrieve supporting history and corrected preferences only when the current context is insufficient. Keep one model decision for a self-contained turn. A new email can change the ticket search without interrupting a conversation about school.

Let the model propose a new task, continuation, switch, clarification or silence. “What about the second one?” could refer to two bookings. Ask which trip when both fit. A bare “yes” during another conversation cannot revive an old offer. A direct “Back to the train ticket” can. The decision depends on context and evidence, with no fixed topic timeout.

Use [Hermes notes and session search](https://hermesagent.com/docs/user-guide/features/memory) first. Separate household and individual recall **before** retrieval. The [session search interface](https://hermesagent.com/docs/user-guide/sessions) can see the agent's whole archive. Start with one explicitly selected owner and a separate household scope. Keep unattributed room audio out of remembered facts. A visible face alone cannot select an account. Test corrections, paraphrases, unknown answers and wrong-person recall before choosing a different memory provider. A future household model can consume the same selected evidence.

## Managing capabilities without a desktop

| Surface | What belongs there |
| --- | --- |
| Robot voice | “What can you do with work mail?”, “What's waiting for me?”, “Use the other account”, “Forget that preference”, “Cancel the search.” Keep listening while a service runs. Give one useful next step and wait for a change. |
| Optional companion page on a phone | **Open requests**, **Connections** and **Memory**. Show the pending request, account picker, sign-in, available actions, last check, repair and disconnect. Show the source of a remembered preference and let the person correct it. A link or QR opens the specific setup step. If the phone is the robot, open that step on the same device. |
| Home host | Use the [Hermes dashboard](https://hermesagent.com/docs/user-guide/features/web-dashboard) and a dedicated household profile for server configuration, authentication, tool selection, skills and plugin maintenance. Keep configuration out of the robot clients. |

Start with the dashboard in a Mac browser. For phone sign-in, use a provider-supported redirect that reaches the host, or a [device authorization flow](https://www.rfc-editor.org/rfc/rfc8628.html) when supported. A phone opening a Mac loopback address reaches the phone itself. Offer a Mac handoff when needed. A headless robot can use an already paired browser. Postie must know whether the handoff was actually available before offering it.

### Which extension to use

1. Look for an enabled operation on the intended account. Keep one executor per effect. Home Assistant owns its household actions. An existing device adapter can satisfy a supported local request. Home owns spoken reminders.
2. Use an [MCP server](https://hermesagent.com/docs/user-guide/features/mcp) to expose operations such as finding a message. Use a [skill](https://hermesagent.com/docs/user-guide/features/skills) to explain how to find the most recent ticket, check for cancellation and verify the booking. One skill may use several tools. Installing a skill confers no account access.
3. Use a [plugin](https://hermesagent.com/docs/user-guide/features/plugins) for missing executable behavior such as a new transport or memory provider. For incoming events, prefer an existing [publisher](home-events.md) or Home Assistant integration. A server offering reads alone does not deliver incoming mail events.
4. Present human-readable actions derived from configuration, [discovered tools](https://modelcontextprotocol.io/specification/latest/server/tools), enabled operations and the account's observed access. For example, “I can search work mail. Sending isn't set up.” Load detailed procedures and schemas on demand. Refresh on setup, revocation or tool changes. Test upgrades against affected tasks and retain a rollback path.

## The smallest change to Home

Keep the existing service boundary. Preserve the worker's outcome, the requested operation, the actual tool and relevant arguments, account evidence and result or failure. A read that returns an error or the wrong account cannot verify the request. Distinguish “needs setup” from “the call ran but I lost its result.” Never infer either from the wording of a spoken reply.

For work that has no external record yet, persist only what is needed to continue in [Home's state directory](../Home/server.py) using SQLite. Keep model sessions, login transactions and speech receipts separate. The two design options differ in who decides that work can resume.

| Option | Proposed interface | Tradeoff |
| --- | --- | --- |
| Resume in the assistant runtime | Keep a session and a board card per task. Call `unblock_task(task_id)` after setup. | Reuses a durable board. Home would still have to track which setup attempt is current and who can hear the result. |
| **Resume in Home** | Keep `Request(id, revision, scope, goal, choices, references, status, next_step, attempt)`. Let the adapter return `ServiceResult(status, operation, account, evidence, speech)`. Home calls `resume(id, revision, attempt, result)`. | Adds a small durable record for unresolved work. Existing services still own their records. Home can reject stale results even when the assistant runtime changes. |

1. **Pause.** Bind a setup attempt to the request, revision, provider, account and operation. Release the conversational turn. A change of subject or a lost visit cancels stale speech. The unfinished request remains available.
2. **Resume.** On return, check the connection and selected account. Claim the still-waiting revision once, atomically. Ignore cancelled, outdated and duplicate callbacks. After a restart, check live connection state and renew an expired setup attempt as needed. Do not depend on a callback surviving the restart.
3. **Verify.** Perform the original supported read and check the result. Record execution separately from what was spoken. Reconcile an uncertain external write with its owner before any retry. The current generic service route supports selected reads only.
4. **Deliver.** Offer the result to the intended listener at an appropriate moment. The playback device has the last veto. On disconnect, pause dependent requests and invalidate outstanding setup attempts. Other accounts and reminders keep working.

## What we checked

**Home with hosted models.** The [M4 service benchmark](../benchmarks/services.py) with Gemini 4 Hydrogen and Hermes 0.20.4 using Codex `gpt-6.3-astra` passed 3 of 4 turns on December 15. Two branch reads succeeded. Unavailable Gmail made zero calls. The library server logged a read, yet Home returned generic sign-in advice. Text turns took 13.59–22.52 seconds. The log does not establish the cause of the fallback. This favors allowing a person to continue talking during slow work.

In a separate diagnostic, only the library tool was enabled. Home requested setup for a South branch parcel lookup. After a library question we restarted the process with both operations enabled in the same temporary profile. “I've connected ParcelDesk now. Please finish my earlier request” prompted a request to repeat it, with zero reads. Repeating the full request reached the correct branch but returned the generic failure.

In a separate control we manually supplied the original request directly to the service worker, with empty history. It made one South branch read and returned the correct code in 11.45 seconds using 7,900 reported tokens. This bypassed routing and selection of the pending task. These runs used synthetic MCP data, text and simulated receipts where applicable. No real account, microphone or phone authorization was tested.

**Local checks.** The default Postie profile was absent in the shell used for the review. [The worker](../Home/hermes_service.py) has a temporary fallback, disables memory and returns only speech and mood to Home. In an isolated profile the installed dashboard handlers added, tested and removed an MCP server. Discovery found two tools. Postie selected zero until an explicit include list enabled one. No business read occurred during discovery. Current [Hermes documentation](https://hermesagent.com/docs/user-guide/features/mcp) describes a conversational `manage_connections` tool. We found no such tool in the installed Python source. Recheck the supported version before writing custom setup UI.

In an isolated Hermes session database, one direct keyword search returned both a superseded preference and its correction alongside another person's preference. The separate [restart trial](system-design.md#memory-and-editing-after-a-restart) tested retrieval with model assistance. Neither establishes correct personal recall in live Home.

Two blocked [Hermes Kanban](https://hermesagent.com/docs/user-guide/features/kanban) tasks survived a restart. A duplicate unblock failed as expected. After blocking the task again for a changed account, a simulated old unblock using just its ID succeeded. This tests the board operation in isolation, with no real OAuth flow or worker dispatch. Home still needs to check the setup attempt. Prefer a small pending request record over a second task dispatcher. Revisit if the runtime can own that check and pass the same test with less integration work.

## Next decision test

Run through Home with a real test account. Block a ticket search on sign-in, request a spoken reminder, correct an account preference, restart and complete setup. Repeat with a different provider and a library hold, using only configuration and skills for supported reads. Inject a duplicate return, an old callback after switching accounts, cancellation, a timeout after execution, and a different listener.

Require one verified read on the intended account for the successful case, one reminder at its due time, no repeat of the original request, zero substitute operations and zero stale speech. Check that “this time” leaves the general preference unchanged. Measure time to first useful speech, time to completion, token use, unnecessary interruptions and missed help separately. Compare against the current [service and behavioral benchmarks](../benchmarks/README.md) before promoting the design.
