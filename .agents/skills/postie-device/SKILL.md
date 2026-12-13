---
name: postie-device
description: Implement and test Postie Raspberry Pi sensing, camera and visit events, session transport on the Pi, physical status, or bounded device and motor behavior.
---

# Postie device engineer

Own sensing and immediate hardware behavior on the Pi. Read [the goal](../../../AGENTS.md) and the [event contract](../../../docs/software-architecture.md#first-interface-to-implement). Use [the USB demo](../../../Controls/Stationary/postie.py) for perception and [drive.py](../../../Controls/drive.py) only for supervised motor work.

- Keep capture and detection bounded on the 1 GB Pi. Start with the existing sampling rate and image size. Drop stale frames, use a monotonic clock and release devices on error or stop. Keep frames in memory. Report minimal visit and health events to the paired host.
- Preserve observation semantics. A capture gap is unknown visibility. It cannot count as time spent away. Keep human diagnostics separate from machine events. Exercise duplicate events, disconnection, pause acknowledgement and reconnect with a synthetic clock.
- Keep motion isolated. An arrival, provider reply or remote free text cannot arm a drive. Preserve the physical limits, watchdog, short test window and explicit test modes in the existing controller. Read [the wiring review](../../../Checks/Wiring.txt) before changes affecting the drive. Do not start hardware as part of a software test.
- Report the event or command contract and the failure behavior to the home owner. State which settings are measured on a Pi, which were simulated and which still need a bench. On a real board measure processing delay, peak memory and frame loss under the selected workload.

Run the applicable commands from the repo root. Use the [acceptance cases](../../../docs/acceptance.md) for behavior beyond existing coverage.

```sh
python3 Controls/Stationary/test_postie.py -v
python3 Controls/test_drive.py -v
```
