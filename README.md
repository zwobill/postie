# Postie

Postie is a personal assistant that can see when you need help, speak first and help manage your day. The live Mac and iPhone apps keep listening during replies. Ask about your inbox or schedule, or prepare a reminder. [Try the assistant skills](iOS/README.md#manage-your-day).

[**Try the iPhone app**](iOS/README.md) · [Watch the preview](iOS/Preview/Postie.mp4) · [Open the Xcode project](iOS/Postie.xcodeproj)

![Postie in landscape desk mode](iOS/Preview/Desk.png)

Start in Preview to try the expressions. Use the [Google Cloud setup](iOS/README.md#set-up-google-cloud-on-the-mac) on your Mac for live Gemini conversation, camera-based greetings and [expressive AI speech](iOS/Preview/Sulafat.wav). The phone can run this experiment without the Pi or printed parts.

## Raspberry Pi robot kit

[**Download the 44B.15 kit**](https://github.com/zwobill/postie/releases/download/v44B.15/Postie-44B.15-kit.zip) · [Try the greeting](Controls/Stationary/Read%20me.md) · [Explore the parts](STL/) · [Release notes](https://github.com/zwobill/postie/releases/tag/v44B.15)

<p align="center">
  <img src="Preview/01%20-%20Travel.png" width="540" alt="Postie in travel configuration with a camera eye, a smile made of speaker holes, red mittens and a paper birthday card">
</p>

**44B.15 is the first public design snapshot.** The image is a render. The camera demo, encoder drive and optional projector are separate experiments. The design has passed software and model checks. Physical fit, power under load and stopping behavior still need bench tests.

## Try the Pi greeting

Start with a Raspberry Pi 3B or 3B+, a USB webcam, a bootable microSD card, a suitable power supply and a Mac on the same network. No printing is required.

1. Connect the webcam to the Pi and enable SSH in Raspberry Pi OS.
2. Follow [First hello](Controls/Stationary/Read%20me.md). Open `Start Postie.command` on the Mac. The launcher asks before installing any missing OpenCV packages on the Pi.
3. Face the camera for about a second. Stay seated, then leave the frame for ten seconds and return. Expect two greetings, one per visit. Press Control-C to finish.

The Pi processes video in memory. Only text goes to the Mac, which speaks the greeting. The detector looks for a frontal face and never tries to identify the person. A photo can trigger it. The USB demo does not operate the wheels or use the separately specified ribbon camera.

## Build the prototype

Download and extract the **whole kit**. Open `Start here.html` in a browser for assembly steps and `View assembly.html` to rotate the model, remove the back, separate the parts and trace the wiring. These pages run locally. Keep their folders together.

| Start here | What to check |
| --- | --- |
| [Shopping list](BOM/Postie%2044B.15%20BOM.xlsx) · [Amazon US comparison](BOM/Postie%2044B.15%20Amazon%20US%20BOM.xlsx) | The reference design uses a Pi 3B+, Inventor HAT Mini, two FIT0483 encoder motors and Camera Module 3 Standard. Check the prices and quantities you already have. The Amazon sheet assumes white PLA is on hand. |
| [First fit and motor stand](Postie%2044B15%20-%20First%20fit%20and%20motor%20stand.3mf) | Start here for a single PLA trial. Check the shaft, screw pockets and one motor before printing the body. |
| [11 Bambu Studio projects](Plates/) · [30 individual STLs](STL/) | The supplied profiles target a Bambu Lab P2S with a 0.4 mm nozzle and textured PEI plate. Use TPU for plate 08 and PLA for the rest. Review and slice the projects on your machine. |
| [Wiring review](Checks/Wiring.txt) · [Harness pin map](Checks/Harness.csv) | Open `Wiring.html` for the interactive checklist. The HAT and motor connectors have different pin orders. Check every lead with power disconnected. |
| [STEP and Blender models](CAD/) · [Design sources](Source/README.md) | The assembled model is 134 × 111.5 × 186 mm. The head is fixed. A paper card fits behind the front bezel. |

<p align="center">
  <img src="Preview/02%20-%20Rear.png" width="47%" alt="Rear assembly with the Pi and Inventor HAT Mini">
  <img src="Preview/07%20-%20Bench.png" width="47%" alt="Single encoder motor mounted on the test stand">
</p>

**Supervise every powered test.** Clamp the motor stand and keep wheels raised during calibration. Verify power, encoder direction and stopping before any short run on a clear, level floor. Postie has no edge sensing. Keep it off a tabletop when powered for motion. Remove the optional projector before driving. The [projector cards](Controls/SD/) are for a separate stationary slide test.

## Verify the snapshot

The [v44B.15 tag](https://github.com/zwobill/postie/tree/v44B.15) identifies the public baseline. Use that version to reproduce this design as work continues on `main`. The release has a checksum list for its downloads. From inside the extracted kit, run the following checks on macOS or Linux with Python 3.10 or newer.

```sh
shasum -a 256 -c Checks/SHA256SUMS
python3 Controls/Stationary/test_postie.py
python3 Controls/test_drive.py
```

The tests use simulated inputs. [Fit](Checks/Fit.txt), [STEP](Checks/STEP.txt) and [wiring](Checks/Wiring.txt) reports describe what the model checks cover. To report a fit issue, include the release tag, part number, filament, printer and measured dimensions.

## Project and credits

Postie is a personal project by [@zwobill](https://github.com/zwobill). No project-wide reuse license has been selected. The assembly viewer includes [three.js under the MIT license](Source/Three-LICENSE.txt). The Blender scene includes Roboto Bold, copyright 2011 Google, under the [Apache License 2.0](Source/Fonts/Apache-2.0.txt).
