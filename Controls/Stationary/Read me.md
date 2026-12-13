# Postie 44B.15 · First hello

Can Postie notice you, greet you once, and stay quiet while you work? Test that before fitting wheels. The Pi handles detection. Your Mac speaks through its current audio output.

## Set up the desk

1. With power off, support the body on a stable base away from the desk edge. A book or a small stand works if the shell is unfinished. Loop a soft tie around the **camera housing or clip** and the stand. Keep the lens clear and leave the USB cable slack. Aim slightly up at your face from about an arm’s length.
2. Put the Pi on a dry, nonconductive surface with ventilation. Plug the webcam into one of its four USB-A sockets. Leave the motors and all other accessories disconnected. Use a reliable 5 V, 2.5 A Micro-USB supply.
3. If the card already boots Raspberry Pi OS, keep it. Connect the Pi to the same home network as your Mac over Ethernet or 2.4 GHz Wi-Fi. Enable SSH in Raspberry Pi OS via `sudo raspi-config` → Interface Options → SSH. Find the Pi’s user with `whoami` and its IP address with `hostname -I` if needed.
4. **Only for an empty or backed-up card**, use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) on the Mac. Writing an image erases the selected card. Select Raspberry Pi 3 and Raspberry Pi OS Lite. Set the hostname to `postie`, choose a username and a password or SSH key, configure Wi-Fi if needed and enable SSH under Remote Access. Write, eject, insert the card in the unpowered Pi and boot. Give it a few minutes.

## Run from the Mac

Keep the files together. Double-click **Start Postie.command** in Finder. Alternatively, open Terminal, type `bash ` with a trailing space, drag that file into Terminal and press Return.

- Enter the Pi login, such as `alex@postie.local` or `alex@192.168.1.45`, using your own username and host. Pressing Return with no entry selects `postie@postie.local`. Verify the Pi host on the first SSH connection. Type any password only in Terminal. Password characters stay invisible.
- If prompted, approve installation of `python3-opencv` and `opencv-data` on the Pi. This needs internet access and may take a few minutes. Review the package list and confirm. The launcher runs the demo over SSH for this session only.
- Wait for **USB video working** and **Ready**. Set the Mac volume so you can hear a greeting. To stop, press **Control-C** in the terminal. There is also a ten-minute limit on a working stream. To shut down the Pi afterward, run `sudo poweroff` on the Pi and let it finish before disconnecting power.

## Pass the first test

| Try this | Expected behavior |
|---|---|
| Leave the view empty for 15 seconds. | Silence. |
| Face the camera for two seconds with light on your face. | You hear one hello from the Mac. |
| Remain seated for 30 seconds. Glance away briefly and look back. | No repeat. |
| Leave until Terminal says **Ready again** after ten seconds without a detected face. Return and face the lens. | You hear a second greeting. |

The useful result is **two greetings across two visits**. Try again in normal room light. Decide whether the timing feels friendly before working on motion.

## If something stalls

- **Cannot connect** — confirm SSH, username and network. Try the Pi’s IP address in place of its hostname. Both machines need to be able to reach each other on the local network.
- **No USB video device** — check the webcam on the Pi with `lsusb` and `ls -l /dev/video*`. Use a Linux-compatible UVC webcam. Close other camera apps. Check `groups` for video access. The program searches only USB video nodes. If there are several cameras, unplug extra ones or specify a node from the launcher's folder with `bash "Start Postie.command" alex@postie.local /dev/video2`.
- **Video stops or Pi reboots** — check power and the cable. Test the Pi with only the webcam connected. Inspect `vcgencmd get_throttled` on the Pi for power or thermal flags.
- **Ready but no greeting** — move closer, look straight at the lens, increase front lighting, or adjust the angle. Remove photos of faces from view if they cause false triggers. The program deliberately has no video preview.
- **Greeting text but no sound** — verify the Mac audio output, then test `say "Hello from Postie"` in a Mac terminal. Running `postie.py` directly on the Pi prints events without Mac speech.

## What this test covers

The Pi processes camera frames in memory using OpenCV’s pretrained frontal-face detector. The demo saves no images, opens no microphone and sends only text output over SSH. It does not identify people, sense eye contact or conduct a conversation. A photo can trigger it. Several people count as one visit. A prolonged head turn can look like leaving. Use with willing participants.

The incoming Camera Module 3 will need a Pi camera input such as Picamera2. The visit logic can stay the same. Keep wheel tests separate until you have verified the motor driver, encoder wiring and power under load.

[Pi setup and power](https://www.raspberrypi.com/documentation/computers/getting-started.html) · [SSH instructions](https://www.raspberrypi.com/documentation/computers/remote-access.html) · [OpenCV face detection](https://docs.opencv.org/4.x/db/d28/tutorial_cascade_classifier.html) · [Debian detector files](https://packages.debian.org/trixie/all/opencv-data/filelist)
