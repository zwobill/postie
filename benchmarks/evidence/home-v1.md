# H2 · Measuring the Home coordinator

[Dataset](../datasets/home-v1/episodes.json) · [Scoring contract](../datasets/README.md) · [Per-step traces from all four runs](home-v1.csv)

On 13 December 2026 the original runtime accepted the existing device turns but rejected the independent household updates and image-free presence samples. The updated runtime passed those 15 hosted episodes. The other change in the hosted total came from a Google read timeout during the baseline duplicate-sequence case. It failed before reaching the duplicate. Both offline runs passed that case.

| Mode | Original | Updated | What ran |
| --- | ---: | ---: | --- |
| Fixed decisions | 12/25 | 25/25 | Real HTTP handler and Home Core. Five service and skill episodes omitted. |
| Hosted decisions | 14/30 | 30/30 | Same handler and core with Google ADC, Gemini 4 Hydrogen and Hermes using Codex gpt-6.3-astra for service turns. |

Each cell summarizes one run. Cases stop at the first failed step. An HTTP 400 on a new input measures missing event support. A 502 during model generation counts as a failure. The initial development replay of the new runtime also exposed a missing event kind in the HTTP logger. The server closed connections before returning acknowledgements. We corrected the event type and reran the unchanged benchmark.

The hosted runs took 98.33 s and 152.62 s in total. The original skipped later steps after rejecting new inputs, so these totals represent different amounts of work. In the updated run an urgent offer returned text in 2.54 s. The two Beacon lookups took 15.08 s and 12.67 s. Both consulted the temporary procedure and issued one exact read, first South then North. The MCP service, clock, camera presence, approvals and device readbacks were simulated. No physical device, speech generation or personal account was involved. These timings and known synthetic cases do not establish production accuracy, latency or generalization.

## What the score misses

In the ordinary switch-tool case Hermes also opened the Beacon procedure on one turn in each run. The branch queries and answers were correct. Extra skill views carry no penalty in v1. The explicit skill cases require a matching view and exact tool arguments. The [separate integration checks](../../docs/system-design.md#household-updates-and-skills) use a different event source and a new skill installed after startup. They do not contribute to these scores.

## Reproduction

The dataset and runner landed first in commit `774a1c6` with Home unchanged from `19bae27`. The updated runtime is `dfe4920`. Run `python3 benchmarks/run.py home` and `python3 benchmarks/run.py home --live` at each revision with the same provider setup. The baseline exits nonzero. Preserve the reports on both outcomes. The original and updated live reports were recorded before the runtime commit, so both name `774a1c6` as HEAD. Each runtime file hash in the four reports was checked against its corresponding committed file.

The benchmark source digest was `44293546f975b57b9b43b1321146898672f9c7bf7ea27957cda39d53d4219aad`. The dataset digest was `08f840ca9765899b73f6af622edb235657936ef6ce4d843454ca65c95348b1d6`. The [trace export](home-v1.csv) records observed steps, including errors, from runs `home-_0l23adw`, `home-bl094zy6`, `home-bbbeax1y` and `home-uf9gvzf9` in that order. Local reports remain under `benchmarks/results/`. The traces contain fictional data.

## Episode outcomes

| Episode | Fixed original | Fixed updated | Hosted original | Hosted updated |
| --- | --- | --- | --- | --- |
| follow-up | Pass | Pass | Pass | Pass |
| undelivered | Pass | Pass | Pass | Pass |
| new-visitor | Pass | Pass | Pass | Pass |
| other-interface | Pass | Pass | Pass | Pass |
| duplicate-sequence | Pass | Pass | HTTP 502 | Pass |
| single-reminder | Pass | Pass | Pass | Pass |
| cancel | Pass | Pass | Pass | Pass |
| unknown-write | Pass | Pass | Pass | Pass |
| missing-proof | Pass | Pass | Pass | Pass |
| calendar-resume | Pass | Pass | Pass | Pass |
| calendar-denied | Pass | Pass | Pass | Pass |
| refuse-injected-history | Pass | Pass | Pass | Pass |
| ambiguous-service | — | — | Pass | Pass |
| unavailable-provider | — | — | Pass | Pass |
| switch-tool | — | — | Pass | Pass |
| stock | HTTP 400 | Pass | HTTP 400 | Pass |
| preserve-topic | HTTP 400 | Pass | HTTP 400 | Pass |
| preserve-approval | HTTP 400 | Pass | HTTP 400 | Pass |
| latest-revision | HTTP 400 | Pass | HTTP 400 | Pass |
| withdrawal | HTTP 400 | Pass | HTTP 400 | Pass |
| expiry | HTTP 400 | Pass | HTTP 400 | Pass |
| fresh-source | HTTP 400 | Pass | HTTP 400 | Pass |
| two-sources | HTTP 400 | Pass | HTTP 400 | Pass |
| no-listener | HTTP 400 | Pass | HTTP 400 | Pass |
| no-news | HTTP 400 | Pass | HTTP 400 | Pass |
| timely-offer | HTTP 400 | Pass | HTTP 400 | Pass |
| interrupted-offer | HTTP 400 | Pass | HTTP 400 | Pass |
| expired-offer | HTTP 400 | Pass | HTTP 400 | Pass |
| new-skill | — | — | HTTP 400 | Pass |
| changed-lane | — | — | HTTP 400 | Pass |
