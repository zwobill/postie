# Postie verification map

Pick a user journey below. The [product map](../../../../docs/feature-map.md) names the owner and current gap for each journey. [Acceptance cases](../../../../docs/acceptance.md) define the claims.

Benchmark commands, data and scorers live in [benchmarks](../../../../benchmarks/README.md). This map links to the procedures for running and interpreting them.

## Baseline preconditions

Follow [Launch and Doctor](../SKILL.md#launch) from the repository root. Set `v=.agents/skills/verify-postie` in that shell. Start each command with a clean process. The shopping and event trials bring their own temporary Home Assistant state. The physical desktop launcher needs an available USB camera on the Pi.

## Features

| Journey | Entry points | Proof |
| --- | --- | --- |
| [Recall a shared conversation](topics.md#recall-shared-chat) | M13. Optional embedded Blackbox, Home, Gemini and the Pi terminal | Check original words, corrected choices, type lookup and delivery across restart. Verify the queue and zero repeated actions. |
| [Measure human behavioral quality](../../../../benchmarks/datasets/behavior-v1/README.md) | B1. Run `python3 benchmarks/run.py behavior` and separately add `--live`. Pair with H2. | Inspect timing, service effects, confirmed delivery, reviewer controls and disagreements. Separate scripted evidence from room observations. |
| [Carry work across days](../../../../benchmarks/datasets/household-v1/README.md) | H3. Run `python3 benchmarks/run.py household` and repeat with `--pack day`, `--pack recall` and [`--pack multitask`](../../../../benchmarks/datasets/household-multitask-v1/README.md). Pair `--live` with `--blackbox "$BLACKBOX/memory"` for shared chat or `--compare` for scoped Hermes history. | Check both model inputs, correct tasks and listeners, exact routes, queue state and receipts. Keep failures and separate blinded ratings. |
| [Benchmark the live Home coordinator](../../../../benchmarks/datasets/README.md) | H2. Run `python3 benchmarks/run.py home` and separately add `--live`. | Inspect [episode traces](../../../../benchmarks/evidence/home-v1.md), skill views, MCP calls, receipts and failed steps. Apply [the event guide](../../../../docs/home-events.md) for an unseen source. |
| [Exercise one Home backend](phone.md#shared-home) | Home, Apple event stream and Pi terminal | H1. Verify delivery, isolation, cancellation, one command and matched readback. |
| [Start a voice request](phone.md#voice-entry) | M12. Apple transcript checks, Home voice entry and confirmed follow-ups | Try both wake phrases, an idle conversation, a tap, stop and an unprompted event. Count missed names and false activations separately. |
| [Greet on a fresh arrival](phone.md#desk-greetings) | M11. Home arrival timing, hosted initiative and speech receipt | Compare first arrival and a long break with a reconnect, a glance, a camera miss and an urgent task. |
| [Recover from a missed response](phone.md#recover-from-a-missed-response) | M10. Home HTTP and Apple interaction state | Distinguish silent background failures, direct timeouts and a genuine connection loss. |
| [Ask for a new face](phone.md#expressive-replies) | M9. Home decision, SwiftUI expression and delivery | Compare a wink, a different silent gesture, an interrupted reply and a spoken celebration. |
| [Track token usage](phone.md#token-usage) | M8. Home provider metadata, SQLite, local dashboard and CLI | Compare speech, quiet decisions, Hermes tool rounds and unknown totals. |
| [Use recent activity across visits](phone.md#recent-activity) | M7. HTTP coordinator, Gemini, synthetic receipts and activity notes | Vary prior completion or change a detail, preserve timing. Inspect false interruptions, missed help and failed requests. |
| [Wait for a reason to speak](phone.md#attention-and-room-audio) | M6. Home initiative and microphone decisions, local Mac recorder | Check silence on return, one useful update, no action on ambient speech and aligned local audio. |
| [Hear a reminder or plan a trip](phone.md#spoken-reminders) | M5. Home speech queue, Mac Maps lookup, Apple output availability | Verify the due time and playback receipt independently. Check cancellation and zero external writes. |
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
