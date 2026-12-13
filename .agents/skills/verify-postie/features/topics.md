# Pick up the right topic

An unrelated notification arrives while a family member is answering Postie. Verify that the answer still belongs to the question the person heard.

## Sub-features

- `topic-source` maps stock readings and mail to a common observation.
- `topic-recall` finds the household's preferred product and asks when two products fit.
- `topic-library` adds a pickup question through a second automation and runtime skill.

## How to get to it (user POV)

Run the [topic experiment](../../../../Home/README.md#try-two-topics-and-a-new-skill) in Terminal. Use [Doctor](../SKILL.md#doctor) first. Live mode requires the Hermes 0.20.4 Python environment and a Codex login.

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

## Gotchas

Each call gets a fresh isolated session database seeded with example messages. The runner supplies the last spoken question. The trial does not generate speech, infer identity, retain deferred tasks or test a live mailbox. Claims about those paths require [A7](../../../../docs/acceptance.md#current-milestone). A missing interpreter or incompatible Hermes API blocks the live trial.
