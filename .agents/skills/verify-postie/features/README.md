# Postie verification map

Pick a user journey below. The [product map](../../../../docs/feature-map.md) names the owner and current gap for each journey. [Acceptance cases](../../../../docs/acceptance.md) define the claims.

Benchmark commands, data and scorers live in [benchmarks](../../../../benchmarks/README.md). This map links to the procedures for running and interpreting them.

## Baseline preconditions

Follow [Launch and Doctor](../SKILL.md#launch) from the repository root. Set `v=.agents/skills/verify-postie` in that shell. Start each command with a clean process. The shopping and event trials bring their own temporary Home Assistant state. The physical desktop launcher needs an available USB camera on the Pi.

## Features

| Journey | Entry points | Proof |
| --- | --- | --- |
| [Benchmark the live Home coordinator](../../../../benchmarks/datasets/README.md) | H2. Run `python3 benchmarks/run.py home` and separately add `--live`. | Inspect [episode traces](../../../../benchmarks/evidence/home-v1.md), skill views, MCP calls, receipts and failed steps. Apply [the event guide](../../../../docs/home-events.md) for an unseen source. |
| [Exercise one Home backend](phone.md#shared-home) | Home, Apple event stream and Pi terminal | H1. Verify delivery, isolation, cancellation, one command and matched readback. |
| [Request a service on Mac or iPhone](phone.md#daily-tasks) | Gemini, Hermes guidance and configured MCP reads, EventKit | [M4 variations](../../../../docs/acceptance.md#changing-a-feature). Inspect selected skill, service calls and effect. Use the phone recipe for voice continuity. |
| [Talk to Postie on iPhone](phone.md) | SwiftUI app, front camera, Apple speech and Mac bridge | I1 to I3. Separate simulated input, hosted responses and real phone audio. |
| [Check the frozen greeting demo](greeting.md) | Mac launcher, Pi console, replay | V1, V2 and V3. Separate audible words from printed decisions. |
| [Read a grocery note](shopping.md) | Image trial with hosted or fixed decisions | A1 and A2. Check the item itself and the final empty list. |
| [Pick up the right topic](topics.md) | Synthetic state changes and mail, a [runtime comparison](topics.md#compare-runtimes), [restart and archive tests](topics.md#test-memory-across-restarts) | A6 and A8 to A10. Check the actual list after switching runtimes. Distinguish supplied context from retrieval. |
| [Learn from a correction](improvement.md) | Isolated Hermes skill edits, editor comparison and a fresh list interaction | R1 to R3. Separate better task decisions from a better editor. |
| [Avoid an out-of-date prompt](late-reply.md) | Event experiment and gateway diagnostic | E1 and E2. Observe an eligible offer as well as silence. |
| [Ask a typed question](question.md) | Direct OpenAI or Gemini, optional preview | C1 and C2. Separate live replies from transport tests. |
| [Check the prototype kit](kit.md) | Assembly guide, projection preview, simulated drive | K1. Keep bench measurements separate. |

## Evidence and upkeep

For each entry point record the command, input, visible or audible result, resulting state and exit code. Use [record](../SKILL.md#evidence) for noninteractive commands. Include the exact unmet precondition for a skipped path. An API login does not prove a real model turn. A printed offer cannot prove speaker playback.

Keep one file per journey. Add new entry points to the file and update the table when behavior changes. Reserve planned interactions for the product map until there is a way to drive them.
