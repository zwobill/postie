# Postie for iPhone

Stand your iPhone sideways, turn on its camera and look at Postie. The eyes follow the largest face. Stay in view for about a second and Postie gets one opportunity to speak first. In Preview it always says hello. With Postie Home the assistant looks at one picture and can decide to wait quietly.

![Postie smiling in landscape desk mode](Preview/Desk.png)

[Watch the two layouts side by side](Preview/Postie.mp4) · [Portrait screenshot](Preview/Portrait.png)

## Try it on the Mac

The **PostieMac** scheme uses the Mac camera, microphone and speakers. It shares the iPhone face, vision, visit tracking and conversation code. Build with Xcode for macOS 14 or later. Use the [Hermes setup](../Home/README.md) on this Mac. The app starts its own loopback bridge on port 8765 or uses an already running loopback bridge. Close the physical phone LAN launcher first.

Allow Camera, Microphone and Speech Recognition when prompted. Look at the camera for about a second. The Mac requests an opening question for a visible person and listens after each spoken reply. The microphone waits up to ten seconds for speech. You can click the center button to talk again. Step away for ten seconds and return to trigger another greeting.

The waveform button toggles automatic listening. The speaker button mutes speech and suppresses greetings. The camera button ends the visit and stops capture. Closing the window quits Postie and stops the bridge it started. During live conversation, Hermes receives a snapshot and the transcribed words.

## Try it on an iPhone

1. Open [Postie.xcodeproj](Postie.xcodeproj) in Xcode. The project targets iOS 17 or later and includes the Postie scheme. No external Swift packages are needed.
2. Plug in your iPhone. Choose your iPhone as the run destination. Under the **Postie** app target, open **Signing & Capabilities** and select your development team. If Xcode reports that the bundle ID is taken, give the app a unique identifier. Follow any device prompts for trust and Developer Mode.
3. Press **⌘R**. The app starts in **Preview** with camera and microphone off. Tap the face to cycle through six expressions, or tap the keyboard and try **Show me hearts**. The built-in replies work without the Mac.
4. Tap the microphone, allow microphone and speech recognition access and say “Surprise me.” Pause briefly or tap the center button to finish. Voice input and the speaking voice are set to US English. Apple speech recognition may use the network. The keyboard also works for quiet testing.
5. Tap the camera button and allow access. The green button means the camera is active. With sound enabled, leave the frame for ten seconds and come back. Expect one greeting. Try turning away while Postie is talking. Loss of the visible face cancels the current interaction.
6. Turn off portrait orientation lock and rotate the phone sideways. The controls disappear after four seconds. Tap to bring them back. Tap the face during a reply to interrupt it. With sound muted, manual questions still get captions. In **Settings** you can also enable **Listen after a question** for a hands-free reply to a spoken question.

Use the app in the foreground. The screen stays awake while the camera is active. Backgrounding ends the visit and switches off capture. Turn the camera back on after returning. A picture can trigger detection. A person moving out of frame, poor light or a brief detection miss can also interrupt an exchange.

## Connect the live assistant

Use the same trusted Wi-Fi network for the Mac and phone. The Mac runs a small HTTP bridge on TCP port 8765, using the existing Hermes installation and its OpenAI Codex login. See [Home setup](../Home/README.md) for model selection. The tested installation used Hermes 0.20.4 with a vision-capable model. If the Hermes interpreter is elsewhere, set `HERMES_PYTHON` to its Python executable.

1. Double-click [Start Postie Home.command](../Home/Start%20Postie%20Home.command) on the Mac and keep the terminal open. Alternatively, from the repository root run `bash "Home/Start Postie Home.command"`. Allow incoming connections if macOS prompts you.
2. On the phone tap **Preview** or the sliders. Enter the displayed Mac name ending in `.local` and the eight-character pairing code. Enter just the name, without the port or protocol. Tap **Connect to Home** and allow local network access. The badge changes to **Home**. If name resolution fails, use the Mac’s local IPv4 address.
3. Try “What do you see?” while holding a note in view. Ask a follow-up without repeating the item. Then leave before a reply comes back. A later visitor should hear nothing from that turn.
4. Stop the Mac bridge with **Control-C**. A new launch generates a new code. Disconnect in Settings to restore Preview. The app never silently substitutes built-in replies on a failed live turn.

The pairing code travels over plain HTTP on the local network. Keep the bridge off public networks. The phone sends a transcript, up to eight recent dialogue lines and one recent JPEG if available. The bridge passes these to Hermes and the hosted model. Speech playback runs on the phone. Credentials remain on the Mac. This first interaction has no household actions, motor control, persistent memory or background listening.

## Simulator and development

For a simulator on the same Mac run this command from the repository root instead of the LAN launcher. Leave the pairing code empty and use `127.0.0.1`. Stop one launcher before starting the other.

```sh
"$HOME/.hermes/hermes-agent/venv/bin/python" Home/phone_bridge.py
```

Use the keyboard in the simulator. The [verification recipe](../.agents/skills/verify-postie/features/phone.md) includes tests for simulated visits, live Home replies and optional vision input. The [portrait view](Preview/Portrait.png) shows the camera, microphone and keyboard controls.

The SwiftUI app uses [Face.swift](Postie/Face.swift) for rendering, [Sensors.swift](Postie/Sensors.swift) for Apple Vision and speech input, [Conversation.swift](Postie/Conversation.swift) for visit timing and HTTP, and [Companion.swift](Postie/Companion.swift) for the interaction. The Mac endpoint is [phone_bridge.py](../Home/phone_bridge.py). For changes to targets or source membership, update [project.yml](project.yml) and run `cd iOS && xcodegen generate` from the repository root. Keep the generated project in Git. XcodeGen is optional for running the app.
