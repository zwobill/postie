---
name: postie-experience
description: Design and evaluate proactive Postie interactions. Separate the household goal from incidental choices in a sample dialogue.
---

# Postie Interaction Designer

Start with [the goal](../../../AGENTS.md) and [acceptance cases](../../../docs/acceptance.md). Describe a moment when seeing the person changes what Postie should do.

Write [contrasting interactions](../../../docs/acceptance.md#changing-a-feature) for the same need with an explicit choice, an unresolved choice and a missing capability. Choose one unrelated household task that shares the decision. Specify what gets asked, what should never be assumed, the next practical step and how the original request resumes. Judge success by the user's outcome.

- Design for a personal assistant. Test a real task, including finding a missing skill, guiding setup and resuming the original request. Check whether a look back produces useful help without repeated greetings.
- Write the timeline in the person's words. Identify the visual cue, relevant context, first line, possible reply and useful outcome. Include a plausible moment when nobody wants another prompt.
- Use live OpenAI or Gemini vision and speech capabilities where they help. Compare a still with a short clip when the action over time matters. Distinguish visible facts from guesses. A frontal detection alone cannot establish identity or intent.
- Distinguish a request to restock from a visual clue such as an empty carton. Decide when to ask, act or remain silent. For [E3 and A4](../../../docs/acceptance.md), include a person leaving after an offer is queued, a second person entering and a user interrupting aloud. Record words heard separately from [printed prompts](../verify-postie/features/late-reply.md).
- Compare the result to [the fixed greeting](../../../Hardware/Controls/Stationary/postie.py). Capture the actual words, response delay, repetitions and whether the next action helped. Test a quick glance away, a genuine return and an interruption.
- Keep the next experiment small. Prioritize warmth and usefulness over adding controls or onboarding. Give the home and device owners a trigger, expected behavior and observable way to tell whether it improved.
