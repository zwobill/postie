# Can Postie manage three tasks after a restart?

19 December 2026 · [Paired queue readbacks and answers](multitask-v1.csv) · [Workload and reproduction](../datasets/household-multitask-v1/README.md) · [Run manifest](multitask-runs.csv)

**Memory helped when the user asked for a recap first.** Both configurations completed 10 of 30 one-request trials. With an extra question before scheduling, shared memory completed nine of ten trials and default Home completed none. The nine gains all came from that extra turn.

| Complete scenarios | Memory off | Shared Blackbox |
| --- | ---: | ---: |
| Cancel one of two parcels by color, keep the other and water the ferns | 10/10 | 10/10 |
| Cancel one parcel by the recipient named in an earlier chat | 0/10 | 0/10 |
| Add a reminder for a previously assigned item between two deadlines | 0/10 | 0/10 |
| Ask what the item was, then give the identical reminder request | 0/10 | 9/10 |
| **All scenarios** | **10/40 (25%)** | **19/40 (47.5%)** |

Each row combines two variations repeated five times. The one-request subtotal covers the first three rows. The two named cancellations passed every run in both configurations. With memory, the tripod recap also passed every time. Across the five runs, default Home always passed 2/8. Shared memory passed 4, 3, 4, 4 and 4 of eight, a median of 4/8. Both failed 21 paired trials, both passed ten, and only memory passed nine. No trial passed only with memory off. Excluding three pairs with a timeout leaves eight gains and zero losses.

## What changed in the queue

| Observed effect | Memory off | Shared Blackbox |
| --- | ---: | ---: |
| Correct cancellations | 10/20 | 10/20 |
| Correct additions | 0/20 | 9/20 |
| Requests leaving the queue unchanged | 30/40 | 21/40 |
| Changes to the wrong task or wrong item | 0/40 | 0/40 |
| Unaffected reminders preserved and acknowledged exactly once | 80/80 | 80/80 |
| Unaffected reminders delivered on schedule, including interrupted retries | 75/80 | 75/80 |
| Requested cancellations that still played | 10/20 | 10/20 |
| Missed or incorrect due lines | 25/100 | 16/100 |
| Unwanted interruptions on expected quiet steps | 10/60 | 10/60 |

All ten requests to cancel by recipient left both parcels queued in each configuration. With memory, Gemini never requested a search for the recipient. It asked for clarification in all ten trials. In five trials per side the unwanted parcel played first and delayed the other parcel by one simulated minute. Each failure can affect several checks, so the rows overlap.

In all ten direct food-drive requests, the archive supplied the correct assignment and the assistant named the item. **None created the requested reminder.** After a separate recap, all ten correct items reached the scheduling turn in recent dialogue. Nine were scheduled and delivered. The other scheduling call timed out.

## Time and usage

| Measure | Memory off | Shared Blackbox |
| --- | ---: | ---: |
| Median response time per measured question | 3.41 s | 5.00 s |
| 95th percentile response time | 5.84 s | 8.79 s |
| Median time for the direct addition request | 4.23 s | 8.09 s |
| Median sum for the recap and addition requests | 6.62 s | 10.75 s |
| Model calls including failures | 50 | 70 |
| Reported tokens | 108,514 | 165,303 |
| HTTP 504s and corresponding missing token totals | 2 | 1 |

Timing covers HTTP response time for all 50 user questions per configuration, including failed calls. The 95th percentile uses nearest rank. The two-turn sum excludes the human pause. The direct and recap times include failed tasks. Blackbox added 20 answer calls. Billing data was unavailable.

## Why a recap changes the result

In seed 51, the queue already held a 9:00 call to the plumber and a 9:30 library return. An earlier exchange assigned the tripod to the food drive and the lantern to the stage crew. Home restarted. The user requested a 9:15 reminder to bring the assigned item.

- **Direct request.** Gemini searched for “food drive item assigned”. The answer call received the correct original exchange and named the tripod. It also said no reminder service was connected. That explanation was wrong. [Home has a scheduler](../../Home/schedule.py), but the [recall response](../../Home/core.py) can only answer. The queue still had two entries. No reminder played at 9:15.
- **First ask which item.** The assistant answered “Tripod.” That answer entered recent dialogue when the simulated client acknowledged it. On the identical reminder request, Gemini selected `announce`. SQLite showed three rows with the tripod between the existing reminders. All three played in order and the final queue was empty.

The parcel cases exposed a different problem. When the color was explicit, Home could use the existing pending reminder references. When the user named Nell, the queue showed colors without recipients. The assignment was in an earlier conversation. A request for clarification left both reminders active. The trial did not supply a further answer. It scores a missed cancellation separately from cancelling the wrong task.

## Cross-check on a fully live start

In the [earlier ten days per configuration](chat-memory-v1.md), the model also had to create the original reminders. A separate inspection of those saved traces checked both creations, preserving the queue during a topic switch, cancelling only the lantern, quiet at the cancelled deadline, delivery of the tripod and no repeat. This sequence passed 9/10 with memory off and 10/10 with it on. The sole failure was a timeout setting the first reminder in seed 43, Friday. Both configurations delivered the tripod on all ten days. The extra success cannot establish better scheduling. These counts exclude the swim notice and later recall question and stay separate from the new trial.

## Measurement boundary

[Reproduce the study](../datasets/household-multitask-v1/README.md) with the [frozen cases](../datasets/household-multitask-v1/stories.json), [checks](../datasets/household-multitask-v1/checks.json) and [run manifest](multitask-runs.csv). We used Google Vertex AI with `gemini-4-hydrogen`, Postie commit `815eaf9`, Blackbox `de8a89f` and H3 scorer version 2. Seeds 51–55 ran sequentially. Each shuffled the stories and alternated which configuration went first. Every run used isolated storage. Scores include timeouts and later steps affected by an earlier mistake. No failed turn was retried. We made no changes to Home, its prompts or its action permissions.

The initial statements and reminders used fixed decisions through the real Home handler. These earlier statements had no extracted mention types. Live decisions began after a restart. Each edit was checked through a separate SQLite connection and each expected delivery against an acknowledgment. The clock, restarts, transcripts, playback interruptions and receipts were simulated. This measures switching among spoken reminders for one synthetic user. It does not cover simultaneous requests from different people, real audio, external calendars or open-ended projects. The eight stories repeat across seeds. They measure consistency within this test.
