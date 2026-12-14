# Interact with Postie on iPhone

## Shared Home

For [H1](../../../../docs/system-design.md#one-home-backend), run `python3 -m unittest discover -s Home -v`. [Core cases](../../../../Home/test_core.py) simulate the model and task readback. [Pi cases](../../../../Home/test_interfaces.py) exercise actual HTTP with a test model and separately inject loss during a pending observation. Verify an interrupted answer never enters history, duplicate approval yields one command and missing readback never claims a save.

Start the loopback server below. Run `python3 -m interfaces.pi` in the root alongside the simulator. Give a fictional name, ask for it again, then start a new terminal and check for a fresh visit. Correlate the question and delivery log with the displayed words. For the physical camera follow [Connect the Pi](../../../../Home/README.md#connect-the-pi). Leave during inference and check that the stale line never appears. Record which sensors, model and task results were real.

## Sub-features

- Tap through six expressions, ask by keyboard or voice, and rotate to desk mode.
- Consider a first offer, a renewed look, a possible speech cue and a meeting alert. Cancel stale offers on loss, mute, stop or background.
- Send a question or visual observation to Home, play its response and acknowledge only completed delivery.

## How to get to it (user POV)

Follow [Postie for iPhone](../../../../iOS/README.md). Try **Preview** first. Pair with **Home** to test a new question, a follow-up and an arrival. Keep the Mac and iPhone on the same trusted network. The simulator and a physical phone use different launcher options.

## Driving it with Xcode

From the repository root choose an iPhone simulator from `xcrun simctl list devices available`. Set `DEV` to its UDID and set `v=.agents/skills/verify-postie`. Boot it if necessary. Run once without the bridge to install the app and test the face and voice samples.

```sh
"$v/scripts/record" phone-simulator xcodebuild -project iOS/Postie.xcodeproj -scheme Postie \
  -destination "platform=iOS Simulator,id=$DEV" -parallel-testing-enabled NO test
```

Expect fourteen local interaction tests and two UI tests to pass. The three live cases skip when their prerequisites are absent. Check the UI test attachments for the portrait face, hearts and desk mode. Inspect the speaking state before tapping Stop.

For live testing start `uv run --no-project --script Home/server.py` with [ADC](../../../../iOS/README.md#set-up-google-cloud-on-the-mac) in another terminal. For the arrival case set `PORTRAIT` to a PNG portrait intended for online inference. The trial used the scikit-image astronaut sample. Copy the test image only into the simulator app's Documents folder. Rerun the test command above.

```sh
fixture="$(xcrun simctl get_app_container "$DEV" com.zwobill.Postie data)/Documents/postie-test-arrival.png"
cp -n "$PORTRAIT" "$fixture"
```

- **Question.** Verify the UI pairs, asks for the color of a ripe lemon and displays yellow. The UI test mutes sound. Correlate with the bridge log.
- **Voice.** The live interruption test must observe Sulafat playback, then stop it before the line enters delivered history. Check that a muted question incurs no TTS request.
- **Arrival.** Vision runs on the image once. The test repeats the observation every 250 ms and waits for a hosted decision. Record the text and elapsed time to the speaking state or explicit silence. A spoken turn must reach the synthesizer completion callback and enter dialogue. Inspect whether the decision made sense for this photo.
- **Cleanup.** Stop the bridge. Remove only the test portrait you copied. Look up the simulator container path again if Xcode moved it.

## Driving it on a Mac

Use the [Mac instructions](../../../../iOS/README.md#try-it-on-the-mac) for M1. From the root run `xcodebuild -project iOS/Postie.xcodeproj -scheme PostieMac -destination 'platform=macOS' -derivedDataPath "$OUT/Mac" build` with `OUT` set to a temporary folder. Launch `open --stdout "$OUT/home.log" --stderr "$OUT/events.log" "$OUT/Mac/Build/Products/Debug/Postie.app"`. Use the Mac’s Google ADC. Check that `/hello` reports `gemini-4-hydrogen`. Listen for the Sulafat voice and verify `Postie Gemini playback Sulafat` in the app log. Check that the mic meter works before, during and after playback. The app should log incoming audio every fifteen seconds even when the turn state is idle. Look away and back without leaving the chair. After a quiet minute, speak a new question without touching anything. Interrupt a reply and verify that another reply cannot start a recursive loop. Check the bridge log for an `observation`, a delivery and the subsequent question. Record observed speech separately from state transitions. Check loss, return, mute and closing the app when the live trial ends.

## Speaker echo

With Xcode and uv installed, run the following in the repository root. The first command builds the static Mac library and tests three synthetic room delays against the bundled Sulafat sample and an overlapping synthetic speaker. The second command uses a Debug build from the Mac recipe above. Close the regular app first. This plays the same clip twice through the Mac speaker, counts nonempty recognition callbacks with and without a reference, then closes. It does not start the model or camera. Run in a quiet room at an audible volume.

~~~sh
"$v/scripts/record" echo-replay uv run --no-project --script iOS/Audio/test_echo.py
open --env POSTIE_ECHO_TEST_WAV="$PWD/iOS/Preview/Sulafat.wav" --stderr "$OUT/echo.log" "$OUT/Mac/Build/Products/Debug/Postie.app"
~~~

Inspect both “Postie echo check” lines. The first pass needs measurable pickup for a useful comparison. Look for zero transcripts with the reference and check a separate live run for a complete reply and no immediate automatic question. Test an intentional interruption separately. Never count a simulator question as Mac speech.

## Daily tasks

Run [M4](../../../../docs/acceptance.md#changing-a-feature) against a disconnected profile for the simulator, then run `python3 benchmarks/run.py services --live` for [two fictional services](../../../../benchmarks/README.md#verify-the-app-handoff). The simulator asks about email and then names Gmail. The double-tap interaction test uses a fake device port. Verify one approval, one execution and one result, then compare the caption with Home’s verdict. Check clarification, setup guidance and no provider-specific button.

```sh
(cd Home && python3 -m unittest test_service)
printf '%s\n' '{"question":"Which projects are in Notion?","history":[]}' | "$HOME/.hermes/hermes-agent/venv/bin/python" Home/hermes_service.py
```

Inspect the model, skills viewed and tools called. Compare the answer to the named account, change providers, disconnect, interrupt and retry. Inspect server logs for unintended calls. A successful worker result alone cannot establish correct account selection. For local operations check a calendar alert, cancel a reminder draft and verify a separate save against the list and alarm. Keep personal data out of evidence.

## Driving it on a phone

Verify camera orientation and eye tracking in portrait and both landscape directions. Walk in, stay, then leave and return after ten seconds. Repeat with a brief glance away, an empty chair and a busy person. With Home enabled, show a note, speak a question, ask a follow-up, and leave while a reply is pending. Repeat during speech, then with mute, stop, Wi-Fi loss and backgrounding. Record words actually heard, time to first sound and to silence, missed greetings, repeated prompts, recognition errors and stale responses. Verify that **Keep microphone on** restores input after a system interruption and that the phone does not answer its own voice.

## Gotchas

A still portrait tests detection and transport. It cannot validate a moving listener, phone audio, LAN access or a camera angle. The simulator selects CPU execution for Vision. On hardware Apple chooses the compute device. A photo may count as a person. A transient miss blocks proactive playback until visibility returns. A sustained loss clears the exchange. The mic stays available. A visual cue can be wrong.
