"""Short-lived observations for one household. Owned under Core's session lock."""

from dataclasses import dataclass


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
    reconsider: float = 0

    def context(self):
        return {
            "source": self.fact.source,
            "key": self.fact.key,
            "summary": self.fact.summary,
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
