# Postie

## What we are building

Postie is the physical interface to a personal, private assistant powered by a large language model (LLM) that a family can own and run offline at home. A person walks into the room. Postie notices, decides whether a greeting would be welcome, and can speak first. The family decides when it sees, listens, speaks and remembers. A guest should be able to understand those choices without opening a developer console.

Design for a future in which a capable home computer costs about as much as a high-end laptop. A DGX Spark–class machine in 2027–2028 is a planning example. Price, date, vendor and the number of devices are open. The destination is a working household assistant with the internet disconnected after setup, including speech, language inference and household-controlled memory. No recurring cloud account should be necessary for that mode.

## How we get there

- **Now** the Pi 3B has 1 GB of RAM. Keep sensing, bounded device control and immediate stop behavior close to the hardware. The stationary USB camera demo sends text over SSH and uses a Mac for speech. Drive and projection are separate experiments.
- **Next** use an ordinary household computer as the first home host. Keep decisions and data there. Exercise a deterministic substitute first, then optionally use OpenAI or Google Gemini for an explicitly permitted text turn. Make every external transfer visible and revocable. Label cloud-dependent functions honestly.
- **Later** run an open-weight LLM on household hardware. Keep the device interface, interaction rules, memory and controls intact. Prove this with internet access blocked and the home network working. A canned greeting alone cannot prove offline conversation.

Read [the software design](docs/software-architecture.md) for household behavior and [the system design](docs/system-design.md) for stack choices. Keep the Mac light. Run coordination and Pydantic AI there, with hosted inference only after per-turn consent. Do not pull or run local LLMs on the Mac. Reserve local inference for dedicated household hardware. Keep ROS 2 separate from the current Pi demo. Treat proposed behavior as a design until a test or implementation demonstrates it.

## Decisions that should survive every iteration

1. **Preserve the family's control.** Local operation is the default. Never promote a local request to a cloud request on failure. Keep secrets on the home host and out of the repo. Use synthetic fixtures. The prototype sends no room video, audio, face data, private memories or background events to model providers.
2. **Respect a shared room.** Presence is evidence of a possible visit. It grants neither identity nor permission. Default to no durable memory. A private fact needs authorization both to retrieve it and to share it with the present audience. Silence and cancellation are successful outcomes.
3. **Give models a narrow job.** Model outputs are untrusted suggestions. Deterministic code decides what may leave the home and whether to speak. Keep motor commands, power limits and interlocks independent of language generation. The greeting demo must never start a wheel.
4. **Make shortcuts removable.** Name the temporary dependency, the experiment it enables, the fallback when unavailable, and the test for retiring it. Keep provider formats, credentials and conversation state out of Pi code and household records.
5. **Protect the baseline.** `v44B.15` identifies the frozen physical design and release kit. Develop on later commits. Preserve the release tag, assets and historical manifest. Keep simulated checks distinct from measurements on a real Pi or an assembled robot.

## Route the work

Choose the smallest relevant role. Each skill owns one part of the work. For work crossing boundaries, agree on the event, allowed data, failure behavior and acceptance example before splitting implementation. Use a fresh review pass for changes to those boundaries.

| Skill | Owns | Gives the next owner |
| --- | --- | --- |
| [$postie-architect](.agents/skills/postie-architect/SKILL.md) | System boundaries, tradeoffs and iteration order | A decision, interface, reversible increment and retirement test |
| [$postie-experience](.agents/skills/postie-experience/SKILL.md) | When to engage, wait, stop or remain quiet | A household scenario with expected observable behavior |
| [$postie-device](.agents/skills/postie-device/SKILL.md) | Pi sensing, device status, physical controls and limits | A minimal event or local action plus bench evidence |
| [$postie-home](.agents/skills/postie-home/SKILL.md) | Household policy, turn lifecycle, permissions and memory | A scoped model request and an audience-checked response decision |
| [$postie-models](.agents/skills/postie-models/SKILL.md) | Hosted, local and test inference adapters | A bounded candidate or explicit failure with adapter tests |
| [$postie-reviewer](.agents/skills/postie-reviewer/SKILL.md) | Evidence of alignment across design and implementation | Prioritized findings, remaining risks and a verdict |

For example, ask `$postie-architect` to split the first home greeting into a device event and a home decision. Give both implementers the same V1 and V2 timelines. Ask `$postie-reviewer` to review the resulting diff against those timelines and the offline goal. Skills can be used individually in the same session.

## Evidence

For affected behavior, run the relevant offline tests from the repository root. Use [the scenario checks](docs/acceptance.md) to distinguish what works now from what remains unproven. State what was tested, where data went and what still requires hardware. No test needs a real family recording or live provider key by default.

```sh
python3 Controls/Stationary/test_postie.py -v
python3 Controls/test_drive.py -v
bash -n "Controls/Stationary/Start Postie.command"
(cd Home && uv run --frozen python -m unittest -v)
```

The models live under `CAD/`, `STL/` and `Plates/`. Read [the build notes](Source/README.md) before regenerating them. The generators replace outputs. Keep software-only work separate from a physical revision.
