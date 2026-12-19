# Postie benchmarks · v1

[Behavior checklist](../docs/assistant-behaviors.md) · [Review of the tests and scorers](evidence/behavior-review.md) · [Hosted case results](evidence/behavior-review.csv)

**Evaluate two outcomes together.** Run [B1 behavioral quality](datasets/behavior-v1/README.md) alongside [H2 functional correctness](datasets/README.md). Review missed help, interruptions, verified task effects and the independent ratings separately. [B1 results](evidence/behavior-v1.md)

**Start with the live product path.** Read [30 labeled Home episodes](datasets/home-v1/episodes.json), [the scoring guide](datasets/README.md) and [measured results](evidence/home-v1.md). `python3 benchmarks/run.py home` runs 25 through the actual HTTP handler and coordinator with fixed decisions. Add `--live` for all 30 with Gemini, Hermes and isolated tools.

Run from the repository root with Python 3.12 and [uv](https://docs.astral.sh/uv/). Use the [acceptance cases](../docs/acceptance.md) to decide what a result establishes. The [live bridge](../Home/README.md) and the app can run with this entire directory removed.

```sh
python3 benchmarks/run.py list
python3 benchmarks/run.py replay
python3 benchmarks/run.py topics
```

The first command lists the suites. The second runs the locked offline tests used by CI. The third exercises event mappings in temporary Home Assistant Core. It needs Python 3.14, which uv can provision. Dependency installation may need network access. Hosted model calls require `--live`.

## Catalog and scores

The `attention` and `participation` trials preserve the open-room comparison with `room_participation=True`. For the default MVP use the [voice entry checks](../.agents/skills/verify-postie/features/phone.md#voice-entry).

| Suite | Cases | What the score measures |
| --- | --- | --- |
| [`household`](datasets/household-v1/README.md) | H3 | Follow unfinished work across days. Use [`--pack multitask`](datasets/household-multitask-v1/README.md) for three simultaneous tasks, `--pack day` for complete timelines or [`--pack recall`](datasets/household-recall-v1/README.md) for chat after restart. Pair `--live` with `--blackbox "$BLACKBOX/memory"` for [shared recall](evidence/chat-memory-v1.md) or `--compare` for [scoped Hermes history](evidence/household-v1.md). [Storage diagnostic](../docs/blackbox-storage.md). |
| [`behavior`](datasets/behavior-v1/README.md) | B1 | Run `python3 benchmarks/run.py behavior` for fixed timelines. Add `--live` for independent assessment, calibration and a blind human review form. |
| [`participation`](datasets/participation-v1.json) | M6 | Run `python3 benchmarks/run.py participation --live` for 32 hosted decisions with controlled lead-ins. [Compare unwanted replies and missed help](evidence/participation-v1.md). |
| [`continuity`](datasets/continuity-v1/episodes.json) | M7 | Run `python3 benchmarks/run.py continuity --live` against the production HTTP handler with Gemini and simulated visits. Compare the same timing with different prior activity, delivery and source changes. No personal profile, service calls or audio. |
| [`attention`](datasets/attention-v2.json) | M6, M11 | Run `python3 benchmarks/run.py attention --live` to compare three greetings with short returns, a glance, possible speech, an urgent update, repeated evidence, ambient transcripts and direct requests. [Reproduction and limits](../.agents/skills/verify-postie/features/phone.md#attention-and-room-audio). |
| `home` | H2 | End-to-end HTTP episodes. Score delivered context, effects, skill views, tool arguments, background events, interruptions and proactive timing. Record failed steps and elapsed time separately. |
| `replay` | C1, C2 and harness tests | Visit replay, mock provider transports, selection rules, runner behavior and product isolation. Every test must pass. |
| `services` | M4 | Exercise the shipped Gemini and Hermes path. Compare spoken facts, exact MCP calls, a changed branch and a provider with no matching tool. |
| `cooldown` | E1 | Check a known event-filtering failure in the installed Hermes adapter with a fake clock. Passing reproduces the limitation. |
| `shopping` | A1, A2 | Check list state after each note, muted and stale offers and final completion. Only live mode evaluates vision. |
| `events` | E2 | Match each candidate to its session, visit and turn. Check positive, stale and duplicate cases. Only live mode sends images. |
| `topics` | A6, A8 | Check event mappings. Live mode also checks the decision, required tool use and actual list effects. Run each runtime separately for A8. |
| `restart` | A9 | Check persisted notes, correction, isolation of skill edits, transfer to the other runtime and final list readback. |
| `history` | A10 | Require exact answers, a search operation and an unchanged archive for three questions per runtime. |
| `rsi` | R1, R2 | Score the task and the editor separately. Completion can include ties, regressions or no comparison. |
| `reuse` | R3 | Require the selected procedures to work in new sessions, a skipped duplicate after a real temporary write and retained passes with no new edit. |

Each invocation creates a private local directory under `benchmarks/results/` with a combined log and machine-readable `report.json`. Preserve both on failure. The report records the suite version, Git revision, benchmark source digest, commands, live flag, elapsed time, status and case rows when available. The source digest covers code, packs and dependency files. The revision may predate uncommitted edits. Child failures fail the run even when earlier rows passed. Read the list assertions and tool traces in the log as well as the scores. Never count a fixture result as hosted performance. Time here describes one run, with cold startup and any dependency resolution.

## Verify the app handoff

Run `python3 benchmarks/run.py services --live` with [Google ADC](../iOS/README.md#set-up-google-cloud-on-the-mac), the Hermes setup below and MCP Python SDK 2.0 in that interpreter. The benchmark feeds events and delivery receipts to the same [Home core](../Home/core.py) used by the HTTP server, supplies a temporary profile with fictional services and observes the server log. It scores the spoken text and call arguments. Inspect the unavailable account response manually for the quality of the guidance. There is no microphone, audio playback or access to a personal mailbox in this test.

## Try two topics and a new skill

```sh
python3 benchmarks/run.py topics --live --pack restock
python3 benchmarks/run.py topics --live --pack restock --pack library
```

The first run tests two products. The second adds a pickup notice during the exchange. The stock events must defer, the ambiguous reply must prompt clarification, and the answered question must lead to the right product. The library answer must leave the list unchanged.

A pack is a folder under [topics/](topics/) with a Home Assistant automation, an example Hermes skill and an examples file. Follow [library](topics/library/) for a second source. Keep facts, simulated inputs and expected outputs in the examples file. The scorer supplies only the observations, delivered question, reply and relevant household history to the candidate. The benchmark simulates what the listener heard. Its list writer and action vocabulary are specific to this test.

### Compare runtimes

Hermes 0.20.4 uses its existing OpenAI Codex login and the Python interpreter at `~/.hermes/hermes-agent/venv/bin/python` or `HERMES_PYTHON`. Freehand 0.1.2 uses its own sign-in. Match the OpenAI model to `gpt-6.3-astra` before comparing. Run one hosted suite at a time. The image cases use the Hermes CLI with customizations disabled. External CLIs can retain their normal session logs. All benchmark data is fictional.

```sh
for runtime in hermes hermes-inline freehand; do
  python3 benchmarks/run.py topics --live --runtime "$runtime"
done
python3 benchmarks/run.py history --live --seed 1
python3 benchmarks/run.py restart --live --writer hermes --seed 1
python3 benchmarks/run.py restart --live --writer freehand --seed 1
```

The Hermes topic run requires skill lookup and session search in a fresh profile. Both inline comparisons receive the complete context and require one model call with zero tools. Inline results establish no retrieval capability. A9 starts a process for each turn and transfers only Markdown. A10 gives both runtimes the same 1,000 messages. The seed controls the synthetic identifiers. It cannot make hosted responses deterministic.

## Try recursive skill improvement

```sh
python3 benchmarks/run.py rsi --live
# Set run to the result directory printed by the previous command.
python3 benchmarks/run.py reuse --live --use "$run"
python3 benchmarks/run.py topics --live --runtime freehand --use "$run"
```

[The lesson file](topics/lessons.yaml) supplies two independent corrections. The editor sees the teaching example and feedback. The scorer alone receives held-out cases. A task revision must change the text, fix the lesson, improve the held-out count and preserve every pass. The second task compares both editors on identical starting text and feedback. The challenger must strictly beat both the baseline and incumbent without regressions. Ties keep the incumbent. Check `task_gains`, `editor_result`, individual decisions and the scores in `selection/report.json`. An editor may go untested if an original procedure already handles the correction.

Selections are local artifacts. Only explicit `--use` replays them. For a new transfer test use `rsi --live --lessons PATH` with two fresh tasks in the same format. Repeating known cases measures retention. A winning file never installs itself into a household. See [the product decision](../docs/home-agent.md#what-belongs-in-the-assistant) before changing a runtime skill.

## Adding evidence

Add a suite to [run.py](run.py) with a stable acceptance ID, input source, expected effect and failure criterion. Keep the comparison worker and answer key here. Bump the version when the scoring contract changes. Update the [verification map](../.agents/skills/verify-postie/features/README.md). A product claim requires a separate test at the real app entry point.

The [typed provider baseline](postie_home/agent.py) also has an [interactive CLI](../.agents/skills/verify-postie/features/question.md) for manual inspection. Run `uv run --directory benchmarks --locked python -m postie_home demo` for a simulated visit with a fixed reply.

## First measured results

On 13 December 2026 the following runs used OpenAI `gpt-6.3-astra`, Hermes 0.20.4 and Freehand 0.1.2 where applicable. M4 also used Gemini 4 Hydrogen. Household data, tools and visits were simulated. Each row describes one run on the development Mac. Times include startup and do not establish a latency target.

| Run | Observed result | Seconds |
| --- | --- | ---: |
| M4 services | 4/4 turns. Changed branches, switched service and made zero calls for unavailable Gmail. | 52.70 |
| A1 and A2 shopping | 2/2 live images. One item, one eligible prompt and an empty list after completion. | 13.41 |
| E2 events | 7/7 candidate checks. The host suppressed the repeated prompt. | 12.35 |
| A6 topics with Hermes | 6/6 decisions, including clarification and an unrelated pickup notice. | 46.35 |
| A9 restart, seed 1 | 12/12 turns from Hermes to Freehand. One corrected list item. | 121.85 |
| A10 history, seed 1 | 3/3 per runtime, including a missing record. | 66.94 |
| R1 and R2 learning | Task revisions raised the total held-out score from 4/6 to 6/6. Both editors scored 3/3 on the second task. Kept the original editor. | 192.44 |
| R3 reuse | 7/7 topic decisions, 8/8 repeated lesson and held-out checks, no new edit. | 127.12 |

These results measure the benchmark paths. The archive and lesson cases are now known regressions. Use new examples to investigate generalization. The reverse A9 transfer, inline A8 comparisons and real household operation are outside this run.
