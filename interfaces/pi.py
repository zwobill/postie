"""Pi text display and optional USB camera. Run with python3 -m interfaces.pi."""

import argparse
import base64
import json
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen


class Terminal:
    def __init__(self, host, code):
        self.url = f"http://{host}:8765/events"
        self.code = code
        self.session = uuid.uuid4().hex
        self.visit = 1
        self.seq = 0
        self.receipt = ""

    def event(self, kind, **fields):
        if kind == "lost":
            self.visit += 1
            self.receipt = ""
        self.seq += 1
        return dict(
            session=self.session,
            visit=self.visit,
            seq=self.seq,
            receipt=self.receipt,
            kind=kind,
            **fields,
        )

    def post(self, event):
        request = Request(
            self.url,
            data=json.dumps(event).encode(),
            headers={"X-Postie-Code": self.code, "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=35) as response:
            output = json.load(response)
        if any(output.get(k) != event[k] for k in ("session", "visit", "seq")):
            raise ValueError("Mismatched Home response")
        return output

    def display(self, output, *, pool=None):
        if output["visit"] != self.visit or output["seq"] != self.seq:
            return
        reply = output.get("reply")
        if reply and reply["speech"]:
            print(reply["speech"], flush=True)
            self.receipt = reply["delivery"]
            receipt = self.event("delivered")
            if pool is None:
                self.post(receipt)
            else:
                pool.submit(self.post, receipt)


def camera_events(terminal, frames, clock=time.monotonic):
    """One outstanding observation. A newer visit immediately invalidates its display."""
    start = empty = last = pending = None
    visible = False
    with ThreadPoolExecutor(max_workers=2) as pool:
        try:
            for face, jpeg in frames:
                now = clock()
                stalled = last is not None and now - last > 1.5
                last = now
                if stalled:
                    start = empty = None
                if not face:
                    start = None
                    if empty is None:
                        empty = now
                if visible and (stalled or (not face and now - empty >= 0.8)):
                    visible = False
                    if pending:
                        pending.cancel()
                        pending = None
                    pool.submit(terminal.post, terminal.event("lost"))
                if face:
                    if start is None:
                        start = now
                        absence = 0 if empty is None else now - empty
                    empty = None
                    if not visible and now - start >= 1:
                        visible = True
                        event = terminal.event(
                            "observation",
                            signal="appeared",
                            image=base64.b64encode(jpeg()).decode(),
                            absence=absence,
                            facing=True,
                        )
                        pending = pool.submit(terminal.post, event)
                if pending and pending.done():
                    result = pending.result()
                    pending = None
                    if face and visible:
                        terminal.display(result, pool=pool)
        finally:
            terminal.post(terminal.event("lost"))


def usb_frames(device):
    import cv2

    from Hardware.Controls.Stationary.postie import classifier, open_camera, sees_face

    detector = classifier(cv2)
    camera = open_camera(cv2, device)
    try:
        while True:
            ok, frame = camera.read()
            if not ok:
                raise RuntimeError("Camera stopped")
            yield (
                sees_face(cv2, detector, frame),
                lambda frame=frame: cv2.imencode(".jpg", frame)[1].tobytes(),
            )
            time.sleep(0.2)
    finally:
        camera.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--camera", action="store_true")
    parser.add_argument("--device")
    args = parser.parse_args()
    terminal = Terminal(args.host, os.environ.get("POSTIE_CODE", ""))
    if args.camera:
        camera_events(terminal, usb_frames(args.device))
    else:
        try:
            for line in sys.stdin:
                if line.strip():
                    terminal.display(
                        terminal.post(terminal.event("question", text=line.strip()))
                    )
        finally:
            terminal.post(terminal.event("lost"))


if __name__ == "__main__":
    main()
