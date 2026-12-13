# Postie system architecture

**Decision record · December 2026 · physical baseline [v44B.15](https://github.com/zwobill/postie/tree/v44B.15)**

Use **Hermes Agent with hosted inference** for the first model-driven interaction. Reuse **Home Assistant** for household tasks that already have a native implementation. Postie owns the connection to the physical world, especially what it sees, when to speak and how to stop. Keep ROS 2 out of the first stationary experiment.

[Run the prototype](../Home/README.md) · [Household behavior](software-architecture.md) · [Acceptance cases](acceptance.md)

## 1. What ran

The [live experiment](../Home/assist_trial.py) exercises an entire task without waiting for a finished robot. Each test card is an 840 × 350 PNG. The text prompt describes the decision to make. Only the image contains the grocery clue.

```mermaid
sequenceDiagram
    participant T as Postie trial on Mac
    participant H as Hermes Agent
    participant O as Hosted OpenAI model
    participant A as Home Assistant Core
    participant V as Simulated visit
    T->>H: Household note image
    H->>O: Vision request via Codex account
    O-->>H: Grocery decision
    H-->>T: add or skip, item
    opt add
      T->>A: conversation.process with built-in English agent
    end
    T->>A: todo.get_items
    A-->>T: Incomplete items
    V->>T: Arrival and current visibility
    T-->>V: Printed prompt once or silence
```

| Test card | Hermes decision | Independent check | First run | Repeat |
| --- | --- | --- | --- | --- |
| Ran out of milk made from oats, please get more | Add oat milk | One incomplete item in Home Assistant | 16.84 s | 12.90 s |
| Already bought the milk, no more needed | Skip | The list still contains exactly one item | 11.69 s | 13.39 s |

These are four Hermes CLI wall times from two successful Mac runs with Hermes 0.20.4 configured for `openai-codex` and `gpt-6.3-astra`. They include client startup, image processing and network time. They do not establish typical model latency. The account is configured on the host through [Hermes provider settings](https://hermesagent.com/docs/integrations/providers). No local model runs on the Mac.

After the two calls a fresh synthetic visit printed “Hi! Want to check the shopping list?” once. Mute and expiry each suppressed it. A built-in check-off command left zero open items. Core 2026.12.2 ran in process with a temporary configuration, real conversation and shopping list integrations, and a stubbed HTTP listener. The image test used a real hosted model. The physical camera, spoken dialogue, durable task storage, a long-lived agent session and the network link between services remain untested.

**Design consequence.** Do not put a fresh CLI launch in the greeting path. Keep visit handling responsive. For a known task, offer the prompt immediately using current task state. For new visual context, measure a warm assistant session while the person is still visible. Cancel stale speech even if the task finished. The next comparison should time the same image on a warm client and through the direct provider interface when available.

## 2. What to reuse

| Component | Use now | Limit or next test |
| --- | --- | --- |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | Existing assistant with model providers and tool support. One image turn works through its CLI. | Try its [session API](https://hermesagent.com/docs/user-guide/features/api-server) for follow-ups. Evaluate [memory](https://hermesagent.com/docs/user-guide/features/memory), [skills](https://hermesagent.com/docs/user-guide/features/skills) and [scheduled tasks](https://hermesagent.com/docs/user-guide/features/cron) before implementing equivalents. |
| [Home Assistant Assist](https://www.home-assistant.io/voice_control/) | Native [shopping list](https://www.home-assistant.io/integrations/shopping_list/) and [to-do actions](https://www.home-assistant.io/integrations/todo/). It owns list state. | Prefer a standard service call for a known operation. Test the [Hermes integration](https://hermesagent.com/docs/user-guide/messaging/homeassistant) against a test instance before building a permanent bridge. Keep one writer for each action. |
| [OpenClaw](https://docs.openclaw.ai/automation/cron-jobs/how-it-works) | Alternative personal assistant with native automations. | Compare on the same two cards and a follow-up if Hermes cannot deliver the needed timing or tools. Running two assistants and two schedulers would complicate the first measurement. |
| [OpenCV](../Controls/Stationary/postie.py), SSH and macOS `say` | Reuse the existing face detector, paired Pi transport and playback. | Measure stills, a clip and speech over a real session. Use the [Reachy Mini conversation app](https://github.com/pollen-robotics/reachy_mini_conversation_app) as a reference for embodied interaction. Postie has different actuators. |
| [Pydantic AI](../Home/postie_home/agent.py) | Keep the small, independent typed OpenAI and Gemini comparison. Pydantic also validates visit events. | No plan to build the product's assistant on this experiment or add LangGraph. Reconsider orchestration libraries only after identifying a capability missing from existing assistants. |

**Two limits found in the native list test.** Repeating the same add command created duplicate open items. “What's on my shopping list?” returned an error in the tested English configuration, while `todo.get_items` returned the right list. Read service state to check uncertain writes. Do not rely on matching a success phrase. A future shared reminder can use [Local Calendar](https://www.home-assistant.io/integrations/local_calendar/) or one Hermes job according to who owns delivery.

**Voice.** The current physical demo speaks fixed text. Try a real hosted voice interaction next. [Assist Satellite](https://www.home-assistant.io/integrations/assist_satellite/) already models announcements and questions on supported devices. Postie is not yet an Assist satellite.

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

## 4. Integrating the real robot

Keep event framing and media transfer independent. [The event validator](../Home/postie_home/visits.py) accepts ordered version 1 events up to 512 bytes. Use SSH without a pseudo-terminal for a machine stream, with diagnostics on stderr. An invalid message or gap closes the current session. Construct the next one with `armed=False` until the Pi confirms observed absence. Continue capture updates and cancellation while waiting on the assistant. See the [device contract](software-architecture.md#first-interface-to-implement).

For the first real camera test, photograph the two test notes on the desk. Associate each image with the active visit and capture time. Measure time to first useful output with the USB camera on Pi 3B and Hermes on the Mac. Compare the model decision with the resulting list. Then try a voice follow-up in the same session. Give stop and visibility changes priority over delayed output.

**Future hardware.** When a suitable home computer is available, evaluate a [self-hosted model endpoint in Hermes](https://hermesagent.com/docs/integrations/providers) and [local speech through Wyoming](https://www.home-assistant.io/integrations/wyoming/). Use the same tasks to qualify offline operation then. There is no reason to run a local LLM on the current Mac.

**Rollback.** Exit the experiment. The temporary Home Assistant list disappears. The [First hello launcher](../Controls/Stationary/Start%20Postie.command), motor fixture and immutable `v44B.15` files remain independent. Hermes account selection persists separately in the user's local configuration.
