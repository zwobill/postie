# Postie for iPhone

Stand your iPhone sideways and connect to Home. Postie watches for a person arriving, looking back or preparing to speak. The eyes follow the largest face. A direct question takes priority over a spontaneous offer.

![Postie smiling in landscape desk mode](Preview/Desk.png)

[Watch the two layouts side by side](Preview/Postie.mp4) · [Portrait screenshot](Preview/Portrait.png)

## Ask for a face

Connect the updated Mac or iPhone app to the updated Home. Try “Postie, wink at me without saying a word,” followed by “Make a different silly face.” For a spoken reply, try “We won the science fair! Celebrate with me.”

![Six expressions composed by Gemini and drawn with the app’s SwiftUI renderer](Preview/Expressions.png)

The model combines left and right eyes, brows, mouth, an accent and head tilt during the normal reply. The [face view](Postie/Face.swift) animates those parts locally. A gesture can answer a direct question silently. An ignored conversation and a decision to wait produce no new pose. Preview still cycles through the six built-in moods.

## Set up Google Cloud on the Mac

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install). Use a project with Gemini platform access and billing enabled. If Application Default Credentials (ADC) are already set up, keep them. For a new local setup, choose your project in gcloud and run these commands.

```sh
gcloud auth application-default login
gcloud auth application-default set-quota-project "$(gcloud config get-value project)"
```

Postie uses the project resolved by Google Auth or, when launched from Finder without a shell project, the ADC quota project. It sends requests to Google's global endpoint. The [bridge](../Home/server.py) declares its Python dependencies for uv. The Mac app finds uv under `~/.local/bin`, `/opt/homebrew/bin` or `/usr/local/bin`.

[Gemini 4 Hydrogen](https://docs.cloud.google.com/gemini/platform/models/gemini/4-hydrogen) processes a snapshot, the current message and recent conversation. [Gemini 3.8 Flash TTS](https://docs.cloud.google.com/gemini/platform/models/text-to-speech) reads the reply in the [Sulafat AI voice](Preview/Sulafat.wav). If sound is muted or the reply is empty, Postie skips the speech request. Preview uses Apple speech. If live speech generation fails, the app labels local playback **Apple fallback**. Check the Mac status text or the iPhone speaking caption to tell which voice played.

## Try it on the Mac

The **PostieMac** scheme uses the Mac camera, microphone and speakers. It shares the iPhone face, vision, audio and event transport. [Home](../Home/core.py) manages the conversation and tasks. Build with Xcode for macOS 14 or later. The first Mac build runs [build.sh](Audio/build.sh) to compile WebRTC audio processing 1.3 and Abseil for the local architecture. It needs internet and uv. The download and build stay in the ignored iOS cache. Subsequent builds reuse the static library. Complete the Google Cloud setup above. The app joins Home on port 8765 or starts a private loopback copy if none is running. To use the same Home with an iPhone or Pi, start the LAN launcher first and enter its code in the Mac app.

Allow Camera, Microphone and Speech Recognition when prompted. Try **“Hey Postie, what’s next?”** or say **“Postie”**, wait for **Listening…**, then ask. You can also click the mic or type. After a voice reply or proactive offer, finish a follow-up within 12 seconds without repeating the name. After that, use the name again. Say “stop” to cancel immediately, even during playback. The mic stays available. Calendar alerts, spoken reminders, arrivals and [household updates](../docs/home-events.md) need no wake phrase.

The green **Mic on** indicator requires actual incoming samples. The level bars show input after echo cancellation. Postie automatically retries stalled input. **Stop** cancels a turn while the microphone keeps listening. WebRTC uses the scheduled Gemini voice as a reference to suppress speaker pickup on Mac. If two replies in a row would be interrupted by speech, address her by name or wait a moment for the second reply to end. This limits feedback loops. Apple speech fallback has only the text and timing checks.

The green waveform button controls the microphone. The speaker button mutes speech and suppresses automatic offers. Turning off the camera ends the visit and leaves voice input available. Closing the window quits Postie and stops the bridge it started. The Mac recognizes speech on device. The [wake check](../Home/README.md#attention-and-speech) uses that transcript and leaves local room recording unchanged. Misrecognition or an open follow-up window can still let background speech through. Gemini receives accepted transcripts, recent dialogue and an optional snapshot.

While idle, facing someone and unmuted, the app sends an attention sample about every 15 seconds so Home can consider [new household updates](../docs/home-events.md). This works without Calendar permission. Samples omit the camera image. Arrival, attention changes and questions can still send a snapshot.

### Returning to your desk

On a first visit of the day or after a few hours away, expect a brief hello when you look available. A short break, camera flicker or reopening the app should not earn another greeting. A glance can still bring up a fresh, time-sensitive update. See [how Home remembers visits](../Home/README.md#greetings-at-the-desk).

### If a request times out

A camera check can miss a reply from Gemini while Home is reachable. Postie keeps listening and leaves the previous expression and caption alone. A direct request shows a timeout inline. If the status says **Postie Home is offline**, check that Home is running on the configured Mac. The hint clears on the next successful exchange. Check [usage](../Home/README.md#token-usage) for incomplete requests.

## Local room recordings on Mac

Set this per Mac user when preparing a local voice dataset. Quit the app and run `defaults write com.zwobill.Postie.Mac recordRoomAudio -bool true`, then launch Postie. It stays enabled on future launches. To disable archiving on the next launch use the same command with `false`. Other installations start with recording off.

When enabled, during a live Mac session the mic also records everyone within range, room noise, silence and overlapping speech. Tell people in the room. Click the red **Recording locally** indicator to open `~/Library/Application Support/Postie/Recordings/`. Turning the mic off or quitting stops capture. Muting the speaker or hiding the camera leaves it running. This recorder runs in the Mac app only.

Each roughly five-minute folder contains `room.flac` with two synchronized 16-bit channels. The first is the microphone input and the second is the recognition input after WebRTC processing when available. Both contain a mix of voices. The [recorder](Mac/RoomRecording.swift) writes start times, sample rate, gaps, state changes and scheduled speaker references in `timeline.jsonl`. A `speaker-*.wav` is the scheduled clip. It can include words that never played if interrupted. The files stay on this Mac outside the checkout. No dataset upload or automatic training runs.

Capture pauses below 5 GiB of free space and retries automatically. Old recordings stay until you remove them. Check disk use regularly. If the indicator shows a recording error, conversation can still work. The [verification guide](../.agents/skills/verify-postie/features/phone.md#attention-and-room-audio) explains how to inspect the data.

## Manage your day

| Try saying | What happens |
| --- | --- |
| “Can you check my email?” | Postie asks which service or account. Say “Gmail” for guidance or a read if the tool and account are configured. |
| “Check the Work inbox in Apple Mail.” | The Mac asks Hermes to use the requested integration. If it is unavailable Postie explains what to connect. |
| “What’s next on my schedule?” | Choose **Use Apple Calendar** to allow access to the device schedule. Postie retries the question and can flag a timed event within ten minutes while you’re present. |
| “Remind me to call the vet in fifteen minutes.” | Home confirms when Postie will speak. Leave the app open with sound on. |
| “I need to drive to my appointment tomorrow. Remind me when to leave.” | Postie uses the schedule and asks for missing details. Give a starting address. Home checks the route and tells you when to leave. |
| “Save a task to Apple Reminders for tomorrow at ten.” | Name the task. Review it and choose **Save to Reminders** for an OS alarm. **Cancel** discards the proposal. |
| “Book a haircut tomorrow.” | If a booking integration is missing, expect an actionable alternative such as a call reminder. |

[Service requests](../Home/README.md#service-requests) use the original words and up to eight delivered lines. Set up Hermes on the Mac with its Codex login. Explicitly configured reads can run when requested. Google ADC covers Gemini inference. Each integration needs its own account authorization. The local calendar can supply up to twelve upcoming timed events and locations through the end of tomorrow. [Spoken reminders](../Home/README.md#spoken-reminders) survive Home restarts. Keep the Mac awake and the Mac app open or an iPhone in the foreground. Revoke device access in system settings.

## Try it on an iPhone

1. Open [Postie.xcodeproj](Postie.xcodeproj) in Xcode. The project targets iOS 17 or later and includes the Postie scheme. No external Swift packages are needed.
2. Plug in your iPhone. Choose your iPhone as the run destination. Under the **Postie** app target, open **Signing & Capabilities** and select your development team. If Xcode reports that the bundle ID is taken, give the app a unique identifier. Follow any device prompts for trust and Developer Mode.
3. Press **⌘R**. The app starts in **Preview** with camera and microphone off. Tap the face to cycle through six expressions, or tap the keyboard and try **Show me hearts**. These are preset face and voice samples. Preview has no conversation engine.
4. [Connect to Home](#connect-the-live-assistant) before asking questions. Allow microphone and speech recognition access and ask “Postie, what can you help me plan today?” Pause briefly or tap the center button to finish. Apple voice input is set to US English. Apple speech recognition may use the network. The keyboard also works for quiet testing.
5. Tap the camera button and allow access. The green button means the camera is active. With sound enabled, leave the frame for ten seconds and come back. Home can offer help if you seem receptive. Try turning away while Postie is talking. Loss of the visible face cancels the current interaction.
6. Turn off portrait orientation lock and rotate the phone sideways. The controls disappear after four seconds. Tap to bring them back. Tap the face during a reply to interrupt it. With sound muted, manual questions still get captions. In live mode use **Settings → Keep microphone on** to control hands-free input.

Use the app in the foreground. The screen stays awake while the camera is active. Backgrounding ends the visit and switches off capture. Live mode restores active sensors on return. A photo can trigger an attention decision. Poor light or sustained face loss can interrupt a reply.

## Connect the live assistant

Use the same trusted Wi-Fi network for the Mac and phone. The Mac runs an HTTP bridge on TCP port 8765 and uses the Google Cloud credentials set up above. Quit the Mac app before starting the LAN launcher.

1. Double-click [Start Postie Home.command](../Home/Start%20Postie%20Home.command) on the Mac and keep the terminal open. Alternatively, from the repository root run `bash "Home/Start Postie Home.command"`. Allow incoming connections if macOS prompts you.
2. On the phone tap **Preview** or the sliders. Enter the displayed Mac name ending in `.local` and the eight-character pairing code. Enter just the name, without the port or protocol. Tap **Connect to Home** and allow local network access. The badge changes to **Home**. On a physical iPhone the camera and microphone start automatically once you grant access. If name resolution fails, use the Mac’s local IPv4 address.
3. Try “What do you see?” while holding a note in view. Ask a follow-up without repeating the item. Then leave before a reply comes back. A later visitor should hear nothing from that turn.
4. Stop the Mac bridge with **Control-C**. A new launch generates a new code. Disconnect in Settings to restore Preview. The app never silently substitutes built-in replies on a failed live turn.

The pairing code travels over plain HTTP on the local network. Keep the bridge off public networks. The phone sends observations, questions, playback receipts and device results. Home supplies up to eight delivered lines to Hydrogen along with the current input and an optional recent JPEG. Only the reply and delivery style go to speech synthesis. Speech playback runs on the phone. Credentials remain on the Mac. The app can use the [daily skills](#manage-your-day) above. Motor control, persistent dialogue and iPhone background listening remain separate.

## Simulator and development

For a simulator on the same Mac run this command from the repository root instead of the LAN launcher. Leave the pairing code empty and use `127.0.0.1`. Stop one launcher before starting the other.

```sh
uv run --no-project --script Home/server.py
```

Use the keyboard in the simulator. The [verification recipe](../.agents/skills/verify-postie/features/phone.md) includes tests for simulated visits, live Home replies and optional vision input. The [portrait view](Preview/Portrait.png) shows the camera, microphone and keyboard controls.

The SwiftUI app uses [Face.swift](Postie/Face.swift) for rendering, [Sensors.swift](Postie/Sensors.swift) for capture, [HomeClient.swift](Postie/HomeClient.swift) for transport, [Companion.swift](Postie/Companion.swift) for the UI and media lifecycle and [EventKitPort.swift](Postie/EventKitPort.swift) for device I/O. The Mac hosts [one Home backend](../Home/README.md). For changes to targets or source membership, update [project.yml](project.yml) and run `cd iOS && xcodegen generate` from the repository root. Keep the generated project in Git. XcodeGen is optional for running the app.
