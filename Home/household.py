"""Observations for one household, owned under Core's session lock."""

import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


class Presence:
    """One shared desk. Remember timing across restarts without identifying visitors."""

    def __init__(self, path: Path | None = None):
        self.path = path
        self.seen = self.engaged = self.greeted = None
        if path:
            try:
                data = json.loads(path.read_text())
                stamps = [data[key] for key in ("seen", "engaged", "greeted")]
                if any(
                    value is not None
                    and (type(value) not in (int, float) or not math.isfinite(value))
                    for value in stamps
                ):
                    raise ValueError
                if stamps[0] is not None:
                    datetime.fromtimestamp(stamps[0])
                self.seen, self.engaged, self.greeted = stamps
            except FileNotFoundError:
                pass
            except (ValueError, TypeError, KeyError, OSError, OverflowError) as exc:
                print("Presence unavailable", type(exc).__name__, flush=True)

    def save(self):
        if self.path:
            try:
                temp = self.path.with_suffix(".tmp")
                temp.write_text(
                    json.dumps(
                        {
                            "seen": self.seen,
                            "engaged": self.engaged,
                            "greeted": self.greeted,
                        }
                    )
                )
                temp.replace(self.path)
            except OSError as exc:
                print("Presence save failed", type(exc).__name__, flush=True)

    def observe(self, wall, event, session_seconds):
        now = wall.timestamp()
        previous = self.seen
        self.seen = now
        self.save()
        if event.signal != "appeared":
            return None
        # Reopening a client, a camera flicker or crossing midnight in one
        # continuous encounter cannot reopen a welcome. Elapsed time alone
        # never triggers a turn. The model judges longer gaps at actual arrivals.
        if any(
            t is not None and now - t < session_seconds
            for t in (previous, self.engaged)
        ):
            return None
        return {
            "firstToday": previous is None
            or datetime.fromtimestamp(previous, wall.tzinfo).date() != wall.date(),
            "minutesSinceSeen": None
            if previous is None
            else round((now - previous) / 60),
            "minutesSinceLastReply": None
            if self.engaged is None
            else round((now - self.engaged) / 60),
            "minutesSinceGreeting": None
            if self.greeted is None
            else round((now - self.greeted) / 60),
        }

    def delivered(self, wall, kind):
        self.engaged = wall.timestamp()
        if kind == "greeting":
            self.greeted = self.engaged
        self.save()


@dataclass(frozen=True)
class Fact:
    kind = "fact"
    source: str
    key: str
    revision: int
    summary: str | None
    ttl: int

    @classmethod
    def parse(cls, payload):
        if set(payload) != {"kind", "source", "key", "revision", "summary", "ttl"}:
            raise ValueError("Expected a complete household update")
        change = cls(**{k: v for k, v in payload.items() if k != "kind"})
        if (
            not all(
                isinstance(x, str) and x.strip() and len(x) <= 128
                for x in (change.source, change.key)
            )
            or type(change.revision) is not int
            or not 0 < change.revision < 2**63
            or type(change.ttl) is not int
            or not 0 < change.ttl <= 86400
            or change.summary is not None
            and (
                not isinstance(change.summary, str)
                or not change.summary.strip()
                or len(change.summary) > 512
            )
        ):
            raise ValueError("Invalid household update")
        return change

    @property
    def identity(self):
        return self.source, self.key


@dataclass
class Entry:
    fact: Fact
    expires: float
    announced: bool = False

    def context(self):
        return {
            "source": self.fact.source,
            "key": self.fact.key,
            "summary": self.fact.summary,
            "announced": self.announced,
        }


class Household:
    """Keep the latest revision even after withdrawal, to reject delayed updates."""

    def __init__(self):
        self.entries = {}

    def publish(self, fact: Fact, now):
        previous = self.entries.get(fact.identity)
        if previous and previous.fact.revision >= fact.revision:
            return {"accepted": False, "revision": previous.fact.revision}
        self.entries.pop(fact.identity, None)
        self.entries[fact.identity] = Entry(fact, now + fact.ttl)
        # The producer owns durable state. Preserve recent tombstones as well
        # as current facts, without growing an unbounded log of deliveries.
        if len(self.entries) > 256:
            del self.entries[next(iter(self.entries))]
        return {"accepted": True, "revision": fact.revision}

    def current(self, entry, now):
        return self.entries.get(entry.fact.identity) is entry and entry.expires > now

    def snapshot(self, now):
        return tuple(
            e
            for e in reversed(self.entries.values())
            if e.fact.summary is not None and e.expires > now
        )[:24]
