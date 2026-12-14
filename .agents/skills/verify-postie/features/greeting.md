# Hear one greeting per visit

This recipe checks the frozen kit and version 1 replay. Exercise the current robot interface with [shared Home](phone.md#shared-home).

Walk into view and hear one greeting. Stay seated or glance away briefly and Postie stays quiet. Leave and come back to hear a new greeting.

## Sub-features

- `hello-arrival` waits for a steady frontal face.
- `hello-repeat` suppresses another greeting on a short glance away or camera gap.
- `hello-return` allows another greeting after ten observed seconds of absence.
- `hello-stop` ends the session and releases the camera.

## How to get to it (user POV)

Double-click `Hardware/Controls/Stationary/Start Postie.command` on the Mac or launch it in Terminal. The Pi console offers a text-only path. The Mac replay needs no camera.

## Driving it with the Mac launcher

**Preconditions**

Follow [First hello](../../../../Hardware/Controls/Stationary/Read%20me.md) for a stationary Pi, an available USB camera, SSH and Mac audio. Keep the motors disconnected. For the replay follow [Launch](../SKILL.md#launch).

- **Check the launcher.** Run `bash -n "Hardware/Controls/Stationary/Start Postie.command"`. A zero exit verifies shell syntax only.
- **Start on the Mac.** Run `bash "Hardware/Controls/Stationary/Start Postie.command"` and enter the Pi login. Wait for `USB video working` and `Ready. Look toward the webcam.`
- **Visit.** Face the camera for at least a second. Expect `Postie >` and one audible greeting. Turn away for three seconds, then return. Expect no second greeting. Leave until `Ready again`, then return. Expect a second greeting. Press Control-C and check camera release.
- **Pi console.** From a repository checkout on the Pi run `python3 Hardware/Controls/Stationary/postie.py`. In the standalone release omit the `Hardware/` prefix. Repeat the sequence and count printed greetings. Supply `--device` with a detected USB video node if needed.
- **Replay.** Run `"$v/scripts/record" visit-replay uv run --directory benchmarks --frozen python -m postie_home demo`. Expect greetings at 1 and 17 simulated seconds. Run `"$v/scripts/record" greeting-tests python3 Hardware/Controls/Stationary/test_postie.py -v` for frame gaps and camera cleanup.

## Gotchas

A picture can trigger the detector. Several faces count as one visit. The launcher speaks fixed phrases. Record any missing Pi, SSH, camera or audio prerequisite separately. The replay provides no evidence of audible output.
