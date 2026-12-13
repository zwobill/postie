# Postie system architecture

**Decision record · December 2026 · physical baseline [v44B.15](https://github.com/zwobill/postie/tree/v44B.15)**

**Use Python and Pydantic AI on the home computer. Keep ROS off the first Pi.** A greeting needs a fresh observation and a household rule. A conversation needs inference. A wheel needs timely feedback even when the network stops. Give each job a separate path.

[Run the prototype](../Home/README.md) · [Household rules and milestones](software-architecture.md) · [Test cases](acceptance.md)

## 1. Deployment

| Where | Runs now | Next responsibility | Excluded |
| --- | --- | --- | --- |
| Pi 3B, Raspberry Pi OS | OpenCV USB capture, local visit detection, separate Pimoroni motor test | Minimal visit events, capture status and a local stop independent of the host | LLM, API credentials, transcript storage, ROS installation |
| Mac, Python 3.12 | Existing SSH launcher and macOS speech. Separately, the [home trial](../Home/) replays visits and runs a typed question through Pydantic AI | Connect live events to the coordinator and add cancellable local playback | Model weights, vector database, raw room video, unattended service |
| Selected online provider | OpenAI or Google Gemini adapter. Wire format tested using mock transports | One user-approved text question at a time | Background calls, sensor streams, private memory, device access |
| Future household computer | Design target only | Run the coordinator, local speech and open-weight model after measuring them on the chosen hardware | Required vendor sign-in or internet service during home use |
| Future robotics computer | Optional Linux development and simulation target | ROS 2 control and odometry when physical evidence justifies it | LLM access to velocity topics or the motor bus |

The Mac coordinates. It does **no language model inference**. No Pi operating system change, container runtime, GPU, microphone or motor board is required to try the home software.

```mermaid
flowchart TB
  subgraph pi["Pi 3B · device"]
    cam["USB camera"] --> detector["OpenCV + visit timing"]
    check["Supervised drive test"] --> driver["Pimoroni library + watchdog"]
    driver --> wheels["Two encoder motors"]
  end
  subgraph host["Mac today · family computer later"]
    replay["Synthetic events"] --> visits["Pydantic event validation"]
    visits --> policy["Household rules"]
    policy --> greeting["Fixed greeting or silence"]
    greeting --> output["Output decision"]
    human["Typed request"] --> consent["Preview and permission"]
    consent --> agent["Pydantic AI · single turn"]
    agent --> candidate["Untrusted text candidate"]
    candidate --> output
    output --> terminal["Private terminal"]
    output -.-> speech["Cancellable local speech"]
    memory["Future scoped SQLite data"] -.-> policy
  end
  detector -.->|planned SSH event stream| visits
  agent <-->|one selected route| cloud["OpenAI or Gemini"]
  agent -.->|future local route| inference["Household inference server"]
```

Solid paths describe separate runnable trials. Dashed paths are planned. The original camera demo still speaks fixed lines through its original launcher. The replay prints the greeting. Neither path sends observed visits to an LLM. There is deliberately no connection from conversation to the motor test.

## 2. What to reuse

| Decision | Why this fits now | When to revisit |
| --- | --- | --- |
| Python 3.12, `asyncio`, Pydantic 2, [uv lockfile](../Home/uv.lock) on the host | Typed validation, cancellation and repeatable dependencies without a daemon. Keep the Pi on its OS camera packages. | Move a measured hot path to another process if it delays cancellation or sensing. |
| [Pydantic AI](https://pydantic.dev/docs/ai/models/openai/) with its slim OpenAI extra | One small agent, explicit limits, typed output options, an injected SDK client and [built-in test doubles](https://pydantic.dev/docs/ai/guides/testing/). Both selected providers can use the same text transport. | Adopt [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) when a real task must pause for human approval, survive restart and resume across multiple steps. First define what checkpoints may contain. |
| OpenSSH and versioned newline-delimited JSON | The existing launcher already authenticates to the Pi. One device and one host need no discovery daemon or broker. | Evaluate a broker when multiple independent consumers need fan-out. Never retain transient presence or motion messages for replay. |
| OpenCV and [Pimoroni’s Inventor HAT Mini library](https://github.com/pimoroni/inventorhatmini-python) | Reuse capture, face detection, encoder handling and the HAT driver. Keep the existing bench program intact. | Add a Picamera2 capture adapter for the ribbon camera. Use the same visit tests for both camera inputs. |
| macOS `say` for current fixed phrases | Already works with the launcher. It avoids adding an audio stack to the Pi for the bench. | On dedicated equipment, evaluate [Wyoming with Whisper and Piper](https://www.home-assistant.io/integrations/wyoming/) for local speech. Start with push-to-talk and a visible recording indicator. Verify offline voices and model licenses. |
| SQLite on the future home host | A small set of preferences and reminders needs ownership, expiry and deletion. Relational queries are adequate. No database is opened in the trial. | Add local search only after measured retrieval failures. Any index must honor the same access and deletion rules. |

**Keep the application logic small.** Postie owns what counts as a visit, whom an answer is for, what the user permitted, how to interrupt and what happens on failure. Libraries handle model protocols, validation, speech engines, camera processing and robot kinematics. The six project skills divide engineering work. The running system does not launch six AI agents.

## 3. Why ROS 2 is a separate decision

**Today** the only motion code is [one supervised pulse](../Controls/drive.py). The wheels are not needed to test a greeting. ROS would introduce another installation, lifecycle, discovery and hardware integration task before it solves a current problem. We have not benchmarked ROS on this Pi. The decision is based on workload and integration cost.

**Adoption trigger** — when a supervised real chassis has measured encoder direction, counts per turn, wheel geometry and stop behavior, and we need odometry, simulation or a second motion consumer, prototype **ROS 2 Lyrical Luth** on a separate Linux target. [Lyrical is an LTS release through May 2031](https://github.com/ros2/ros2_documentation/blob/lyrical/source/Releases/Release-Lyrical-Luth.rst). Its [supported platforms](https://github.com/ros2/ros2_documentation/blob/lyrical/source/Releases/lyrical/supported-platforms.rst) include Ubuntu 26.04 on arm64 and amd64 at Tier 1. The existing Raspberry Pi OS installation is a different environment. Recheck platform and dependency availability at adoption.

| ROS component | Responsibility | Verification before hardware |
| --- | --- | --- |
| URDF, `robot_state_publisher` and RViz | Describe `base_link`, two wheel joints and the camera transform from measured geometry | Confirm axes, radius, separation and positive rotation against the physical chassis |
| `ros2_control` controller manager and [DiffBot example](https://control.ros.org/lyrical/doc/ros2_control_demos/example_2/doc/userdoc.html) | Start with mock joints. Reuse the hardware interface pattern for two velocity outputs and measured position or velocity feedback | Simulate straight travel, opposing wheel speeds, stale commands and activation after a fault |
| [`diff_drive_controller`](https://control.ros.org/lyrical/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html) | Convert stamped body velocity to wheel references and encoder feedback to odometry. One publisher owns the odometry transform. | Compare odometry to independent measurements, check limits and command timeout |
| Postie hardware adapter | Convert between joint units and calibrated encoder readings. Keep the motor controller and watchdog physically local. | Disconnect the link and stall the host with wheels raised. Require measured stop and explicit rearming. |

Keep ROS and hardware control co-located on a suitable robot-side controller when possible. A remote ROS experiment must use a bounded link to a local supervisor. The existing CLI pulse program is unsuitable as a continuous hardware interface. Never run two writers against the HAT. Model text cannot command ROS, publish velocity or feed a watchdog. The LAN is outside the fast feedback loop.

[Nav2](https://github.com/ros-navigation/navigation2) waits for a real floor-navigation requirement, localization, obstacle and drop detection, and validated stopping. Encoder odometry alone cannot detect a desk edge. No autonomous desktop driving is proposed.

## 4. The two paths that can run today

### Local visit policy

[Visits](../Home/postie_home/visits.py) accepts a strict version 1 event up to 512 bytes. A trusted caller supplies the host session and monotonic time. The replay starts a fresh session at sequence 1. A gap, malformed message or unsupported version closes the session. Another session or a duplicate cannot rearm it.

A valid arrival offers one greeting. The host consumes that offer once after checking freshness and quiet state. Visibility expires at two seconds. Losing sight vetoes a pending greeting. A confirmed departure rearms the next visit. On reconnect construct the session with `armed=False` until the Pi reports an observed empty interval. A silent camera is insufficient. [V1–V3](acceptance.md) cover the desired behavior.

**Live transport is the next integration.** Use SSH without a pseudo-terminal for the machine stream. Pin the paired host key. Keep stdout for events and stderr for diagnostics. Bound line length before buffering and reject duplicate keys at the framing boundary. The host should issue a fresh unpredictable session ID and periodically acknowledge capture. Use a separate control path for pause and stop. If the host dies or the camera blocks, the device must terminate capture without waiting for the next frame. No capture indicator may claim “off” until confirmed.

### One agent, one authorized question

[The CLI](../Home/postie_home/__main__.py) takes typed input in an interactive terminal. [The adapter](../Home/postie_home/agent.py) uses Pydantic AI's `OpenAIChatModel` with the asynchronous OpenAI SDK for both [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create/) and [Google's compatible API](https://ai.google.dev/gemini-api/docs/openai). This common subset keeps the first comparison small. Use provider-native adapters later if a required feature lacks compatible semantics.

1. Select one provider and account-enabled model. Show the fixed endpoint, model, instructions, text and settings. Require `SEND` on each new turn. Input stays out of shell arguments. Terminal scrollback remains visible.
2. Create one agent with no tools or saved history. Limit to one request, zero retries and 512 completion tokens. Allow 20 seconds for the request. Disable framework update checks and automatic redirects. Keep tracing unconfigured.
3. Compare the outgoing JSON against the preview in a request hook. Refuse endpoint or body drift. Never fail over to a different host. Send `store=false` for OpenAI. Credentials and ordinary HTTP metadata still reach the selected provider. [Provider retention rules](https://developers.openai.com/api/docs/guides/your-data/) apply.
4. Return bounded plain text to the private terminal. Reject tool calls, control characters and truncated replies. Suppress provider exception details. Control-C cancels the waiting client. A submitted request can still be processed or billed.

These are separate entry points. The hosted path has no camera, family store, microphone, speaker or wheel interface. A synthetic question is appropriate for this trial. It has no automatic sensitive-text classifier.

## 5. How this grows into an agent

A language model becomes useful when a person asks, “Remind me to bring the music book after school.” The following design **is not enabled** in the one-turn trial.

| Step | Reusable component | Postie's decision |
| --- | --- | --- |
| Understand | A Pydantic AI typed output such as `ProposeReminder` or `AskForTime` | Resolve ambiguous time, audience and time zone with the person. A proposal has no side effects. |
| Authorize | Local session and validation code | Check the authenticated member, purpose and audience. Show the actual reminder, due time and destination. Require an explicit save. |
| Commit | SQLite transaction and unique operation ID | Save once under the member's scope. A retry cannot create a duplicate. Do not give the agent a database connection. |
| Deliver | Local scheduler and the visit policy | Recheck expiry, quiet hours and audience. A private reminder goes to an authenticated private surface. A shared speaker or projector receives only content authorized for the room. |
| Forget | Transactional deletion | Remove the record, pending delivery and any derived data. Recheck after restart and define backup expiry before enabling backups. |

A member's identity must come from a separate local authentication step. Faces are transient presence signals. In a shared room, a second person can enter without a new visit event. The first tools to evaluate should be scoped reads of a synthetic calendar. Keep unrestricted shell, raw SQL, GPIO and arbitrary web access outside the agent.

## 6. Growing without replacing the Pi

**Host lifecycle.** The next coordinator will use a single `asyncio` event loop with independent tasks for observation, cancellation, model calls and output. Use a bounded queue, coalesce redundant visibility refreshes, prioritize stop and fail closed on loss of ordered lifecycle events. A cancellation increments a turn generation. Before speech begins or resumes, compare that generation, session, current audience, quiet state and deadline. Drop late completions. Display actual camera and provider status separately.

**Future inference.** Place an open-weight LLM on a dedicated household computer. Evaluate [vLLM's compatible server](https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/) against its real hardware, supported model, latency and power draw. Add a separate local-only adapter with its own address and credentials. Do not redirect a hosted SDK carrying a cloud key. Bind privately on the host or use an authenticated household service. Disconnect the WAN and run [O1 and O2](acceptance.md) with live input, real generation, speech playback, interruption and memory. A DGX-class box is a candidate, not a dependency.

**What earns the next change**

| Milestone | Demonstration | Evidence still needed |
| --- | --- | --- |
| Current trial | Replay visits and exercise both hosted request formats without contacting providers | One explicitly approved live synthetic question on the chosen provider before promising compatibility with a specific model |
| Live presence | Pi events replace text parsing, Mac decides greeting or silence | Pi CPU, memory, frame loss, time to first greeting, time to quiet, repeats and actual capture release on host failure |
| Voice and memory | Interruptible playback and one consented reminder | Verify guest privacy, cancellation during delayed replies, restarts and deletion. No continuous listening by default. |
| Optional motion | ROS DiffBot simulation followed by a supervised hardware adapter | Encoder accuracy, watchdog behavior, physical stops, power and thermal measurements, independent of the LLM |
| Family installation | Pair locally, pause, unpair, restore and operate without WAN access | A non-developer can identify the active sensors and where processing occurs, with no vendor login needed for normal offline use |

**Rollback** — stop the trial process. The original [First hello launcher](../Controls/Stationary/Start%20Postie.command), motor fixture and immutable `v44B.15` downloads remain independent.
