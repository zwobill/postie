# Postie for iPhone

Stand your iPhone sideways, turn on its camera and look at Postie. The eyes follow the largest face. Stay in view for about a second and Postie gets one opportunity to speak first. In Preview it always says hello. With Postie Home the assistant looks at one picture and can decide to wait quietly.

![Postie smiling in landscape desk mode](Preview/Desk.png)

[Watch the two layouts side by side](Preview/Postie.mp4) · [Portrait screenshot](Preview/Portrait.png)

## Set up Google Cloud on the Mac

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install). Use a project with Gemini platform access and billing enabled. If Application Default Credentials (ADC) are already set up, keep them. For a new local setup, choose your project in gcloud and run these commands.

```sh
gcloud auth application-default login
gcloud auth application-default set-quota-project "$(gcloud config get-value project)"
```

Postie uses the project resolved by Google Auth or, when launched from Finder without a shell project, the ADC quota project. It sends requests to Google's global endpoint. The [bridge](../Home/phone_bridge.py) declares its Python dependencies for uv. The Mac app finds uv under `~/.local/bin`, `/opt/homebrew/bin` or `/usr/local/bin`.

[Gemini 4 Hydrogen](https://docs.cloud.google.com/gemini/platform/models/gemini/4-hydrogen) processes a snapshot, the current message and recent conversation. [Gemini 3.8 Flash TTS](https://docs.cloud.google.com/gemini/platform/models/text-to-speech) reads the reply in the [Sulafat AI voice](Preview/Sulafat.wav). If sound is muted or the reply is empty, Postie skips the speech request. Preview uses Apple speech. If live speech generation fails, the app labels local playback **Apple fallback**. Check the Mac status text or the iPhone speaking caption to tell which voice played.

## Try it on the Mac

The **PostieMac** scheme uses the Mac camera, microphone and speakers. It shares the iPhone face, vision, visit tracking and conversation code. Build with Xcode for macOS 14 or later. Complete the Google Cloud setup above. The app starts its own loopback bridge on port 8765 or uses an already running loopback bridge. Close the physical phone LAN launcher first.

Allow Camera, Microphone and Speech Recognition when prompted. Look at the camera for about a second. The Mac requests an opening question for a visible person and listens after each spoken reply. The microphone waits up to ten seconds for speech. You can click the center button to talk again. Step away for ten seconds and return to trigger another greeting.

The waveform button toggles automatic listening. The speaker button mutes speech and suppresses greetings. The camera button ends the visit and stops capture. Closing the window quits Postie and stops the bridge it started. In live conversation, Google receives a snapshot and the transcribed words.

## Try it on an iPhone

1. Open [Postie.xcodeproj](Postie.xcodeproj) in Xcode. The project targets iOS 17 or later and includes the Postie scheme. No external Swift packages are needed.
2. Plug in your iPhone. Choose your iPhone as the run destination. Under the **Postie** app target, open **Signing & Capabilities** and select your development team. If Xcode reports that the bundle ID is taken, give the app a unique identifier. Follow any device prompts for trust and Developer Mode.
3. Press **⌘R**. The app starts in **Preview** with camera and microphone off. Tap the face to cycle through six expressions, or tap the keyboard and try **Show me hearts**. The built-in replies work without the Mac.
4. Tap the microphone, allow microphone and speech recognition access and say “Surprise me.” Pause briefly or tap the center button to finish. Apple voice input is set to US English. Apple speech recognition may use the network. The keyboard also works for quiet testing.
5. Tap the camera button and allow access. The green button means the camera is active. With sound enabled, leave the frame for ten seconds and come back. Expect one greeting. Try turning away while Postie is talking. Loss of the visible face cancels the current interaction.
6. Turn off portrait orientation lock and rotate the phone sideways. The controls disappear after four seconds. Tap to bring them back. Tap the face during a reply to interrupt it. With sound muted, manual questions still get captions. In **Settings** you can also enable **Listen after a question** for a hands-free reply to a spoken question.

Use the app in the foreground. The screen stays awake while the camera is active. Backgrounding ends the visit and switches off capture. Turn the camera back on after returning. A picture can trigger detection. A person moving out of frame, poor light or a brief detection miss can also interrupt an exchange.

## Connect the live assistant

Use the same trusted Wi-Fi network for the Mac and phone. The Mac runs an HTTP bridge on TCP port 8765 and uses the Google Cloud credentials set up above. Quit the Mac app before starting the LAN launcher.

1. Double-click [Start Postie Home.command](../Home/Start%20Postie%20Home.command) on the Mac and keep the terminal open. Alternatively, from the repository root run `bash "Home/Start Postie Home.command"`. Allow incoming connections if macOS prompts you.
2. On the phone tap **Preview** or the sliders. Enter the displayed Mac name ending in `.local` and the eight-character pairing code. Enter just the name, without the port or protocol. Tap **Connect to Home** and allow local network access. The badge changes to **Home**. If name resolution fails, use the Mac’s local IPv4 address.
3. Try “What do you see?” while holding a note in view. Ask a follow-up without repeating the item. Then leave before a reply comes back. A later visitor should hear nothing from that turn.
4. Stop the Mac bridge with **Control-C**. A new launch generates a new code. Disconnect in Settings to restore Preview. The app never silently substitutes built-in replies on a failed live turn.

The pairing code travels over plain HTTP on the local network. Keep the bridge off public networks. The phone sends a transcript, up to eight recent dialogue lines and one recent JPEG if available. The bridge sends these to Hydrogen. Only the reply and delivery style go to speech synthesis. Speech playback runs on the phone. Credentials remain on the Mac. This first interaction has no household actions, motor control, persistent memory or background listening.

## Simulator and development

For a simulator on the same Mac run this command from the repository root instead of the LAN launcher. Leave the pairing code empty and use `127.0.0.1`. Stop one launcher before starting the other.

```sh
uv run --no-project --script Home/phone_bridge.py
```

Use the keyboard in the simulator. The [verification recipe](../.agents/skills/verify-postie/features/phone.md) includes tests for simulated visits, live Home replies and optional vision input. The [portrait view](Preview/Portrait.png) shows the camera, microphone and keyboard controls.

The SwiftUI app uses [Face.swift](Postie/Face.swift) for rendering, [Sensors.swift](Postie/Sensors.swift) for Apple Vision and speech input, [Conversation.swift](Postie/Conversation.swift) for visit timing and HTTP, and [Companion.swift](Postie/Companion.swift) for the interaction. The Mac endpoint is [phone_bridge.py](../Home/phone_bridge.py). For changes to targets or source membership, update [project.yml](project.yml) and run `cd iOS && xcodegen generate` from the repository root. Keep the generated project in Git. XcodeGen is optional for running the app.
