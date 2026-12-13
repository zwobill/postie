# Software design for a family-owned Postie

[Current goal](../AGENTS.md) · [Stack and ROS 2 decisions](system-design.md) · [Run the prototype](../Home/README.md) · [Test scenarios](acceptance.md)

## What the family should experience

Someone walks up to the desk. Postie notices them, sees a note asking for more groceries and offers something useful. “Looks like we’re out of oat milk. Want me to add it?” They can answer normally, ignore the offer or walk away. Postie should remember what happened when the conversation continues. Repeating a greeting on every frame would spoil the experience.

Validate that interaction with real OpenAI or Google Gemini inference today. Test the sense of timing, the quality of the response and whether the requested action actually happened. The family-owned offline installation is a future milestone.

## What works and what remains separate

| Part | Implemented | Still to demonstrate |
| --- | --- | --- |
| [First hello](../Controls/Stationary/Read%20me.md) | Pi 3B watches the USB camera. The Mac launcher speaks a fixed phrase over an SSH session. | A real view and spoken reply reaching the same assistant session |
| [Live assistant experiment](../Home/assist_trial.py) | Two rendered notes go through Hermes and hosted OpenAI vision. Home Assistant maintains a temporary shopping list. A simulated visit produces a printed offer. | A real room, changing views, multiple turns, persistent tasks and speech |
| [Visit policy](../Home/postie_home/visits.py) | Replayed events control one greeting, mute, loss of visibility, expiry and reconnects. | Structured Pi events and interruptible speech while inference is running |
| [Provider experiment](../Home/postie_home/agent.py) | Separate typed OpenAI or Gemini question using Pydantic AI. Request tests use simulated transports. | A working API account for any direct route being evaluated |
| [Drive](../Controls/drive.py) | A separate supervised motor pulse | Physical bench measurements before any change to motion control |

The image test uses a written request that already asks for more milk. It tests the action before a later visit. The spoken offer in the opening scenario, including the person's answer, is proposed behavior.

## Division of work

```mermaid
flowchart LR
  P["Pi • camera and presence"] --> H["Mac • visit timing and speech"]
  H -->|text, image, audio or clip| A["Existing assistant • Hermes"]
  A <-->|inference| L["OpenAI or Google Gemini"]
  A -->|task or response| H
  H <-->|action and observed state| T["Home Assistant • household tools"]
  H --> S["Voice or display"]
```

The diagram shows the intended full interaction. The Pi uses its 1 GB of RAM for capture and device work. The Mac runs clients and plays speech. Neither runs an LLM. Keep a camera event lightweight for timing, and attach a still or stream media separately when the task needs it. Test actual model support before choosing a live video or audio transport.

Hermes can carry the conversation and select a task. Start with native assistant capabilities for tools, history, scheduling and memory. Home Assistant owns shared state such as the shopping list. Postie supplies the physical context, decides when to start or stop talking and checks the result of each action. Avoid duplicating any of those stores or loops.

## First interface to implement

[Visit](../Controls/Stationary/postie.py) observes a frontal face for at least one second and three detections. A group counts as one visit. Ten seconds of observed absence rearm the detector. Long gaps cannot establish departure. The existing launcher consumes human-readable lines. Start by adding an opt-in structured stream over SSH while retaining the launcher.

```json
{"v":1,"session":"demo-7","seq":12,"visit":3,"event":"arrived"}
```

- Assign a fresh session on connection. Increment `seq` once per event. Keep machine messages separate from diagnostics. A visit number is local to that session.
- `arrived` makes a greeting eligible. `visible` refreshes visibility. `lost` suppresses a pending greeting. `departed` follows observed absence. `stopped` and disconnect cancel pending work. Wait for a confirmed empty interval on reconnect.
- Refresh once per second to start. The replay expires visibility after two seconds without an update. Measure this on hardware. Continue processing visibility and interruptions while a cloud call runs. A reply that returns after a departure should never start talking to an empty desk.
- Associate media with the current visit and capture time. Send a useful frame or clip to the hosted model. Keep binary data outside the 512-byte event format. Drop obsolete frames instead of building a backlog.
- If a task completes while the person walks away, keep the actual action result and drop the old speech. Before retrying an uncertain write, read the list. Repeated adds can create duplicate entries.

## What to build next

1. **Measure the interaction.** Run the live image trial. Measure capture, assistant startup, first useful output, list update and speech start separately. Try a persistent assistant session to reduce startup time. Reuse the same notes to compare results.
2. **Make the robot see the task.** Replace the rendered card with a Pi camera image. Vary lighting, distance and whether the note actually asks for something. Compare a still with a short clip if motion matters.
3. **Make it conversational.** Bring the camera, visit stream and assistant together on the Mac. Start with a prompt tied to the current scene. Continue the same conversation through a reply and a verified action. Interrupt midway, leave and return. Measure whether the behavior feels welcome.
4. **Move inference home later.** Revisit the model endpoint and local speech on capable household hardware. A DGX Spark–class computer in 2027–2028 is a planning example. Test fully offline operation at that stage. The present prototype can depend on the internet.
