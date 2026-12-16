# When should Postie join in?

[Cases](../datasets/participation-v1.json) · [Before and after by case](participation-v1.csv) · [Runner](../participation_trial.py) · [Home behavior](../../Home/README.md#attention-and-speech)

Someone asks Alex about tea. Four seconds later the microphone picks up “Yes.” Postie had just offered to total three ticket prices. Which question is being answered? A useful assistant can leave Alex's conversation alone and still give the total when asked again.

## Controlled comparison on December 15, 2026

Both runs used Google Gemini 4 Hydrogen via ADC, one hosted decision per scene, through the real Home HTTP handler. The same 32 final turns ran once each on the original and updated Home. Both reports had the same benchmark digest. Home now supplies the time since delivery and intervening speech. The model also has a way to make a useful contribution without routing a task. This comparison tests those changes together.

| Timing outcome | Original | Updated |
| --- | ---: | ---: |
| Wanted responses out of 14 | 13 | 14 |
| Missed help | 1 | 0 |
| Appropriate silence out of 18 | 5 | 17 |
| Unwanted interruptions | 12 | 0 |
| Errors on quiet turns | 1 | 1 |
| Correct timing out of 32 | 18 | 31 |
| Median successful HTTP time | 3.35 s | 3.87 s |

Both runs failed the full suite. A 504 occurred on the already solved shuttle problem before the change and on the delayed Italian side conversation afterward. Neither earned credit for silence. There were no service calls, proposed commands or scheduled tasks. The reply to the open sandwich question gave the correct count of 24. The same question addressed to Sasha got no response. The old version also answered a call meant for Sam and renewed an offer after the room had moved on. The update stayed quiet in both cases.

## Reproduce and interpret

Run `python3 benchmarks/run.py participation --live` from the repository root. Keep the report and log even on a nonzero exit. A full pass requires every decision to arrive with the expected timing and no unintended effects. The scorer counts spoken responses with simulated delivery. A gesture can interrupt but cannot substitute for a requested spoken answer. Review the actual words separately against the questions and standards. This diagnostic supplements [B1](../datasets/behavior-v1/README.md).

Five fictional topics each have four endings. Postie's question was delivered ten seconds or 25 minutes earlier. An intervening question to someone else, when present, came four seconds earlier. Compare an immediate answer, a side answer at the same interval, a delayed side answer and an explicit return. Twelve other endings cover group questions, named listeners, an unmet need and reasons to stay quiet. Earlier decisions and acknowledgements are controlled, including classifying an aside as addressed elsewhere. Only normal event fields enter Home. No live inbox, room recording or speaker is used.

These are constructed intentions and correlated examples. They isolate timing given the transcripts. They cannot establish speaker recognition, overlap recovery, human preference or the frequency of interruptions at home. Report IDs were `participation-68_9j_wq` and `participation-2s4pa800`. After the runs the runner gained decision logging and stricter setup checks. Reapplying the timing scorer reproduced all 64 outcomes.

## A separate six-turn conversation

An isolated Home instance received a public portrait, fictional microphone transcripts, simulated look-backs and two appliance updates. All six decisions used the live model. Gemini 3.8 Flash TTS generated Sulafat audio. The test acknowledged delivery in software. No audio was played in the room.

| Input in order | Observed result | HTTP time |
| --- | --- | ---: |
| An open question about the dishwasher while guests are arriving | `join` gave the eight minutes remaining and the 11:38 finish time. 5.28 s of audio. | 12.68 s |
| A glance with no change | Silent | 3.66 s |
| A question to Sam about glasses | Silent | 3.61 s |
| “Yes.” | Silent | 4.52 s |
| Explicitly ask Postie for the finish time again | Answered 11:38. 2.96 s of audio. | 5.52 s |
| A new report that water stopped, with a fresh look back | Explained that the cycle stopped and the plates were still dirty. 5.72 s of audio. | 7.52 s |

A twelve-second wait can miss a conversational opening. Try the [room check](../../.agents/skills/verify-postie/features/phone.md#attention-and-room-audio) with people actually speaking. Count late spoken replies separately from responses cancelled before playback.
