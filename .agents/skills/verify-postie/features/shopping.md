# Read a grocery note

Postie reads a request to restock oat milk and leaves one open item on a temporary list. A second note says no more is needed. Postie offers to check the list on a later simulated visit.

## Sub-features

- `list-add` identifies oat milk using the image alone.
- `list-skip` leaves the existing item untouched.
- `list-offer` prints one prompt on an eligible visit.
- `list-complete` checks off the item and verifies an empty open list.

## How to get to it (user POV)

Run the image trial in Terminal. Use `--live` for the hosted model or omit it for fixed decisions. Both paths exercise Home Assistant.

## Driving it with the image trial

**Preconditions**

Follow [Doctor](../SKILL.md#doctor). Live runs require a Codex account with model access and use hosted capacity. The trial creates temporary state.

- **Live images.** Run `"$v/scripts/record" list-live uv run --no-project --python 3.14 Home/assist_trial.py --live`. Require `Live Hermes vision`, two elapsed times and decisions `add` then `skip`.
- **Fixed decisions.** Run `"$v/scripts/record" list-fixture uv run --no-project --python 3.14 Home/assist_trial.py`. Expect `Fixture decisions`. This path skips vision.
- **Check both runs.** Expect `['oat milk']` after each note, one shopping prompt, silence when muted and silence at two seconds without refresh. Check for `Check off oat milk on my shopping list`, `OK` and exit zero. The trial checks the open list after completion before it can pass.

## Gotchas

The second decision skips another add. It does not remove the first item or prove a retried write is safe. The visit begins after both decisions. Use [the late reply experiment](late-reply.md) for overlapping visits. These notes are generated images. The test cannot establish real camera performance.
