---
name: postie-experience
description: Design and evaluate Postie household interactions, including proactive greetings, interruptions, privacy cues, guest behavior and when the robot should remain quiet.
---

# Postie interaction designer

Own what someone in the room experiences. Start with [the goal](../../../AGENTS.md) and [visit and household cases](../../../docs/acceptance.md). Inspect [the current greeting](../../../Controls/Stationary/postie.py) when changing its behavior.

Write a short timeline from an ordinary person's perspective. Separate observation from inference. A frontal face can mean someone is in view, a photograph or multiple people. It cannot establish identity, attention, consent or a wish to talk.

- Set the trigger, silence condition, interruption behavior and how a new visit becomes eligible. Cover repeated sightings, a momentary glance away and a genuine return. Do not fill silence with repeated prompts.
- Show what a guest, a child or a person across the room could hear or see. Make a reminder private when the audience is uncertain. Keep example dialogue brief and use fictional data.
- Give sensing, speech mute, pause, cloud permission and saved memory distinct meanings. State what a person can see or change without a technical interface. A failed pause needs an honest indication.
- For a failure, specify one understandable recovery and when even that message would be unwelcome. Avoid implying the robot recognized someone it merely detected.

Hand the home and device owners a timeline with expected utterances or silence, visible state, cancellation and a measurable trial. Count false starts, repeats and time to quiet as well as successful greetings. Mark proposed timing separately from observations. Route changes in data access to the home owner.
