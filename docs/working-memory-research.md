# How can Postie remember what to do next?

Research review · 16 December 2026 · [Current Home](home-agent.md) · [Proposed task and connection design](tasks-and-connections.md)

Imagine asking Postie to find a train ticket in your work inbox. Sign-in is missing. You ask for a departure reminder, someone else enters the room, and the mailbox connects during their conversation. Postie has four decisions to make.

| Decision | Research area | What would count as success |
| --- | --- | --- |
| Which request is in focus? | Working memory and dialogue management | The reminder gets the right time. The ticket search remains open. |
| What happened before? | Retrospective memory | Recover the chosen mailbox and the original search from evidence. |
| What has become possible now? | Prospective memory | Recognize that access to the right account allows the outstanding search to continue. Ignore a different account or a cancelled request. |
| Who needs the result, and when? | Situated interaction and mixed initiative | Verify the search, then give the result at a useful moment to the intended person. |

**Recommendation.** Give one model the ability to manage what stays in focus. Preserve the underlying requests, changes and observed outcomes independently of the model's summary. Compare that approach against a simpler baseline with the same evidence before committing to a memory framework. The largest unresolved question for Postie is whether the assistant can recover a commitment, act once and judge when to speak in a shared room.

**Follow-up.** The [design decision](household-memory.md) and [H3 experiment](../benchmarks/evidence/household-v1.md) test a prerequisite. Could Home distinguish the cases from the evidence it actually supplied? The editable-note and nominated-condition variants remain untested.

## The closest precedents

### A voice assistant that keeps working

Google's [Gemini Live announcement](https://blog.google/innovation-and-ai/products/gemini-app/new-gemini-live-agent/) describes parallel tasks during conversation, progress updates at pauses, work continuing after the call and follow-up on unfinished items when memory is enabled. [Amazon's Alexa+](https://www.aboutamazon.com/news/devices/new-alexa-plus-amazon-devices) illustrates a separate household problem with voice identification and personalized preferences. These are product descriptions. Neither establishes reliability for an always-listening family robot.

The [Gemini Live developer API](https://docs.cloud.google.com/gemini/platform/models/live-api/asynchronous-function-calling?hl=en) documents asynchronous tool execution. Supported models can let the caller choose silent, idle-time or interrupting delivery of tool results. This is a candidate for testing conversational responsiveness. The app's complete task manager and cross-session memory cannot be assumed to come with the API. Postie currently uses [separate dialogue and speech calls](../Home/gemini.py).

### An agent that edits its own working memory

| Research | What the system actually does | Relevance to Postie |
| --- | --- | --- |
| [MemGPT, 2023](https://arxiv.org/abs/2310.08560) and [Letta](https://docs.letta.com/v1-sdk/memory/memory-blocks) | The agent manages limited context and external memory. Letta exposes editable, labeled blocks. | Try a short editable description of the current goal, unresolved detail and evidence. Retrieval alone leaves task selection open. |
| [HiAgent, ACL 2025](https://aclanthology.org/2025.acl-long.1575/) · [code](https://github.com/HiAgent2024/HiAgent) | The model groups steps by subgoal and can replace past details with a summary. | Keep the selected trip's details in focus. Retain references for reopening a past subgoal. The experiments concern steps within a long task. |
| [AgeMem, ACL 2026](https://aclanthology.org/2026.acl-long.981/) | The authors train an agent to manage short- and long-term memory with operations for writing, recalling, revising, compressing and removing information. | Direct precedent for learning memory management. Its training results do not tell us what an unmodified hosted model will do with the same tools. |
| [Freehand, Microsoft Research](https://arxiv.org/abs/2612.02442) | Frontier models control context and work strategy with a minimal harness. The evaluations cover computing, research, desktop and enterprise tasks. | Test a simple model-managed workspace as a baseline. The reported gains do not isolate memory management or measure interruptions in a room. |
| [CORPGEN, Microsoft Research](https://www.microsoft.com/en-us/research/blog/corpgen-advances-ai-agents-for-real-work/) | Interleaved office tasks expose interference, changing priorities and dependencies. The system combines selective recall, planning, context isolation and reuse of prior experience. | Test two similar unfinished requests and an unrelated urgent one. The combined system still completed only 15.2% of tasks in the reported 46-task setting. |

The last two studies motivate a comparison. Freehand asks how much workflow a capable model can choose for itself. CORPGEN asks what happens when many independent tasks compete. A single uninterrupted benchmark cannot settle both questions.

### Remembering a commitment without being asked

[TriggerBench, EMNLP 2026](https://aclanthology.org/2026.emnlp-main.1319/) compares direct recall with spontaneous action using matched contexts. A model can answer a direct question about a constraint and still fail to apply it when the opportunity comes, especially if another request competes for attention. The [released tests](https://github.com/KristenZHANG/TriggerBench-Official) include near misses and competing cues.

[Pro-Memory](https://arxiv.org/abs/2611.05731) is the closest research design to Postie's blocked request. It keeps the source of a pending intention, checks new information against its conditions, then separately decides how to contribute during ongoing work. The authors report better median results across five models on two text benchmarks. They identify multimodal cues and interacting long-term goals as open questions. A different design, [Remember When It Matters](https://arxiv.org/abs/2607.08716), uses another agent to send selective reminders to the acting model. Those internal reminders are distinct from speaking to a person. Test an extra model call only if the simpler approach repeatedly misses important cues.

**How much structure helped?** [PM-Bench, COLM 2026, Table 2](https://proceedings.colm.cc/paper_files/paper/2026/file/d4ecde5d18d36150c529d1b9c5f0d727-Paper-Conference.pdf#page=8) tested a simulated week of text interactions. These are selected published results. Macro Set-F1 averages how well the chosen actions matched the required set across eight models. False positives are counts summed across those runs.

| Setup | Macro Set-F1 | False positives |
| --- | ---: | ---: |
| Single agent baseline | 60.0% | 199 |
| Agent maintains pending tasks, cues and status in context | 62.8% | 134 |
| Agent can turn monitoring prompts on or off and select the interval | 65.1% | 178 |
| Automatic monitoring prompts every 60 simulated minutes | 56.6% | 422 |
| Automatic monitoring prompts every 30 simulated minutes | 57.8% | 489 |

The task list produced fewer false actions but its cross-day hit rate fell from 44.6% for the baseline to 37.5%. Optional monitoring reached 50.0%. The authors tested the list and optional monitoring separately. These results warrant measuring both omissions and excess actions. They provide no estimate of audible interruptions and no reason to use a particular cooldown in Home. The [PM-Bench repository](https://github.com/genglinliu/PMBench) includes the synthetic week, scoring code and reported runs.

For corrections, [Capture Is Easy, Forgetting Is Hard](https://aclanthology.org/2026.realm-1.43/) found that rewriting an entire list could remove unrelated pending items. Explicitly naming removals improved retention in its simulated mobility setting. A useful household test is cancelling one trip while preserving a second trip and its reminder.

## What changes when the assistant shares a room?

**People switch tasks without selecting a thread.** [Yang and colleagues' study of spoken multitasking](https://aclanthology.org/J11-1004.pdf) found that people sometimes continued directly after an interruption, sometimes repeated the last utterance and sometimes recapped a key detail. [SMCalFlow](https://aclanthology.org/2020.tacl-1.36/) represents references and revisions to prior decisions. For Postie, “make the second one earlier” needs the actual alternatives the listener heard, including which options were revised.

**Someone else's words may be relevant without being a request.** [Microsoft's Situated Interaction project](https://www.microsoft.com/en-us/research/project/situated-interaction/) studies people entering and leaving shared conversations. Its [multimodal addressee study](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/addressee_conf.pdf) found acoustic cues especially informative in that setup. Compare identical transcripts with different speakers, acoustic cues and preceding questions. Also test a shared, still-unanswered question where Postie can help without being named.

**Tracking another person's attention is a separate problem.** In [ProMemAssist](https://arxiv.org/abs/2507.21378), smart glasses estimated the wearer's working memory to time interventions. The [12-person study](https://kevinpjk.github.io/assets/pdf/promemassist_uist_2025.pdf) found more selective assistance and better engagement than an LLM baseline. A desk camera has a different viewpoint. [Memoro 2](https://arxiv.org/abs/2611.41402) followed ten older adults for ten days and found that usefulness varied by routine and social setting. These studies support testing timing with people.

**Robot memory predates LLMs.** [Zheng and colleagues' personal assistant robot](https://longtermpersonalizationhri.github.io/papers/PLOT-HRI19_paper_2.pdf) already treated a person's changing intention as a distinct memory. More recent [ProMemAgent](https://arxiv.org/abs/2610.27400) studies cues across video and audio. Meta's [Memo-Pro-Agent](https://github.com/facebookresearch/Memo-Pro-Agent) releases code that retrieves personal history from visual context and can withhold a reminder. It accounts for previous interventions. These are useful references for the repeated-offer problem. Neither benchmark establishes appropriate speech timing for a room with several listeners.

**Family members can disagree.** [SocialMemBench](https://arxiv.org/abs/2605.17789) uses synthetic groups including families. The four tested memory frameworks scored below uncompressed retrieval and full context with the same answering model. Keep the original words available for comparison. A shared preference, an exception for one person and an idea somebody merely proposed need different interpretations.

## What we can reuse

| Need | Existing project | Limit to test |
| --- | --- | --- |
| Save a corrected preference and recall its source | [Hermes notes](https://hermesagent.com/docs/user-guide/features/memory) and [session search](https://hermesagent.com/docs/user-guide/sessions) | Search spans the agent's archive. Test whose preference applies and which correction supersedes it. [Postie's worker](../Home/hermes_service.py) currently disables memory. |
| Give the agent editable working context | [Letta memory blocks](https://docs.letta.com/v1-sdk/memory/memory-blocks) or [Mastra working memory](https://mastra.ai/docs/memory/working-memory) | Mastra supports user and thread scopes. Choosing which thread a spoken reply means remains an interaction problem. |
| Resume an interrupted execution | [Google ADK resume](https://adk.dev/runtime/resume/) or [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) | These mechanisms can continue an identified workflow. A resumed tool can run again. Check account, cancellation and prior effect before retrying. |
| Evaluate what memory actually changed | [Mem2ActBench](https://aclanthology.org/2026.acl-long.370/), [ProEvent](https://arxiv.org/abs/2607.17701) and [π-Bench](https://github.com/JH427/Horizon-Pi-Bench) | Test tool arguments, evolving plans across noisy chats, and proactive discovery of unresolved needs separately from completion. |

## The smallest decisive comparison

The [December 15 Home test](tasks-and-connections.md#what-we-checked) lost a parcel request across a restart. Manually supplying the goal enabled one correct read in a later control. That identifies missing evidence at the point of resumption. It leaves open how the agent should choose the goal and which storage works best.

Keep [Home](../Home/core.py) as the single owner of effects and speech. Record the existing system as a reference. Then compare three variants with identical events, tools, delivered conversation, underlying request records, model and budget.

1. **Supplied context.** Give the model the current evidence and let it infer what is pending in one turn. Include an uncompressed control on the episodes that fit.
2. **Self-managed working memory.** Let the same model keep brief notes per open goal. It can update the next step, point to supporting evidence, suspend a goal or bring it back into focus. Never let a note alone prove that a tool ran or a listener heard something.
3. **Prospective memory.** Add the ability to nominate a future condition for reconsideration. When the environment changes, let the model judge whether that condition is satisfied and whether useful work can happen quietly. Keep explicit reminder deadlines and direct stops independent.

Test each situation twice, changing only the evidence that should change the decision.

| Same cue | Case A | Case B |
| --- | --- | --- |
| “Yes.” | Answer to a question just played by Postie | Answer to a person after Postie's question was interrupted |
| Mail access becomes available | Resume the pending ticket read once on the chosen account | An old setup attempt completed after the user changed accounts |
| “Back to the trip.” | Continue the single unfinished trip | Clarify between two open trips without losing either |
| Calendar update during conversation | Reconsider the trip when a new venue changes departure time | A duplicate update requires no repeat offer |
| Someone asks when to leave | Supply the verified time during an open pause | Another person already answered correctly |
| A second person enters | A shared grocery question can continue | A personal service result waits for its intended listener |

Run the same pattern with a library pickup and a corrected household preference. Include an overnight restart, duplicate returns and a late service result. Score direct recall, spontaneous follow-through, missed help, unwelcome or repeated speech, wrong-person or wrong-task actions, duplicate effects, time to first useful speech and tokens. Inspect service records and playback receipts separately. Keep [B1 and H2](../benchmarks/README.md) as regression checks. Prefer the simplest approach that improves follow-through on unseen cases without adding wrong actions or interruptions.

This is a literature and project review. The numerical results above come from the cited papers. No external benchmark was rerun. See the [separate H3 results](../benchmarks/evidence/household-v1.md) for the first Postie comparison.
