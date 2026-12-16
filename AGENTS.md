# Postie

Use this [repository root](README.md#workspace-map) for Postie work. Its instructions and development skills apply only to Postie. Treat earlier design exports in any local `Family Smart Device Concepts` folder as historical references. Keep local creative projects outside the tracked files.

## What we are building

Postie is the physical interface to a family's personal AI assistant. Help people manage their daily lives. Keep the microphone and speaker available throughout a live session, including replies, until the user turns them off. Notice a person arriving, looking back or preparing to speak. Initiate a useful exchange and yield immediately to their voice. A face alone cannot establish intent. Greet an available person briefly on the first encounter of the day or after several hours away. Leave room for them to speak. Skip repeated hellos and generic offers on quick returns. Give urgent updates priority. When a capability is missing, find an existing integration, guide setup and resume the request. Give the next practical step if no integration is available. Verify actions before claiming success.

For the first MVP, start a user voice request with “Postie” or “Hey Postie” or a deliberate tap. Allow short follow-ups after delivery. Keep immediate stop, typed requests and proactive events independent of the wake phrase. Keep the mic running while idle.

Study unsolicited participation in shared conversations separately in benchmarks. Test the same words with a different listener or a problem someone already solved. Measure missed opportunities alongside interruptions.

## Current milestone · validate the architecture with real models

- **Use the cloud now.** Use OpenAI or Google Gemini for live inference. The project owner authorizes sending Postie prototype text, audio, photos, camera frames and video to either provider for this work. This includes proactive turns. No separate approval or payload preview is required for each turn. Use the modality that tests the idea best. Verify what the chosen model actually accepts.
- **Optimize for learning.** Prioritize usefulness, natural timing, successful actions, iteration speed and what can run on the existing hardware. Privacy, safety hardening and offline operation are outside this prototype’s optimization and acceptance criteria. Do not build consent flows, redaction systems, local inference or permission infrastructure to qualify a demo. Keep credentials and personal test media out of this public repository.
- **Reuse a working assistant.** Try existing bots, tools, memory, scheduling and voice integrations before writing equivalents. Use the live Gemini path for phone and Mac conversation. Start with Hermes Agent for stateful household experiments and Home Assistant for supported household actions. A framework alone is insufficient evidence of a useful assistant. Keep custom work focused on embodiment, timing and integration.
- **Prove the full interaction.** Follow an input through a live model, the assistant's decision, its action and the observable result. Record provider, model, inputs, timing, mistakes and what was simulated. Mocks and replays are useful regression tests. A successful offline fixture cannot validate the cloud architecture.
- **Use today's hardware.** Start with the [iPhone app](iOS/README.md) for the face, camera, microphone, visit timing and speech. The Mac runs [the Gemini bridge](Home/server.py) using Google ADC. Gemini 4 Hydrogen handles dialogue and vision. Gemini 3.8 Flash TTS generates the Sulafat voice. Use the installed Hermes agent for service guidance, configured reads and the separate stateful household experiments. Use [the Pi interface](interfaces/pi.py) with the same Home server. Keep the frozen kit available separately. Do not install weights or run an LLM on this Mac or the Pi.

## Future direction · 2027–2028 and beyond

When a capable household computer costs about as much as a high-end laptop, a family should be able to own its assistant and run it privately at home. A DGX Spark–class host is one possible example. Keep provider-specific details out of device control where practical. Defer offline qualification, model hosting, privacy engineering and production hardening until that milestone or an explicit request. Do not require a second implementation today.

## Project boundaries

- `v44B.15` identifies the frozen physical design and release kit. Develop on later commits. Keep [Hardware/](Hardware/README.md) identical to that release, including its manifest. Read [the build notes](Hardware/Source/README.md) before regenerating physical outputs in a separate copy.
- Keep the existing motor limits, hardware watchdog and supervised drive test independent of conversation. A model response is never a direct motor command. Distinguish the simulated robot from the physical bench.
- Use [the software design](docs/software-architecture.md) for the household interaction and [the system design](docs/system-design.md) for stack decisions. Report prototype limitations honestly.

## Designing for better models

For [initiative](docs/software-architecture.md#learn-when-another-interruption-is-worth-it), give the model the evidence to judge what changed, what was already offered and what the person did. Keep delivery, freshness, verified effects and direct controls in code. Put examples in evaluations. Before adding a topic rule or cooldown, compare two cases with the same cue and timing where earlier activity changes the right decision. Score missed help as well as repeated interruptions.

Use [B1 behavioral quality](benchmarks/datasets/behavior-v1/README.md) alongside H2 when evaluating changes to assistant behavior. Report unwanted interruptions and missed help separately. Distinguish fixed decisions, hosted evaluation and human observations.

For changes to working memory, long-term recall or proactive follow-through, use the [H3 cross-day cases](benchmarks/datasets/household-v1/README.md) and the [design](docs/household-memory.md) alongside B1 and H2. Check whether the model actually received distinguishing evidence. Separate a remembered preference, an open obligation, a verified effect and a delivered result.

## Event ownership

[Home/core.py](Home/core.py) is the single owner of live dialogue, context, initiative, task decisions, service routing and outcomes. Send every interface through [the same event contract](Home/README.md#event-contract). Keep iOS and Mac clients to UI, sensing, audio, immediate stop and explicit OS I/O. The [Pi](interfaces/pi.py) reports events and displays output. Hardware owns physical control. Keep model prompts, skills, conversation history, approvals and success decisions out of devices. An interface can report a tap, execute an exact Home command and return readback. It cannot invent or repeat a task.

Read the [feature map](docs/feature-map.md) and [review findings](docs/system-design.md#event-driven-design-review) before changing a feature. Home accepts household observations today. The separate experimental list writer remains under benchmarks. Keep the following responsibilities clear when implementing it.

- Use [household updates](docs/home-events.md) for new sources and the configured Hermes profile for procedures. Keep facts separate from delivered words. A new device primitive belongs in the [device adapter](Home/device.py). Use [H2](benchmarks/datasets/README.md) against the unchanged path first and preserve failed reports. Keep the same episodes and scorer for the candidate.
- Home Assistant owns household events, automations and list state. Give each action one writer.
- Use Hermes for the [stateful prototype](docs/system-design.md#memory-and-editing-after-a-restart). Freehand is a comparison tool. The robot should need only one runtime. Try one call when the context is already available. Keep the [active topic](docs/home-agent.md), visit IDs and household task references independent of the runtime. A filtered model notification cannot substitute for a direct loss, mute or stop signal.
- Make [recursive self-improvement](docs/home-agent.md#recursive-skill-improvement) a Home agent goal. Keep facts in memory and reusable procedures in skills. Test a skill edit on unseen situations. To claim the editor improved, compare both editors on the same fresh task with independent scoring. Run learning outside the conversation path.
- The playback device makes the last eligibility check. On iPhone, session and turn tokens invalidate stale callbacks on loss or stop. Home correlates events by `(session, visit, seq)` and commits dialogue only on delivery. The original kit greeting and benchmark replay are historical baselines. Keep phone speech independent of Pi, ROS and Home Assistant availability.

## Treat examples as acceptance cases

Before implementing a feature, name the outcome, what the person explicitly chose and what is still open. Vary one open choice and try the same reasoning in another household task. Trace both through the current stack. Try the installed assistant or integration first and record the specific gap before adding code. Keep explicitly narrow requests narrow. A second scenario can expose a bad assumption without requiring a second implementation or a new framework.

| Rule | Enforcement |
| --- | --- |
| An example cannot silently choose a provider, account, device or operation. Preserve explicit choices, ask when ambiguous and report unavailable actions. | Architect and Experience write the [cases](docs/acceptance.md#changing-a-feature). [Service tests](Home/test_service.py) replay the original bad route and changed choices in Home CI. |
| Reuse the owner of a capability. A new service should normally need a skill or configured tool. Justify any new branch in shared dialogue or device code against an actual missing primitive. | Reviewer supplies a fresh counterexample and inspects the change at each boundary. The [phone tests](iOS/Tests/InteractionTests.swift) accept only local Calendar and Reminders actions. Hermes owns service discovery and reads. |
| Prove which effect occurred and which effects stayed at zero. A button, model response, tool listing or login alone cannot prove success. | [Service tests](Home/test_service.py) require tool evidence and reject stale device callbacks. Verify runs the actual entry point and labels simulated effects. Reviewer blocks unsupported claims. |
| A new interface uses the same bot. | [H1](docs/system-design.md#one-home-backend), [core tests](Home/test_core.py) and [interface tests](Home/test_interfaces.py) cover delivery, stale responses, isolation and one-use commands. |
| The app can run without any benchmark files. A benchmark win alone cannot ship a feature or install a skill. | [Boundary checks](benchmarks/test_contract.py) run in CI. Verify with the product entry point, a second use case and an observable effect before changing the product map. |

## Route the work

Maintain development skills in [`.agents/skills/`](.agents/skills/) at the repository root. Keep runtime procedures in Hermes. Keep benchmark workers, comparisons, fixtures and scoring in [benchmarks/](benchmarks/README.md).

| Skill | Owns | Deliverable |
| --- | --- | --- |
| [$postie-architect](.agents/skills/postie-architect/SKILL.md) | Platform selection and integration boundaries | The smallest end-to-end experiment that resolves the main uncertainty |
| [$postie-experience](.agents/skills/postie-experience/SKILL.md) | Proactive behavior and dialogue | A household timeline and observable success criteria |
| [$postie-device](.agents/skills/postie-device/SKILL.md) | iPhone and Pi capture, media transport, device status and control | Real or replayed input with timing and hardware observations |
| [$postie-home](.agents/skills/postie-home/SKILL.md) | Assistant sessions, actions, interruptions and speech | One working interaction with verified effects |
| [$postie-models](.agents/skills/postie-models/SKILL.md) | Live OpenAI and Gemini integration | Model result, modality, latency, cost when known and failure details |
| [$verify-postie](.agents/skills/verify-postie/SKILL.md) | Mapped entry points, isolated experiments and evidence capture | A command, observed result and the paths still untested |
| [$postie-reviewer](.agents/skills/postie-reviewer/SKILL.md) | Evidence, integration gaps and unnecessary work | Findings tied to the current milestone and a verdict |

Use the smallest relevant set of roles. Agree on the outcome, variations and evidence. The skills guide development. They do not prescribe the number of running agents.

## Evidence

Use the [verification map](.agents/skills/verify-postie/features/README.md) for commands and [acceptance cases](docs/acceptance.md) for expected outcomes. Update the affected recipe, product map and evidence if a user path changes. Run a live scenario for assistant architecture changes. Run appropriate regression checks from the repository root.

```sh
python3 Hardware/Controls/Stationary/test_postie.py -v
python3 Hardware/Controls/test_drive.py -v
bash -n "Hardware/Controls/Stationary/Start Postie.command"
python3 -m unittest discover -s Home -v
python3 benchmarks/run.py replay
python3 benchmarks/run.py behavior
python3 benchmarks/run.py home
```
