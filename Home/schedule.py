"""Postie's own timed speech. The speaker supplies availability and receipts only."""

import json
import math
import secrets
import sqlite3
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from device import physical, say
from events import Appointment

# These are Home operations. No mobile command or OS alarm is involved.
SKILLS = {
    "announce": (
        (
            "For an explicit request to remind, notify, or tell the user later, default to Postie speaking. "
            "Use title for what to say, and due for the exact future ISO datetime with offset. "
            "For a time relative to a calendar event use its eventRef instead of due and leadMinutes for how early "
            "(default 10 before a meeting). Ask only for missing information. A day alone needs a time or event. "
            "If travel affects timing, use directions instead."
        ),
        ("title", "due", "eventRef", "leadMinutes"),
    ),
    "directions": (
        (
            "For travel planning, including reminders where travel matters. Look up the actual route. "
            "Use eventRef for a scheduled event, otherwise due for the requested arrival time with offset and title for the purpose. "
            "Use the supplied event location unless overridden. Ask where they will leave from if missing. "
            "Never infer their address from a photo or invent an address, duration or time. Ask about mode if unclear. "
            "mode is driving or walking. leadMinutes is the requested early arrival margin (default 10), "
            "prepMinutes is extra time before leaving (default 0). Set wantReminder to yes only if they asked "
            "to be reminded or are supplying missing details for that request. Otherwise use no. "
            "No travel needed for remote attendance."
        ),
        (
            "title",
            "due",
            "eventRef",
            "origin",
            "destination",
            "mode",
            "leadMinutes",
            "prepMinutes",
            "wantReminder",
        ),
    ),
    "cancelAnnouncement": (
        "Cancel only a specifically requested pending spoken reminder by reminderRef. Clarify ambiguous requests.",
        ("reminderRef",),
    ),
}


def estimate(origin, destination, mode, arrive_by):
    """Use the Home Mac's MapKit, including the requested arrival date."""
    result = subprocess.run(
        ["/usr/bin/xcrun", "swift", str(Path(__file__).with_name("route.swift"))],
        text=True,
        capture_output=True,
        check=True,
        timeout=9,
        input=json.dumps(
            {
                "origin": origin,
                "destination": destination,
                "mode": mode,
                "arriveBy": arrive_by.timestamp(),
            }
        ),
    )
    return json.loads(result.stdout)


def pretty(date):
    template = "%a %b %d at %I:%M:%S %p" if date.second else "%a %b %d at %I:%M %p"
    return date.strftime(template).replace("at 0", "at ")


def minutes(decision, name, default):
    value = int(decision.get(name) or str(default))
    if not 0 <= value <= 7 * 1440:
        raise ValueError
    return value


@dataclass(frozen=True)
class Booking:
    due: datetime
    line: str
    confirmation: str
    appointment: Appointment | None = None


@dataclass(frozen=True)
class Cancellation:
    ref: str


@dataclass(frozen=True)
class Slot:
    receipt: str
    line: str
    expires: float


def plan(decision, wall, event, lookup):
    """Resolve a target time and any travel before committing anything."""
    if decision["skill"] == "cancelAnnouncement":
        return Cancellation(decision.get("reminderRef", ""))
    ref = decision.get("eventRef", "")
    item = next((a for i, a in enumerate(event.agenda or (), 1) if str(i) == ref), None)
    if ref and not item:
        return say("Which appointment did you mean?", "curious")
    title = (decision.get("title") or (item.title if item else "")).strip()[:180]
    travel = decision["skill"] == "directions"
    try:
        target = item.start if item else datetime.fromisoformat(decision.get("due", ""))
        if not target.tzinfo or target <= wall:
            raise ValueError
        early = minutes(decision, "leadMinutes", 10 if item or travel else 0)
        prep = minutes(decision, "prepMinutes", 0)
        due = target - timedelta(minutes=early)
    except (ValueError, TypeError, OverflowError):
        return say("What time should I use?", "curious")
    if due <= wall:
        return say(
            f"That time has passed. The target is {pretty(target)}. When should I remind you instead?",
            "curious",
        )
    if not travel:
        if not title:
            return say("What should I remind you about?", "curious")
        line = f"Reminder: {title}."
        if item:
            line += f" It starts at {item.start.strftime('%I:%M %p')}."
        return Booking(
            due, line, f"I’ll remind you out loud {pretty(due)} about {title}.", item
        )

    origin = decision.get("origin", "").strip()
    destination = (
        decision.get("destination") or (item.location if item else "")
    ).strip()
    mode = decision.get("mode")
    if not physical(destination):
        return say("Where will you need to be in person?", "curious")
    if not physical(origin) or origin.casefold() in (
        "home",
        "here",
        "my house",
        "work",
        "current location",
    ):
        return say(f"Where are you leaving from for {title or destination}?", "curious")
    if mode not in ("walking", "driving"):
        return say("Will you be walking or driving?", "curious")
    try:
        route = lookup(origin, destination, mode, due)
        seconds = route["seconds"]
        if type(seconds) not in (float, int) or not 0 < seconds <= 604800:
            raise ValueError
        duration = math.ceil(seconds / 60)
        endpoints = f"from {route['origin']} to {route['destination']}"
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        return say(
            "I couldn’t verify that route in Apple Maps. Can you give me more precise addresses?",
            "curious",
        )
    leave = (due - timedelta(minutes=duration)).replace(second=0, microsecond=0)
    due = leave - timedelta(minutes=prep)
    summary = f"Apple Maps estimates {duration} minutes {mode} {endpoints}. "
    if leave <= wall:
        return say(
            summary + "The planned departure time has passed. Check the route now."
        )
    summary += f"Leave {pretty(leave)}" + (
        f" to arrive {early} minutes early." if early else "."
    )
    if decision.get("wantReminder") != "yes":
        return say(summary)
    if due <= wall:
        return say(
            summary
            + " There isn’t enough preparation time left. Should I remind you at departure?",
            "curious",
        )
    line = (
        f"Time to {'get ready to ' if prep else ''}leave for {title or destination}. "
        f"Leave by {leave.strftime('%I:%M %p')}. The estimated trip is {duration} minutes."
    )
    promise = (
        f"I’ll remind you out loud {pretty(due)}."
        if prep
        else "I’ll remind you out loud then."
    )
    return Booking(due, line, summary + " " + promise, item)


class Schedule:
    """A small durable speech queue. Core serializes changes and allocates one speaker."""

    def __init__(self, path=":memory:", lookup=estimate):
        self.lookup = lookup
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS speech (
            id INTEGER PRIMARY KEY AUTOINCREMENT, due REAL, expires REAL, line TEXT,
            appointment TEXT, receipt TEXT, retry REAL DEFAULT 0, UNIQUE(due,line))""")

    def upcoming(self, wall):
        rows = self.db.execute(
            "SELECT id,due,line FROM speech WHERE expires>? ORDER BY due LIMIT 24",
            (wall.timestamp(),),
        )
        return [
            {
                "reminderRef": str(key),
                "due": datetime.fromtimestamp(due).astimezone().isoformat(),
                "text": line,
            }
            for key, due, line in rows
        ]

    def has_due(self, wall):
        """Do not let a social opening take the speaker ahead of promised speech."""
        now = wall.timestamp()
        return (
            self.db.execute(
                "SELECT 1 FROM speech WHERE due<=? AND expires>? LIMIT 1", (now, now)
            ).fetchone()
            is not None
        )

    def planned(self, wall):
        return {
            row[0]
            for row in self.db.execute(
                "SELECT appointment FROM speech WHERE appointment IS NOT NULL AND expires>?",
                (wall.timestamp(),),
            )
        }

    def commit(self, booking, wall):
        if isinstance(booking, Cancellation):
            return self.cancel(booking.ref)
        if not isinstance(booking, Booking):
            return booking
        due = booking.due.timestamp()
        if due <= wall.timestamp():
            return say(
                "That time has passed. When should I remind you instead?", "curious"
            )
        a = booking.appointment
        expires = (
            min(due + 3600, a.start.timestamp())
            if a and a.start.timestamp() > due
            else due + 3600
        )
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO speech(due,expires,line,appointment) VALUES(?,?,?,?)",
                (due, expires, booking.line, a.id if a else None),
            )
            row = self.db.execute(
                "SELECT id FROM speech WHERE due=? AND line=?", (due, booking.line)
            ).fetchone()
        if not row:
            return say("I couldn’t confirm the reminder.")
        return say(booking.confirmation, "happy")

    def cancel(self, ref):
        with self.db:
            changed = self.db.execute("DELETE FROM speech WHERE id=?", (ref,)).rowcount
        return say(
            "I cancelled that spoken reminder."
            if changed
            else "I couldn’t find that reminder. Which one did you mean?"
        )

    def claim(self, wall, agenda):
        now = wall.timestamp()
        with self.db:
            self.db.execute("DELETE FROM speech WHERE expires<=?", (now,))
            row = self.db.execute(
                "SELECT id,line,expires,appointment FROM speech WHERE due<=? AND retry<=? ORDER BY due LIMIT 1",
                (now, now),
            ).fetchone()
            if not row:
                return None
            key, line, expires, appointment = row
            if (
                appointment
                and agenda is not None
                and not any(a.id == appointment for a in agenda)
            ):
                line = "The appointment for your reminder is missing or changed. Check the updated schedule before acting."
            receipt = secrets.token_urlsafe()
            self.db.execute(
                "UPDATE speech SET receipt=?,retry=? WHERE id=?",
                (receipt, now + 60, key),
            )
            return Slot(receipt, line, expires)

    def current(self, slot, wall):
        return (
            wall.timestamp() < slot.expires
            and self.db.execute(
                "SELECT 1 FROM speech WHERE receipt=?", (slot.receipt,)
            ).fetchone()
            is not None
        )

    def delivered(self, receipt):
        with self.db:
            self.db.execute("DELETE FROM speech WHERE receipt=?", (receipt,))
