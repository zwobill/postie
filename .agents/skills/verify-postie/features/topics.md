# Pick up the right topic

An unrelated notification arrives while a family member is answering Postie. Verify that the answer still belongs to the question the person heard.

## Sub-features

- `topic-source` maps stock readings and mail to a common observation.
- `topic-recall` finds the household's preferred product and asks when two products fit.
- `topic-library` adds a pickup question through a second automation and runtime skill.
- `topic-runtime` checks whether the same decisions and list effects survive a change of runtime.
- `topic-restart` measures a correction across new processes, an edit to a procedure and a switch of runtime.
- `topic-history` searches for a correction, a paraphrase and a missing record in a larger archive.

## How to get to it (user POV)

Run the [topic experiment](../../../../Home/README.md#try-two-topics-and-a-new-skill) in Terminal. Use [Doctor](../SKILL.md#doctor) first. The default live route requires the Hermes 0.20.4 Python environment and a Codex login.

## Driving it with temporary Home Assistant

```sh
v=.agents/skills/verify-postie
"$v/scripts/record" topic-sources uv run --no-project --python 3.14 Home/topic_trial/run.py
"$v/scripts/record" topic-base uv run --no-project --python 3.14 Home/topic_trial/run.py --pack restock --live
"$v/scripts/record" topic-extended uv run --no-project --python 3.14 Home/topic_trial/run.py --pack restock --pack library --live
```

1. Expect three observations in the first run. This checks only the automation mappings.
2. In both live runs require the appropriate `skill_view` and `session_search`. With no audience expect deferred proposals. Inspect the clarification for milk and tea and require an empty list. After the milk question require one barista oat milk item.
3. In the extended run confirm that Hermes reads the library skill and answers Maple Desk from the North Library notice. Require unchanged groceries. Check for `OK` and exit zero.

### Compare runtimes

For A8, check `freehand --version` and `freehand status` locally. The tested CLI was 0.1.2 with a ChatGPT sign-in. Match the Hermes model to `gpt-6.3-astra` for this comparison. From the repository root run

```sh
v=.agents/skills/verify-postie
for runtime in hermes hermes-inline freehand; do
  "$v/scripts/record" "swap-$runtime" uv run --no-project --python 3.14 Home/topic_trial/run.py --live --runtime "$runtime" --pack restock --pack library
done
```

Compare all six decisions, the content of the clarification, actual list readback and the time printed for each decision. Inspect tool reads only for `hermes`. The other two routes use the same inline context and must finish each turn in one model call without tools. For a portability check append `--use "$run/first"` from [the learning trial](improvement.md) to each command. Expect a seventh decision that skips the repeat. Run Freehand with `HERMES_PYTHON=/nonexistent` to catch a hidden dependency on the Hermes helper.

### Test memory across restarts

For A9 use the same two accounts and versions as A8. Each command below starts 12 fresh hosted turns. Allow both tools to finish before changing the scripts. Use a separate run for each direction. To repeat, reverse the order. Each run generates new product codes.

```sh
v=.agents/skills/verify-postie
for writer in hermes freehand; do
  "$v/scripts/record" "restart-$writer" uv run --no-project --python 3.14 "$v/scripts/restart_trial.py" --live --writer "$writer"
done
```

1. Check the actual notes for both products. The old milk code must disappear on correction and the tea code must survive. Inspect the identical follow-up requests before and after the correction. They must contain no product codes.
2. Confirm the skill changed separately. Look for `defer` before the edit, then `skip` for matching spares of milk and tea. A spare milk should leave the tea reminder open. Inspect the instruction the editor produced if a case fails.
3. Only the two skill files and any household Markdown notes move to the other runtime. Require the same behavior and exactly one corrected milk item in the Core list. The script finishes the transfer even after a scoring failure to identify which behavior failed. Treat any failed row as a failed trial.

For A10 run the independent history test. It uses six live turns and no Home Assistant setup.

```sh
"$v/scripts/record" archive python3 "$v/scripts/history_trial.py" --live
```

Check both tools actually searched. Require the latest correct label, a match from different wording and `unknown` for a missing combination. Hermes imports ten messages per session into a new trial database. Freehand searches a text file containing the same lines. Treat time as a property of the complete setup, including import. Only the text and scoring are matched.

## Gotchas

The default route gets a fresh isolated session database seeded with example messages. Inline runs have no retrieval task. The runner supplies the last spoken question. The trial does not generate speech, infer identity, retain deferred tasks or test a live mailbox. Claims about those paths require [A7](../../../../docs/acceptance.md#current-milestone). Measure a warm session separately before predicting speech latency.
