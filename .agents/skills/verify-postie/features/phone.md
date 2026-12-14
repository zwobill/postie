# Interact with Postie on iPhone

## Sub-features

- Tap through six expressions, ask by keyboard or voice, and rotate to desk mode.
- Detect a face, consider one greeting, cancel on loss, mute, stop or background.
- Send one image or question to Gemini 4 Hydrogen, carry forward delivered dialogue, and play a spoken answer.

## How to get to it (user POV)

Follow [Postie for iPhone](../../../../iOS/README.md). Try **Preview** first. Pair with **Home** to test a new question, a follow-up and an arrival. Keep the Mac and iPhone on the same trusted network. The simulator and a physical phone use different launcher options.

## Driving it with Xcode

From the repository root choose an iPhone simulator from `xcrun simctl list devices available`. Set `DEV` to its UDID and set `v=.agents/skills/verify-postie`. Boot it if necessary. Run once without the bridge to install the app and test the built-in responses.

```sh
"$v/scripts/record" phone-simulator xcodebuild -project iOS/Postie.xcodeproj -scheme Postie \
  -destination "platform=iOS Simulator,id=$DEV" -parallel-testing-enabled NO test
```

Expect seven local interaction tests and two UI tests to pass. The three live cases skip when their prerequisites are absent. Check the UI test attachments for the portrait face, hearts and desk mode. Inspect the speaking state before tapping Stop.

For live testing start `uv run --no-project --script Home/phone_bridge.py` with [ADC](../../../../iOS/README.md#set-up-google-cloud-on-the-mac) in another terminal. For the arrival case set `PORTRAIT` to a PNG portrait intended for online inference. The trial used the scikit-image astronaut sample. Copy the test image only into the simulator app's Documents folder. Rerun the test command above.

```sh
fixture="$(xcrun simctl get_app_container "$DEV" com.zwobill.Postie data)/Documents/postie-test-arrival.png"
cp -n "$PORTRAIT" "$fixture"
```

- **Question.** Verify the UI pairs, asks for the color of a ripe lemon and displays yellow. The UI test mutes sound. Correlate with the bridge log.
- **Voice.** The live interruption test must observe Sulafat playback, then stop it before the line enters delivered history. Check that a muted question incurs no TTS request.
- **Arrival.** Vision runs on the image once. The test repeats the observation every 250 ms and waits for a hosted decision. Record the text and elapsed time to the speaking state or explicit silence. A spoken turn must reach the synthesizer completion callback and enter dialogue. Inspect whether the decision made sense for this photo.
- **Cleanup.** Stop the bridge. Remove only the test portrait you copied. Look up the simulator container path again if Xcode moved it.

## Driving it on a Mac

Use the [Mac instructions](../../../../iOS/README.md#try-it-on-the-mac) for M1. From the root run `xcodebuild -project iOS/Postie.xcodeproj -scheme PostieMac -destination 'platform=macOS' -derivedDataPath "$OUT/Mac" build` with `OUT` set to a temporary folder. Launch `open --stdout "$OUT/home.log" --stderr "$OUT/events.log" "$OUT/Mac/Build/Products/Debug/Postie.app"`. Use the Mac’s Google ADC. Check that `/hello` reports `gemini-4-hydrogen`. Listen for the Sulafat voice and verify `Postie Gemini playback Sulafat` in the app log. Expect camera frames, a detected arrival, thinking, speaking, listening and microphone start, then another thinking and speaking cycle on a reply. Check the bridge log for one arrival and the subsequent question. Record observed speech separately from state transitions. Check loss, return, mute and closing the app when the live trial ends.

## Driving it on a phone

Verify camera orientation and eye tracking in portrait and both landscape directions. Walk in, stay, then leave and return after ten seconds. Repeat with a brief glance away, an empty chair and a busy person. With Home enabled, show a note, speak a question, ask a follow-up, and leave while a reply is pending. Repeat during speech, then with mute, stop, Wi-Fi loss and backgrounding. Record words actually heard, time to first sound and to silence, missed greetings, repeated prompts, recognition errors and stale responses. Try **Listen after a question** and check that the phone does not transcribe its own voice.

## Gotchas

A still portrait tests detection and transport. It cannot validate a moving listener, phone audio, LAN access or a camera angle. The simulator selects CPU execution for Vision. On hardware Apple chooses the compute device. A photo may count as a person. A single missed detection during an established visit interrupts the turn. No tests here claim household actions.
