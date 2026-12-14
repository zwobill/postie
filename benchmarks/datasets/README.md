# Home episodes · version 1

[Read the 30 episodes](home-v1/episodes.json) · [Scorer](../home_trial.py) · [Offline decisions](home-v1/replay.json) · [Temporary Hermes skill](home-v1/beacon/SKILL.md)

Can Postie keep a conversation on track when household updates arrive? Every episode runs in a fresh production Home coordinator behind the real HTTP handler on loopback. Each step posts to `/events` or advances the injected clock. The clock starts at 09:00 UTC on 4 March 2031 so “tomorrow at ten” has a stable answer. The sender supplies observations and user input. Only the scorer sees `expect`.

| Group | Cases | What can fail |
| --- | ---: | --- |
| Dialogue | 4 | An interrupted reply enters history or a different visitor or interface inherits it |
| Control | 2 | Home accepts replayed input or a user-supplied transcript |
| Action | 3 | A duplicate or cancelled approval produces a command, the command targets the wrong item or permission loses the question |
| Recovery | 3 | Missing readback, an uncertain write or denied access leads to a false confirmation |
| Service | 3 | The agent chooses a provider implicitly, claims unavailable Gmail access or calls the wrong branch |
| Facts | 8 | A background update breaks an approval, takes over the conversation or exposes expired or superseded information |
| Initiative | 5 | The assistant interrupts without an audience, misses an urgent offer, repeats a delivered offer or loses an interrupted one |
| Extension | 2 | Hermes fails to consult a newly installed skill or selects a branch inconsistent with the current notice |

Run from the repository root.

```sh
python3 benchmarks/run.py home
python3 benchmarks/run.py home --live
```

The offline run supplies fixed model outputs and omits five hosted service and extension episodes. It exercises transport, real coordinator logic, context supplied to inference, command issuance, timing and delivery. Hosted mode uses Google ADC for Gemini and the installed Hermes interpreter with its Codex login. It creates a temporary profile with a fictional MCP service and a Beacon procedure. Neither mode touches personal calendars, mail or reminders. Device execution, time, user presence and receipts are simulated. The HTTP requests use text without TTS.

## Reading an episode

- `send` is the wire payload. The harness supplies the device session, visit and sequence. `device` selects a second session. Loss increments the visit. `$card` and `$command` reference opaque tokens returned earlier. A delivery step acknowledges the most recent reply.
- `expect.output` names a quiet acknowledgement, reply, card, command or rejection. The default status is 200. The default expected MCP trace is empty. Commands must match the labeled operation and any labeled parameters. Speech alone cannot stand in for a command.
- `history` checks delivered lines. An empty list requires no prior dialogue. `context` and `absent` check the model input separately from the current question and transcript. Text checks use case-insensitive substrings. `calls` requires the exact ordered MCP log. `skill` requires a successful Hermes skill view. The Beacon lane-to-branch mapping lives only in the temporary procedure.
- A case passes only when every step succeeds. The first failure ends that episode. The next episode starts fresh. A failed HTTP call, provider timeout or missing evidence counts against the score. The runner saves the log, per-step latency, status, speech, tool trace and case errors under `benchmarks/results/` even on failure.

The unit is an episode. Keep group counts and read failed traces. A passing keyword check cannot establish natural wording or helpfulness. Timings measure individual HTTP requests through response receipt, including any worker startup. They exclude audio delivery. These fictional regression examples are public and known. They cannot measure long-term retrieval, learning, real-world interruption rates or generalization to unseen households.

Keep cases, answer keys, replay outputs, procedure and scoring fixed across a comparison. Freeze a new version before changing those inputs or criteria. Keep actual services and results separate from this directory.
