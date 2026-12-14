"""Pure home-side replay of the proposed visit protocol. No model or device I/O."""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    v: int = Field(ge=1, le=1)
    session: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    seq: int = Field(gt=0, le=2**53 - 1)
    visit: int = Field(ge=0, le=2**53 - 1)
    event: Literal["arrived", "visible", "lost", "departed", "stopped"]


@dataclass
class Visits:
    """Owned by one host session. Times come from the host's monotonic clock."""

    session: str
    armed: bool = True
    seq: int = 0
    visit: int = 0
    pending: bool = False
    until: float = 0
    closed: bool = False
    quiet: bool = False

    def silence(self):
        self.pending = False
        self.until = 0

    def mute(self, quiet: bool):
        if quiet:
            self.silence()
        self.quiet = quiet

    def disconnect(self):
        self.silence()
        self.closed = True

    def receive(self, line: bytes, now: float) -> bool:
        if self.closed:
            return False
        if len(line) > 512:
            self.disconnect()
            return False
        try:
            e = Event.model_validate_json(line)
        except ValidationError:
            self.disconnect()
            return False
        if e.session != self.session or e.seq <= self.seq:
            return False
        if (
            e.seq != self.seq + 1
        ):  # A lost stop or departure makes continuity uncertain.
            self.disconnect()
            return False
        self.seq = e.seq
        if e.event == "stopped":
            self.disconnect()
        elif e.visit < self.visit:
            return False
        elif e.event == "departed":
            self.silence()
            self.visit = e.visit
            self.armed = True
        elif e.event == "lost":
            self.silence()
        elif e.event == "arrived" and e.visit > self.visit:
            self.pending = self.armed and not self.quiet
            self.visit = e.visit
            self.armed = False
            self.until = now + 2
        elif e.event == "visible" and e.visit == self.visit:
            if now >= self.until:
                self.silence()
            self.until = now + 2
        else:
            return False
        return True

    def take_greeting(self, now: float) -> str | None:
        """A single-use decision. The simulated speaker reads it immediately."""
        eligible = (
            self.pending and not self.closed and not self.quiet and now < self.until
        )
        self.pending = False
        return "Hello! It's nice to see you." if eligible else None
