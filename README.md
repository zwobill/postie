# Postie

Postie is a personal assistant that can see you, speak first and help manage your day. The Mac and iPhone apps listen during replies so you can interrupt. The current prototype uses Gemini for conversation and speech, and Hermes for service guidance and configured reads.

Say **“Postie”** or **“Hey Postie”** to start, or tap to talk. While **Listening…** appears you can follow up without the name. Say **“stop”** at any time. Reminders, meeting alerts and [household updates](docs/home-events.md) can speak first.

[**Run on Mac**](iOS/README.md#try-it-on-the-mac) · [**Try on iPhone**](iOS/README.md#try-it-on-an-iphone) · [Watch the preview](iOS/Preview/Postie.mp4) · [Explore the hardware kit](Hardware/README.md)

![Postie in landscape desk mode](iOS/Preview/Desk.png)

Start in Preview to try the expressions. For live conversation, follow the [Google Cloud setup](iOS/README.md#set-up-google-cloud-on-the-mac) on the Mac. Both apps work independently of the Raspberry Pi and printed parts. See [Manage your day](iOS/README.md#manage-your-day) for what Postie can do with your accounts today.

## Workspace map

Open the folder containing this file as the project root. Run development commands here unless a guide names another directory.

| I want to… | Start here |
| --- | --- |
| Work on the face, camera, microphone or playback | [iOS/](iOS/README.md) contains the [shared app](iOS/Postie/), [Mac client](iOS/Mac/), [audio processing](iOS/Audio/) and [Xcode project](iOS/Postie.xcodeproj). |
| Change how Postie talks, initiates, remembers a turn or handles a task | Start in [Home/core.py](Home/core.py). The [Home guide](Home/README.md) explains how the Apple apps and Pi share one backend. |
| Connect the robot to Home | [interfaces/pi.py](interfaces/pi.py) sends typed input or USB camera events and displays replies. Follow [the connection guide](Home/README.md#connect-the-pi). |
| Add an event source or a skill | [Connect a household source](docs/home-events.md) to Home and use an installed Hermes procedure or configured tool. |
| Inspect the dataset or benchmark the actual bot | [30 labeled Home episodes](benchmarks/datasets/home-v1/episodes.json) · [Run and interpret them](benchmarks/datasets/README.md) · [Before and after](benchmarks/evidence/home-v1.md) |
| Evaluate a design | [Benchmarks](benchmarks/README.md) contains the reference implementations, corpora, scores and comparison commands. Start with `python3 benchmarks/run.py list`. |
| Understand a feature or decision | [docs/](docs/feature-map.md) maps each feature to its implementation, [architecture](docs/system-design.md), [acceptance cases](docs/acceptance.md) and open questions. |
| Build or inspect the Pi robot | [Hardware/](Hardware/README.md) contains the complete 44B.15 kit, including [controls](Hardware/Controls/), [CAD](Hardware/CAD/), [print plates](Hardware/Plates/), [shopping lists](Hardware/BOM/) and [design sources](Hardware/Source/README.md). |
| Change how coding agents work | [AGENTS.md](AGENTS.md) sets the project goals and responsibilities. Edit development skills in [.agents/skills/](.agents/skills/). Start with the [verification map](.agents/skills/verify-postie/features/README.md) to test a change. |

The development skills guide contributors. Postie consults the installed Hermes skills at runtime. The [benchmark procedures](benchmarks/topics/) are isolated examples. The apps never load them.

## Raspberry Pi robot kit

[**Download 44B.15**](https://github.com/zwobill/postie/releases/download/v44B.15/Postie-44B.15-kit.zip) · [Replay the original kit greeting](Hardware/Controls/Stationary/Read%20me.md) · [Assembly and bench instructions](Hardware/README.md#build-the-prototype) · [Release notes](https://github.com/zwobill/postie/releases/tag/v44B.15)

<p align="center">
  <img src="Hardware/Preview/01%20-%20Travel.png" width="540" alt="Render of Postie with a camera eye, a smile made of speaker holes, red mittens and a paper birthday card">
</p>

The kit is a design snapshot. Physical fit, power under load and stopping still need bench tests. Read the [supervised test instructions](Hardware/README.md#build-the-prototype) before powering the wheels.

Keep the files together. The instructions inside the kit use paths relative to `Hardware/`. Its release README, hidden metadata and checksum manifest belong to the original [v44B.15 release](https://github.com/zwobill/postie/tree/v44B.15). Active CI lives in [.github/workflows/](.github/workflows/).

## Project and credits

Postie is a personal project by [@zwobill](https://github.com/zwobill). No project-wide reuse license has been selected. The assembly viewer includes [three.js under the MIT license](Hardware/Source/Three-LICENSE.txt). The Blender scene includes Roboto Bold, copyright 2011 Google, under the [Apache License 2.0](Hardware/Source/Fonts/Apache-2.0.txt).
