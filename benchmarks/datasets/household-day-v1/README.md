# An interrupted household day

[H3 instructions and scoring](../household-v1/README.md) · [Input timelines](stories.json) · [Checks](checks.json) · [Replay](replay.json)

Run `python3 benchmarks/run.py household --pack day` from the root. Add `--live --compare --seed 42` for the hosted comparison. Both stories begin with an empty Home and an empty schedule. The third request is the only changed input. Every spoken request and every decision on an eligible observation reaches the model in hosted mode. A later step sees the actual effects of earlier decisions. The reminder clock advances independently. Do not replace a missed action with its ideal result to keep the story moving.

The companion [controlled histories](../household-v1/stories.json) isolate individual decisions when this test fails. Report failures at their first step and trace subsequent effects. A failed cancellation can leave a real row, later cause an interruption and still be a single underlying failure.
