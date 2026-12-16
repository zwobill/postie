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

Use the [Mac instructions](../../../../iOS/README.md#try-it-on-the-mac) for M1. From the root run `xcodebuild -project iOS/Postie.xcodeproj -scheme PostieMac -destination 'platform=macOS' -derivedDataPath "$OUT/Mac" build` with `OUT` set to a temporary folder. Launch `open --stdout "$OUT/home.log" --stderr "$OUT/events.log" "$OUT/Mac/Build/Products/Debug/Postie.app"`. Use the Mac’s Google ADC. Check that `/hello` reports `gemini-4-hydrogen`. Listen for the Sulafat voice and verify `Postie Gemini playback Sulafat` in the app log. Check that the mic meter works before, during and after playback. The app should log incoming audio every fifteen seconds even when the turn state is idle. Look away and back without leaving the chair. After a quiet minute, say “Hey Postie” and ask a new question without touching anything. Interrupt a reply and verify that another reply cannot start a recursive loop. Check the bridge log for an `observation`, a delivery and the subsequent question. Record observed speech separately from state transitions. Check loss, return, mute and closing the app when the live trial ends.

## Voice entry

For M12 run `python3 -m unittest discover -s Home -p test_attention.py -v` and the [simulator checks](#driving-it-with-xcode). Compare “What is seven plus three?” with “Hey Postie, what is seven plus three?” at idle. Only the latter should reach the model. Try “And double that?” after five seconds, then again after 13 seconds of silence. Check that only a completed delivery renews the window and stop or departure ends it.

Say “Postie” alone. Check for **Listening…** and zero synthesis. Ask for a spoken reminder in two minutes. Advance an isolated clock and verify one due line and a receipt. Repeat with a near-term appointment and synthetic [household changes](../../../../docs/home-events.md). Verify a tap and a typed request work without the name. Try room speech during a reply, then “stop”. Record false activations, missed names and successful interruptions separately. A transcript fixture measures the gate only.

## Recover from a missed response

Run the [simulator checks](#driving-it-with-xcode) including `testObservationFailuresDoNotInterruptAndNextQuestionWorks` and `testDirectTimeoutAndOfflineRecovery`. Fail both arrival and look-back requests. Verify idle state, the previous caption and expression, no alert, no audio, no delivery and no interrupt sent to Home. Verify a later question succeeds. A direct HTTP 504 should display a model timeout. Simulate connection refusal on a speaker poll, then restore connectivity and verify the offline hint clears.

Run `python3 -m unittest discover -s Home -p test_token_usage.py -v`. For an isolated HTTP check, inject a single `requests.exceptions.ReadTimeout` at the Gemini transport and verify 504, an empty response and missing token totals. Restore the provider and ask a new question with synthesis enabled. Check the actual response, voice and usage. Count the failed request separately from a successful decision to stay quiet.

## Expressive replies

Use the [face requests](../../../../iOS/README.md#ask-for-a-face) against the updated Home. Check for one decision, different eyes on the wink, no speech request on silent replies, a receipt for the displayed pose, and a different combination after asking again. Compare an ordinary spoken celebration with a phrase directed at another person. Check for a speech call only on the spoken answer. A wait or skip decision must leave the existing face intact. Interrupt before delivery and verify no late expression appears.

Run `python3 -m unittest discover -s Home -p test_core.py -v` and the [simulator tests](#driving-it-with-xcode). Inspect `testSilentExpressionIsDisplayedAndAcknowledgedWithoutPlayback`. Compare what the screen shows to the returned parts, allowing for animation. Record timeouts separately from intentional silence.

## Token usage

Run `python3 -m unittest discover -s Home -p test_token_usage.py -v`. For hosted verification use an isolated Home and set `POSTIE_STATE_DIR` to the same temporary directory for Home and the [report command](../../../../Home/README.md#token-usage). Keep test calls out of the household ledger. Ask a short question with speech on, then request integration setup with speech off. Confirm separate decision, speech and service counts. Check that a multi-call Hermes turn contributes its total once.

Compare a silent microphone decision with an idle speaker poll, a stale response and a timeout. Only provider attempts create usage records. Confirm missing totals are shown separately, daily sums agree with reported totals and a dashboard refresh does not make a provider request. Check the same database after restarting Home.

## Recent activity

Run `python3 benchmarks/run.py continuity --live`. Check all eight [M7 cases](../../../../benchmarks/datasets/continuity-v1/episodes.json). Inspect the activity supplied to the second decision, the actual words, device receipt and HTTP status. A 502 is a failure even if nothing was heard. The clock, visits, events and playback receipts are simulated. Only fictional data enters the reports.

Compare the two shuttle sources, then change the gate while holding the gap fixed. An interrupted offer must remain eligible. Repeat the timer cue with an already completed and a still unfinished task. Check an explicit request after loss with no previous transcript. On the Mac repeat a real offer, decline it, leave and return. Count audible repetitions separately from generated speech.

## Desk greetings

Use the [attention commands](#attention-and-room-audio) and [v2 dataset](../../../../benchmarks/datasets/attention-v2.json) for M11. Check that a first morning, a three-hour absence and the next morning get brief greetings. Verify silence on a glance, possible speech, one-minute and four-minute breaks and a camera flicker. Check the timer interrupts once. Count an upstream timeout as a failed case even when the expected result was silence. Home tests cover persistence, clock rollover, speaker polls, waiting for attention, an interrupted hello and a due reminder.

For a room check, compare the first arrival with a short return. Match `assessment: greet` to the same delivery and receipt tags and check actual audio. A welcome should leave space for the person to speak. Confirm an interrupted greeting never records completion. Use separate temporary state for synthetic time or restart tests. Do not clear the live desk's memory to manufacture a greeting.

## Attention and room audio

The hosted attention and participation trials explicitly enable the earlier shared-room behavior for comparison. Use [M12](#voice-entry) for the default voice behavior.

Run from the project root. Set `OUT` to a temporary folder. The hosted benchmark uses a public scikit-image portrait, synthetic cues, an unchanged fictional schedule, an isolated in-memory queue and simulated playback receipts. It makes live Google requests. It cannot access a room recording or the household queue.

~~~sh
python3 -m unittest discover -s Home -p test_attention.py -v
python3 benchmarks/run.py attention --live
python3 benchmarks/run.py participation --live
xcrun swiftc iOS/Mac/RoomRecording.swift iOS/Audio/test_recording.swift -o "$OUT/record-test"
"$OUT/record-test"
~~~

Read the fourteen [labeled turns](../../../../benchmarks/datasets/attention-v2.json) in order. Keep silence, useful speech, missed requests, unintended writes and service errors distinct. Review each generated line in the report. A keyword match alone cannot judge helpfulness. The Swift test verifies channel order, file rotation, timeline markers, stop and storage limits using generated samples.

For [participation](../../../../benchmarks/evidence/participation-v1.md), compare the same short answer immediately after Postie's question and after someone else's question. Try an explicit return, a problem open to the room and a named listener. Verify the words against the standard separately from timing. In a live trace match `assessment: join` to a receipt. Check for one useful line, no task and no repeat on a glance. Then change a material fact and check that Postie can speak again.

For a live Mac run with recording enabled on that machine, verify the red status and open the [local recording folder](../../../../iOS/README.md#local-room-recordings-on-mac). Check that the FLAC grows while quiet and during replies. Match `timeline.jsonl` start time and frame offsets to optional [Home trace](../../../../Home/README.md#local-conversation-trace) completion times minus request latency. Check gaps before interpreting offsets. Verify playback separately with the Mac log and delivery receipt. Never copy personal media or traces into benchmark fixtures.

Return to the desk twice. Look back and pause without asking for help. Speak to someone else, then ask Postie a real question and answer a follow-up without saying her name. Include another person talking during an assistant reply. Check for missed interruptions and stray commands. Compare a new deadline against an unchanged schedule. Count completed repetitions per hour, delayed or missed useful offers, false activations per hour and missed directed requests. Sample quiet intervals as well as submitted turns. Label the intended listener and overlapping sound independently of model predictions. Hold out whole sessions when comparing models.

## Speaker echo

With Xcode and uv installed, run the following in the repository root. The first command builds the static Mac library and tests three synthetic room delays against the bundled Sulafat sample and an overlapping synthetic speaker. The second command uses a Debug build from the Mac recipe above. Close the regular app first. This plays the same clip twice through the Mac speaker, counts nonempty recognition callbacks with and without a reference, then closes. It does not start the model or camera. Run in a quiet room at an audible volume.

~~~sh
"$v/scripts/record" echo-replay uv run --no-project --script iOS/Audio/test_echo.py
open --env POSTIE_ECHO_TEST_WAV="$PWD/iOS/Preview/Sulafat.wav" --stderr "$OUT/echo.log" "$OUT/Mac/Build/Products/Debug/Postie.app"
~~~

Inspect both “Postie echo check” lines. The first pass needs measurable pickup for a useful comparison. Look for zero transcripts with the reference and check a separate live run for a complete reply and no immediate automatic question. Test an intentional interruption separately. Never count a simulator question as Mac speech.

## Spoken reminders

Run `python3 -m unittest discover -s Home -p test_planning.py -v`. Check a delayed route lookup during loss, the midnight boundary, a restart, competing speakers, interruption and cancellation. The estimated durations in these tests are simulated.

For a live M5 run, follow the [server trace recipe](../../../../Home/README.md#local-conversation-trace) with an isolated `POSTIE_STATE_DIR`. Upgrade Home and the client together. Check the Mac clock. Ask Postie to remind you of a speaker test one minute from now. Leave the Mac awake, idle and unmuted. Check the stored instant in `speech.sqlite3`, a `ready` reply, actual playback and a matching `receipt`. Expect no Apple Reminders card or command. An interrupted playback should remain pending. Let one retry finish. Confirm a second speaker stays quiet. Repeat with an explicit Apple Reminders request and cancel the card.

For a trip, supply an appointment time and destination and say you need to drive. Expect a question about origin if missing. Give a public landmark, verify the MapKit estimate and check arrival margin and preparation time independently. Compare a remote meeting, a walk, a changed event, a route-only request and an ambiguous place. A travel question by itself cannot schedule speech. Test cancellation by asking Postie to cancel the specific reminder and checking the queue. An unspecified time for a non-calendar errand should yield a question.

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
