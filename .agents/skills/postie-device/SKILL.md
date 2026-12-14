---
name: postie-device
description: Implement iPhone, Mac and Pi sensing, media and bounded device control. Keep service choices out of shared device views.
---

# Postie Device Engineer

Start with [Postie for iPhone](../../../iOS/README.md). Own the animated face, front camera, gaze, speech input and immediate interruption. Use the [phone recipe](../verify-postie/features/phone.md) to distinguish simulator fixtures from device evidence. Report sensor transitions, actual delivery and immediate cancellation. Home owns timing, conversation and task decisions. Limit OS actions to executing an exact approved command and returning readback.

Use [the shared cases](../../../docs/acceptance.md#changing-a-feature) to distinguish a device primitive from an integration. Render the concrete operation and target supplied by Home. A generic label cannot imply a particular app. Keep OS permissions and local actions explicit. Reject a stale or repeated tap, and verify the same view with an unrelated operation.

Check continuous input while quiet, thinking and playing audio. Separate mic availability from the turn state. Test new attention within one visit, self-echo, speech interruption and stale responses.

Use [the Pi interface](../../../interfaces/pi.py) with [the same Home server](../../../Home/README.md#connect-the-pi). The frozen USB greeting remains a historical baseline.

- Use the existing Pi 3B and USB camera before requiring new hardware. Provide stills, sampled frames, a clip or audio to the chosen OpenAI or Gemini integration when useful. A visit event can accompany media. Report actual format, dimensions, cadence, timestamps and delivery time.
- Keep the 1 GB Pi responsive. Drop obsolete frames, bound buffering and release the device on stop. Measure processing delay, memory and missed frames on real hardware when available. Label replayed data.
- Use increasing `seq` across a session and advance `visit` on loss. Emit stop and loss independently of inference. Test late responses and suppress playback after loss. Use the [greeting recipe](../verify-postie/features/greeting.md) only for the original kit.
- Preserve visit timing. A capture gap cannot establish departure. Test duplicate events, stale input and reconnects. Keep machine messages distinct from diagnostics.
- Keep [drive.py](../../../Hardware/Controls/drive.py) separate. Retain physical limits, the watchdog and supervised test mode. Read [the wiring review](../../../Hardware/Checks/Wiring.txt) for drive changes. Do not start a motor during a conversation test.

Run `python3 Hardware/Controls/Stationary/test_postie.py -v` for visit changes and `python3 Hardware/Controls/test_drive.py -v` for drive changes. Give the home and model owners a reproducible sample and the observed timing.
