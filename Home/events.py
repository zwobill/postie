"""Device observations and receipts accepted at the Home boundary."""

import base64
import io
from dataclasses import dataclass
from datetime import datetime

from household import Fact


@dataclass(frozen=True)
class Appointment:
    id: str
    title: str
    start: datetime
    location: str = ""

    @classmethod
    def parse(cls, entry):
        if not isinstance(entry, dict):
            raise TypeError
        key, title, start = (entry.get(k) for k in ("id", "title", "start"))
        if not all(
            isinstance(x, str) and 0 < len(x) <= 320 for x in (key, title, start)
        ):
            raise ValueError
        when = datetime.fromisoformat(start)
        if when.tzinfo is None:
            raise ValueError
        location = entry.get("location", "")
        if not isinstance(location, str) or len(location) > 320:
            raise ValueError
        return cls(key, title, when, location.strip())


@dataclass(frozen=True)
class Event:
    session: str
    visit: int
    seq: int
    kind: str
    text: str = ""
    speak: bool = False
    receipt: str = ""
    image: str | None = None
    signal: str = ""
    facing: bool = False
    absence: float = 0
    microphone: bool = False
    tapped: bool = False
    actions: tuple[str, ...] = ()
    agenda: tuple[Appointment, ...] | None = None
    token: str = ""
    outcome: str = ""
    record: str = ""
    speaker: bool = False
    expressions: bool = False

    @classmethod
    def parse(cls, payload):
        if not isinstance(payload, dict):
            raise TypeError
        kind = payload.get("kind")
        if kind == "fact":
            return Fact.parse(payload)
        fields = {
            "question": {
                "text",
                "image",
                "microphone",
                "tapped",
                "facing",
                "expressions",
            },
            "observation": {
                "signal",
                "image",
                "absence",
                "facing",
                "invited",
                "expressions",
            },
            "ready": set(),
            "delivered": set(),
            "interrupt": set(),
            "lost": set(),
            "approve": {"token"},
            "result": {"token", "outcome", "record"},
        }
        common = {
            "session",
            "visit",
            "seq",
            "kind",
            "speak",
            "speaker",
            "actions",
            "receipt",
            "agenda",
        }
        if kind not in fields or payload.keys() - common - fields[kind]:
            raise ValueError
        data = dict(payload)
        # Older Apple clients asserted this on every arrival, without a user gesture.
        data.pop("invited", None)
        if "agenda" in data:
            items = data["agenda"]
            if not isinstance(items, list) or len(items) > 12:
                raise ValueError
            data["agenda"] = tuple(Appointment.parse(item) for item in items)
        if "actions" in data:
            if (
                not isinstance(data["actions"], list)
                or len(data["actions"]) > 32
                or any(
                    not isinstance(action, str) or not 0 < len(action) <= 80
                    for action in data["actions"]
                )
            ):
                raise ValueError
            data["actions"] = tuple(data["actions"])
        event = cls(**data)
        if (
            not all(type(n) is int and 0 < n < 2**63 for n in (event.seq, event.visit))
            or not all(
                isinstance(x, bool)
                for x in (
                    event.speak,
                    event.facing,
                    event.microphone,
                    event.tapped,
                    event.speaker,
                    event.expressions,
                )
            )
            or not all(
                isinstance(x, str) and len(x) <= 320
                for x in (
                    event.session,
                    event.token,
                    event.record,
                    event.receipt,
                    event.signal,
                    event.outcome,
                )
            )
            or not event.session
            or not isinstance(event.text, str)
            or len(event.text) > 1600
            or (kind == "question" and not event.text.strip())
            or (event.tapped and not event.microphone)
            or (kind in ("approve", "result") and not event.token)
            or (kind == "result" and event.outcome not in ("ok", "failed", "unknown"))
            or (kind == "delivered" and not event.receipt)
            or type(event.absence) not in (int, float)
            or not 0 <= event.absence < float("inf")
        ):
            raise ValueError
        if kind == "observation" and (
            event.signal not in ("appeared", "lookBack", "parted", "sample")
            or (event.signal != "sample" and not event.image)
        ):
            raise ValueError
        if event.image is not None:
            if not isinstance(event.image, str) or not event.image:
                raise ValueError
            from PIL import Image

            with Image.open(
                io.BytesIO(base64.b64decode(event.image, validate=True))
            ) as image:
                if image.format != "JPEG" or max(image.size) > 1600:
                    raise ValueError
                image.verify()
        return event
