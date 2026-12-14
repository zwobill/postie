#!/usr/bin/env python3
"""Postie 44B.15 | stationary USB webcam trial. Only text events leave this process."""
from pathlib import Path
import argparse
import sys
import time

HELLO = ("Hello! It's nice to see you.", "Oh, hi again!", "Hey, welcome back!")
HOLD = 1.0
ABSENT = 10.0
MAX_GAP = 2.0
FRAME_PERIOD = 0.2
SESSION = 600


class Visit:
    """Treat everyone in the frame as one visit. Missed frames are not departures."""

    def __init__(self):
        self.active = False
        self.start = self.last = self.empty = None
        self.hits = 0
        self.count = 0

    def step(self, now, face):
        if self.last is not None and now - self.last > MAX_GAP:
            self.empty = self.start = None
            self.hits = 0
        self.last = now
        if self.active:
            if face:
                if self.empty is not None:
                    self.empty = None
                    return "Still here. No repeat greeting."
            elif self.empty is None:
                self.empty = now
                return "No face in view. Waiting 10 seconds."
            elif now - self.empty >= ABSENT:
                self.active = False
                self.empty = None
                return "Ready again. Come back into view."
        elif not face:
            if self.start is not None:
                self.start = None
                self.hits = 0
                return "Brief detection. Waiting for a steady face."
        else:
            if self.start is None:
                self.start = now
                self.hits = 1
                return "Face detected. Hold for a second."
            self.hits += 1
            if now - self.start >= HOLD and self.hits >= 3:
                self.active = True
                self.start = None
                self.hits = 0
                words = HELLO[self.count % len(HELLO)]
                self.count += 1
                return "Postie > " + words
        return None


def classifier(cv):
    name = "haarcascade_frontalface_default.xml"
    paths = [Path("/usr/share/opencv4/haarcascades") / name]
    if hasattr(cv, "data"):
        paths.append(Path(cv.data.haarcascades) / name)
    for path in paths:
        if path.is_file():
            c = cv.CascadeClassifier(str(path))
            if not c.empty():
                return c
    raise RuntimeError("Missing face detector. Install opencv-data on the Pi.")


def sees_face(cv, model, image):
    h, w = image.shape[:2]
    scale = min(1.0, 320 / max(w, h))
    if scale < 1:
        image = cv.resize(image, (round(w * scale), round(h * scale)),
                          interpolation=cv.INTER_AREA)
    gray = cv.equalizeHist(cv.cvtColor(image, cv.COLOR_BGR2GRAY))
    boxes = model.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=6,
                                   minSize=(32, 32))
    return len(boxes) > 0


def usb_devices(root=Path("/sys/class/video4linux")):
    for entry in sorted(root.glob("video*"), key=lambda p: int(p.name[5:])):
        if any(a.startswith("usb") and a[3:].isdigit() for a in entry.resolve().parts):
            yield "/dev/" + entry.name


def open_camera(cv, device):
    nodes = list(usb_devices())
    if device and device not in nodes:
        raise RuntimeError("That device is not a detected USB camera. Found " + str(nodes))
    if not nodes:
        raise RuntimeError("No USB video device. Plug the webcam into the Pi and run lsusb.")
    print("USB video nodes  " + ", ".join(nodes))
    for node in ([device] if device else nodes):
        cam = cv.VideoCapture(node, cv.CAP_V4L2)
        if cam.isOpened():
            cam.set(cv.CAP_PROP_FRAME_WIDTH, 320)
            cam.set(cv.CAP_PROP_FRAME_HEIGHT, 240)
            cam.set(cv.CAP_PROP_BUFFERSIZE, 1)
            ok, image = cam.read()
            if ok and image is not None and image.size:
                h, w = image.shape[:2]
                print(f"Camera  {node}  |  {w} × {h}  |  USB video working")
                return cam
        cam.release()
    raise RuntimeError("No readable USB camera. Close other camera apps and check video group access.")


def watch(cv, cam, model, clock=time.monotonic, pause=time.sleep):
    visits = Visit()
    start = last_status = clock()
    print("Ready. Look toward the webcam. Press Control-C to stop. Limit 10 minutes.")
    while clock() - start < SESSION:
        tick = clock()
        ok, image = cam.read()
        if not ok or image is None or not image.size:
            raise RuntimeError("Video stopped. Check the USB cable and Pi power, then restart.")
        face = sees_face(cv, model, image)
        now = clock()
        event = visits.step(now, face)
        if event:
            print(event)
            last_status = now
        elif now - last_status >= 10:
            print("Camera active  |  " + ("Face visible" if face else "No face") +
                  f"  |  Greetings {visits.count}")
            last_status = now
        pause(max(0.0, FRAME_PERIOD - (clock() - tick)))
    print(f"Test complete. Greetings {visits.count}. Camera closing.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", help="USB video node, for example /dev/video2")
    args = parser.parse_args()
    try:
        import cv2 as cv
    except ImportError:
        print("Install python3-opencv and opencv-data on the Pi.", file=sys.stderr)
        return 1
    try:
        cv.setNumThreads(2)
        model = classifier(cv)
        cam = open_camera(cv, args.device)
        try:
            watch(cv, cam, model)
        finally:
            cam.release()
    except KeyboardInterrupt:
        print("\nStopped.")
    except (RuntimeError, cv.error) as error:
        print("Postie stopped. " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
