# H3 · Can Postie find the right conversation after a restart?

[Driver and scoring](../household-v1/README.md) · [Stories](stories.json) · [Checks](checks.json) · [Offline decisions](replay.json) · [Measurements](../../evidence/chat-memory-v1.md)

Each pair asks the same question after two simulated days. The fixture preserves the original Aurora address. The driver substitutes Postie at the beginning of the request to match Home. Every branch begins with empty storage. The clock advances, Home restarts and the new visit has no recent dialogue. In hosted mode every turn reaches Gemini, including the short acknowledgments. The model must choose whether to request a lookup. The archive sees no answer key or listener label.

| Pair | Evidence that changed | Expected answer |
| --- | --- | --- |
| Category | Lisbon or orchids won the vote. The source never says “city”. | Lisbon or unknown |
| Assignment | Swap who receives each of two planters. | Inez or Rowan |
| Change | Change the club's normal venue or make one exception. | Alder Lodge or Finch Hall |
| Receipt | Acknowledge or interrupt the answer to the same statement. | Lumen or unknown |

Count the six known answers and two required abstentions separately. The last step requires the name alone or “unknown”, allowing case and simple terminal punctuation. A complete branch also needs every requested OK, correct interruption or receipt and an empty schedule throughout. This is a narrow synthetic task with one speaker and very little irrelevant history. Use the [controlled histories](../household-v1/README.md) for distractors and different listeners.

## Run from the repository root

```sh
python3 benchmarks/run.py household --pack recall
python3 benchmarks/run.py household --pack recall --live --seed 41 --blackbox "$BLACKBOX/memory"
python3 benchmarks/review_household.py benchmarks/results/household-RUN/report.json
uv run --no-project --python 3.12 --with "$BLACKBOX/memory" python benchmarks/recall_evidence.py benchmarks/results/household-RUN/report.json
```

The last command accepts multiple hosted recall reports. It rebuilds a temporary store from each recorded, acknowledged exchange, checks the exact retrieved text and timestamps against Gemini's second input, then repeats the same search with mention lists removed. The CSV counts required source exchanges, acknowledged exchanges and retrieved exchanges in each condition. Both club statements are needed to inspect the change. Blank retrieval counts mean there was no recorded answer input. A zero means a search returned nothing. The last two columns show the original hosted answer and final-step score. The replay makes no model calls and measures only retrieval.
