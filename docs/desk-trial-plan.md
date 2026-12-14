# Next milestone · One useful conversation at the desk

**Status · Planned.** [Feature map](feature-map.md) · [Interaction design](software-architecture.md) · [Acceptance cases](acceptance.md)

I sit down with a note about oat milk. I'm on a call, so Postie waits. I put the phone down and start packing a grocery bag. Postie asks, “Want me to put oat milk on the list?” I say, “Yes, the usual.” Postie adds the household's usual oat milk once and confirms after checking the list. If I walk away before the question starts, the next person hears nothing about it.

The decision is whether seeing a change in the room helps Postie speak at a useful moment. The [runtime comparison](system-design.md#memory-and-editing-after-a-restart) measured fresh text sessions. It cannot tell us when a person would welcome speech or how quickly a live system can respond.

## 1. Connect sight to a cancellable offer

**First deliverable · Device, Models and Home.** One Mac command runs a stationary desk trial. Keep the [existing greeting launcher](../Controls/Stationary/Start%20Postie.command) usable as a baseline. Leave the frozen kit unchanged.

1. Verify SSH, the Pi 3B USB camera and Mac audio using the [greeting check](../.agents/skills/verify-postie/features/greeting.md). Check that the camera can see the face and read the note from the same position.
2. Stream the [visit events](software-architecture.md#first-interface-to-implement) from the Pi without blocking detection. Transfer a timestamped still separately. The Mac associates the image and result with the original session, visit and turn. Loss, mute and stop go directly to the Mac while inference runs.
3. Use one running Hermes client on the Mac with hosted OpenAI vision. Try the two [grocery cards](../Home/assist_trial.py) on paper and an unrelated object under different lighting and distances. Start with a printed decision. Treat the note as a reason to offer help. Keep list writes disabled until the two-way voice trial.
4. Enable one short audible offer through Mac speech. Recheck current visibility, visit, turn, mute and whether the offer already played. Deliberately hold a valid result, leave, then release it after a new visit starts. Repeat with a result queued just before playback. Log deliberate delays separately.

**Exit check · A3 and E3.** In a receptive visit the correct note produces one audible offer. The already-bought card and unrelated object produce none. No stale, muted or repeated offer starts. A brief glance away cannot produce a second opener. Verify actual audio separately from printed decisions. If recognition fails, check the captured frame before changing the model.

## 2. Test whether timing helps

**Experience and Home · A5.** Record matched visits with the same proposed line. Include immediate interest, an ongoing call, a call ending with and without shopping activity, a resumed call and a visit where no offer is wanted. Ask the participant to mark acceptable moments or “never” before revealing results.

Replay each visit under three policies using only evidence available at each instant. The first offers on arrival. The second asks Hermes once on arrival. The third lets Hermes reassess when the scene changes. Keep the proposed line fixed. Compare a still with a short sequence if the action is ambiguous. Record which cues were actually available. Without usable audio, a lowered phone alone cannot confirm the call ended.

Count unwanted interruptions, missed wanted offers and repeats per participant. Time arrival to first audible word and relevant scene change to first audible word separately. Compare a fresh process with a running client on the same frames. Record capture, transfer, inference and playback times so a late correct decision can be distinguished from a bad judgment.

**Decision.** Keep reassessment only if it reduces interruptions without increasing missed offers. If the evidence is mixed, retain the simpler path for the next trial. If the useful moment expires before speech, test preparing context earlier and measure again.

## 3. Complete one spoken action

**Home and Experience · A4, A7 and C3.** Start with the Mac microphone and speaker. Use the question that actually played to interpret a short answer. Inject an unrelated calendar event before “yes, the usual.” Check a clear yes, a correction, “no,” silence, a cancelled question and an interruption mid-sentence.

Home Assistant Core owns the temporary shopping list. Read back the exact item before confirming. Drop one acknowledgement after a successful write and reconcile before retrying. A new listener must never inherit the previous question. If the detector misses a listener change, record the failure. Interrupting speech leaves any completed write intact.

**Exit check.** One confirmed request produces one correct open item, including after the lost acknowledgement. Declines, silence and replies to a cancelled question produce no write. Time speech interruption to actual silence. Compare a voice framework only if the simple path exposes a specific gap.

## Evidence and scope

Save a per-visit record of the inputs, runtime and model, expected timing window, decision, words actually heard, timestamps, list before and after, and any simulated step. Keep personal media outside the repository. Report failures alongside successes.

Use Hermes alone for this prototype. Revisit the runtime if warm measurements point to it as the bottleneck. Keep wheels, projection and autonomous skill updates out of this trial. A future household model can repeat the same visits and list checks through the host interface.
