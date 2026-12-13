# Postie acceptance scenarios

The current question is whether Postie can see what is happening, use an existing assistant to help and speak at the right moment. Test real hosted inference for the model-dependent parts. Report the actual provider, model, input, observed result, wall time and any simulated steps. See [commands](../Home/README.md) and [measured results](system-design.md).

## Current milestone

| ID | Experiment | Evidence |
| --- | --- | --- |
| A1 | Send the two grocery note images through Hermes and OpenAI. Use the assistant's decision with Home Assistant. | First note adds oat milk. Second note triggers no add. Read the actual list after both. Check off the item and verify no remaining open items. Passed with generated images and a temporary list. |
| A2 | Start a simulated visit with the list pending. Repeat the decision, mute and retry on a stale visit. | One printed offer on a fresh visit. No repeated, muted or expired offer. Passed in the same trial. |
| A3 | Show the corresponding physical notes to the Pi camera at different distances and light levels. Include an unrelated object. | Record capture quality, model decision, actual action, time to first response and incorrect offers for each case. Still requires hardware. |
| A4 | In one live session ask what is on the list, correct an item and interrupt playback. Leave before another reply returns. | Check task state, follow-up context, time to silence and stale speech. Measure startup separately from the next turn. Pending. |

## Regression checks

| ID | Scenario | Expected behavior |
| --- | --- | --- |
| V1 | A stable face, brief glance away, continued presence, then a return after eleven observed empty seconds | Exactly two greetings across two visits |
| V2 | Camera stall, duplicate arrival, old message after reconnect | No new greeting until the next confirmed departure and arrival |
| V3 | Mute before playback, or lose visibility before the reply | No delayed greeting on resume. Real playback cancellation requires a live output test. |
| F1 | Lose the host connection, receive malformed input or return from inference late | Discard stale output. Drive remains independent of model text. |
| C1 | Exercise the optional direct text adapter for both providers with mock transports | One request to the requested endpoint. No second submission. Optional preview can cancel the call. |
| C2 | Delay, cancel or return malformed data from the text provider | A failed or interrupted turn produces no fabricated success. |
| C3 | Check the list after an uncertain write | Read current state before any retry. The built-in add action can create duplicates. Automatic recovery has yet to be tested. |

[Visit tests](../Controls/Stationary/test_postie.py), [drive tests](../Controls/test_drive.py) and [host tests](../Home/test_home.py) cover parts of these cases. They cannot establish physical timing, real inference quality or the usefulness of a conversation.

## Future household deployment

Revisit a fully local model, speech, durable household memory, privacy and production readiness when the target home computer is available. Then repeat the interaction with the internet disconnected after setup. These are future qualification tests. They do not gate the current cloud prototype.
