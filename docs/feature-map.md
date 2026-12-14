# Postie feature map

[How Postie decides to speak](software-architecture.md) · [Design review](system-design.md) · [Verification recipes](../.agents/skills/verify-postie/features/README.md) · [Acceptance cases](acceptance.md)

**Current milestone.** Can Postie notice a useful opportunity, do the requested task and avoid interrupting at the wrong time? Use Gemini 4 Hydrogen and Gemini 3.8 Flash TTS through Google ADC on the Mac. Live conversation works on the Mac. Physical iPhone testing and integration with household actions remain open.

## Where the bot runs

[Home/core.py](../Home/core.py) owns every live conversation and task. [Home/events.py](../Home/events.py) defines the input. [Gemini](../Home/gemini.py) and [Hermes](../Home/hermes_service.py) serve the core. See [H1 evidence](system-design.md#one-home-backend) and [run one Home](../Home/README.md).

## What a person can try

Each feature links to its entry points, commands and expected observations. The owner is the project skill responsible for changes.

| Outcome | What runs today | Evidence limit | Owner |
| --- | --- | --- | --- |
| [Publish a household fact](home-events.md) | The [household view](../Home/household.py) accepts any source and considers fresh updates at the next eligible turn. A [device adapter](../Home/device.py) owns Calendar and Reminders. | H2. HTTP, temporary Home Assistant automation and simulated inputs. One household, in-memory updates and no unsolicited device push. | [Home](../.agents/skills/postie-home/SKILL.md) |
| [Connect a Pi to Home](../Home/README.md#connect-the-pi) | [Pi terminal](../interfaces/pi.py) sends questions or USB camera observations and displays replies | H1. Hosted text on Mac, replayed camera loss. Physical Pi camera pending. | [Device](../.agents/skills/postie-device/SKILL.md) and [Home](../.agents/skills/postie-home/SKILL.md) |
| [Talk to Postie on a Mac](../.agents/skills/verify-postie/features/phone.md#driving-it-on-a-mac) | Continuous live mic, spoken interruption, arrival and attention cues | M1 to M3. Test gaze, echoes and response latency in the room. | [Device](../.agents/skills/postie-device/SKILL.md) and [Home](../.agents/skills/postie-home/SKILL.md) |
| [Ask for a service](../.agents/skills/verify-postie/features/phone.md#daily-tasks) | Home sends the request and context to [Hermes for setup](system-design.md#service-setup). Clarify ambiguity and preserve the chosen service. | [M4 variations](acceptance.md#changing-a-feature). Skill lookup and two MCP reads tested with fixtures. Account authorization and resumption pending. | [Home](../.agents/skills/postie-home/SKILL.md) and [Reviewer](../.agents/skills/postie-reviewer/SKILL.md) |
| [Use local day tools](../iOS/README.md#manage-your-day) | Home resumes a calendar request or approves one reminder command after a tap | M4. Read and retry with fixtures. Verify actual account, meeting and reminder separately. | [Device](../.agents/skills/postie-device/SKILL.md) and [Home](../.agents/skills/postie-home/SKILL.md) |
| [Interact on iPhone](../.agents/skills/verify-postie/features/phone.md) | Animated face, front camera, microphone, speech, keyboard and a live Mac bridge | I1 to I3. Simulator and hosted model tested. Real phone pending. | [Device](../.agents/skills/postie-device/SKILL.md) and [Home](../.agents/skills/postie-home/SKILL.md) |
| [Replay the frozen kit greeting](../.agents/skills/verify-postie/features/greeting.md) | USB camera on Pi 3B, OpenCV and Mac speech over SSH | V1 to V3 cover replay and detector logic. Verify sound and timing on the desk. | [Device](../.agents/skills/postie-device/SKILL.md) |
| [Inspect or preview the kit](../.agents/skills/verify-postie/features/kit.md) | Assembly and wiring guides, projection cards, drive dry run and simulated motor tests | K1 covers files, previews and simulation. Physical fit, power and stopping still require a bench. | [Device](../.agents/skills/postie-device/SKILL.md) |

## Official benchmarks

Run [the catalog](../benchmarks/README.md) from the repository root. These rows describe isolated evaluations. Real hosted inference can be part of an evaluation. A passing score alone says nothing about delivery through the device.

| Question | Evaluated path | Evidence limit | Owner |
| --- | --- | --- | --- |
| [How does the actual Home Core behave?](../benchmarks/datasets/README.md) | [H2 episodes](../benchmarks/datasets/home-v1/episodes.json) run the real HTTP handler with simulated devices, optional live Gemini and a temporary Hermes profile. | [Measured results](../benchmarks/evidence/home-v1.md). Text scores cannot establish speech quality or household usefulness. | [Home](../.agents/skills/postie-home/SKILL.md) and [Verify](../.agents/skills/verify-postie/SKILL.md) |
| [Service handoff](../benchmarks/README.md#verify-the-app-handoff) | Real bridge, synthetic MCP operations and server-side call log | M4. Inspect speech and exact reads. Authorization and playback require separate checks. | [Home](../.agents/skills/postie-home/SKILL.md) |
| [Add a grocery from a note](../.agents/skills/verify-postie/features/shopping.md) | Hermes reads two generated images through OpenAI. Home Assistant adds oat milk once and checks it off. | A1 uses real inference and a temporary list. A2 prints a prompt for a simulated arrival. | [Models](../.agents/skills/postie-models/SKILL.md) for vision, [Home](../.agents/skills/postie-home/SKILL.md) for the action |
| [Pick up the right topic](../.agents/skills/verify-postie/features/topics.md) | Background observations, skill discovery, session search and a checked list write. Add a library notice through YAML and Markdown. | [A6](system-design.md#finding-a-topic-without-a-chat-window) uses synthetic events, past messages and playback context. A7 needs a live exchange. | [Home](../.agents/skills/postie-home/SKILL.md) |
| [Switch the assistant runtime](../.agents/skills/verify-postie/features/topics.md#compare-runtimes) | Replay the same interaction and previously learned procedures through Hermes or Freehand. | [A8](system-design.md#how-replaceable-is-hermes) tests a small supplied history. Migrating real family history and ongoing tasks remains untested. | [Architect](../.agents/skills/postie-architect/SKILL.md) |
| [Remember a preference after restart](../.agents/skills/verify-postie/features/topics.md#test-memory-across-restarts) | Correct a product, edit a rule, switch runtimes and check the resulting list. Separately query an archive. | [A9 and A10](system-design.md#memory-and-editing-after-a-restart) use fresh processes, explicit feedback and synthetic data. Long-term retention remains open. | [Home](../.agents/skills/postie-home/SKILL.md) |
| [Learn from a correction](../.agents/skills/verify-postie/features/improvement.md) | Hermes edits a task skill and its own editing instructions. Reuse the selected versions in a fresh trial. | [R1 to R3](system-design.md#learning-from-a-correction) use fictional feedback and live inference. Both task skills improved. The editors tied. | [Home](../.agents/skills/postie-home/SKILL.md) |
| [Avoid a late greeting](../.agents/skills/verify-postie/features/late-reply.md) | A temporary Home Assistant automation filters delayed results. Postie suppresses a repeated opener. | E1 tests the filter in isolation. E2 combines real image calls with controlled event order and simulated presence. | [Home](../.agents/skills/postie-home/SKILL.md) |
| [Ask a typed question](../.agents/skills/verify-postie/features/question.md) | Independent OpenAI or Gemini text command with optional preview | C1 and C2 use mock transports. Each direct live route requires its own account key. | [Models](../.agents/skills/postie-models/SKILL.md) |

## What to prove next

The [desk trial plan](desk-trial-plan.md) connects these outcomes in three stages. Start with a real iPhone image and an audible offer that can be cancelled while a response is pending.

| Order | User outcome | Missing capability and exit test | Owner |
| --- | --- | --- | --- |
| 1 | Postie notices a real task | A3. Send a current camera observation with the correct visit. Test a useful note and an unrelated object. | Device and Models |
| 2 | Postie speaks at the right moment | [A5](software-architecture.md#next-experiment-on-the-desk) compares arrival and later opportunities using the person's own ratings. E3 tests cancellation after a proposed offer. | Home and [Experience](../.agents/skills/postie-experience/SKILL.md) |
| 3 | A family member can answer or interrupt | A4. Continue one assistant session, correct a list item by voice and interrupt playback. Compare LiveKit with the simpler path. | Experience and Home |
| 4 | A request takes effect once | C3. Lose the acknowledgement after a successful write. Reconcile the actual list before retrying and verify one item. | Home |

The [architect](../.agents/skills/postie-architect/SKILL.md) owns platform decisions. [Verify Postie](../.agents/skills/verify-postie/SKILL.md) collects evidence. The [reviewer](../.agents/skills/postie-reviewer/SKILL.md) checks that the product claim matches the evidence.

## Later milestones

Evaluate [memory across days and people](home-agent.md) before adding another store. A future home computer can host inference. Test full offline use then. Motion, automatic projection and a moving head remain separate hardware work. The frozen 44B.15 head is fixed.
