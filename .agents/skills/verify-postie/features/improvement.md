# Learn from a correction

After a family member explains why a reminder was redundant, try a different product. Then check whether Postie learned a better way to handle a second correction.

## Sub-features

- R1 tests two task revisions against unseen events and near misses.
- R2 compares editors on the same fresh task.
- R3 loads the selected skills in new sessions, including an actual temporary list write.

## How to get to it (user POV)

Run [Doctor](../SKILL.md#doctor) and the [learning trial](../../../../Home/README.md#try-recursive-skill-improvement) from Terminal. Use Hermes 0.20.4 with its active OpenAI Codex login. Keep one hosted experiment active at a time.

## Driving it with Hermes and temporary Core

```sh
v=.agents/skills/verify-postie
base="${XDG_STATE_HOME:-$HOME/.local/state}/postie/verification"
mkdir -p "$base"
run=$(mktemp -d "$base/rsi.XXXXXXXX")
"$v/scripts/record" improve-first uv run --no-project --python 3.14 Home/topic_trial/run.py --live --learn "$run/first"
"$v/scripts/record" improve-state uv run --no-project --python 3.14 Home/topic_trial/run.py --live --use "$run/first" --pack restock --pack library
"$v/scripts/record" improve-reuse uv run --no-project --python 3.14 Home/topic_trial/run.py --live --use "$run/first" --learn "$run/reuse" --lessons Home/topic_trial/lessons.yaml
cmp "$run/first/selected.json" "$run/reuse/selected.json"
```

1. Inspect `report.json` and the individual tool traces. Require a read of the target and a `skill_manage` edit for each proposal. Verify the teaching case at index zero and count later successes separately. Check the near misses.
2. Compare the two library edits and the original skill. Look for the same model, starting text and correction. Ties keep the original editor. If a teaching case already passes, that edit is skipped and a comparison may be unavailable.
3. Require an empty list on clarification, one barista oat milk entry after the milk request, a skipped duplicate using the Core readback, then Maple Desk with the list unchanged. On reuse expect no edits if both corrections still pass. Check for any lost passes even if the selected files match.

## Gotchas

The first and third commands using Hermes evaluate fictional events without Core. The second supplies a real temporary list and simulated dialogue. The editor never receives the unseen examples. Do not tune the procedure on them and count them as fresh evidence again. Selection is local to the output directory. If an attempt fails, preserve the logs and rerun in a new directory.
