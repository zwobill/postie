"""Home-side contracts for the local operations implemented by EventKitPort."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime


def say(speech, mood="gentle"):
    return {"speech": speech, "mood": mood}


@dataclass(frozen=True)
class Plan:
    operation: str
    arguments: dict
    button: str
    detail: str
    reply: dict


@dataclass(frozen=True)
class Capability:
    instructions: str
    fields: tuple[str, ...]
    prepare: Callable
    complete: Callable


def agenda(decision, wall):
    return Plan(
        "agenda",
        {},
        "Use Apple Calendar",
        "Use your calendar to plan the next 24 hours and flag upcoming meetings.",
        say("Choose Use Apple Calendar to check your device schedule."),
    )


def read_calendar(plan, event):
    if event.agenda is None:
        return say("I couldn’t read the calendar. Check calendar access and ask again.")
    # A successful read enriches the original question for the model.
    return None


def reminder(decision, wall):
    title = decision.get("title")
    try:
        due = datetime.fromisoformat(decision.get("due", "")).replace(microsecond=0)
        if due <= wall or not isinstance(title, str) or not title.strip():
            raise ValueError
    except (TypeError, ValueError):
        return say("What should I remind you about, and when?", "curious")
    args = {"title": title.strip()[:180], "due": due.isoformat(timespec="seconds")}
    return Plan(
        "reminder",
        args,
        "Save to Reminders",
        f"{args['title']} · {args['due']}",
        say("Check the time and choose Save to add this to Reminders.", "happy"),
    )


def verify_reminder(plan, event):
    if not event.record:
        return say("I couldn’t verify the save. Check Reminders before trying again.")
    return say("Saved. " + plan.arguments["title"], "happy")


CAPABILITIES = {
    "agenda": Capability(
        "For the device's own schedule when no local snapshot is available. Use service for another account or unspecified calendar connection.",
        (),
        agenda,
        read_calendar,
    ),
    "reminder": Capability(
        "Prepare a requested one-time reminder on this device. Supply title and due as a future ISO 8601 datetime with offset using localTime. If task or time is unclear, use none and ask. Saving requires a tap.",
        ("title", "due"),
        reminder,
        verify_reminder,
    ),
}


def available(names):
    return {name: op for name, op in CAPABILITIES.items() if name in names}


def device_context(event, wall):
    context = {}
    if event.agenda is not None:
        context["agenda_next_24_hours"] = [
            f"{a.start.isoformat()} {a.title}" for a in event.agenda if a.start >= wall
        ]
    return context


@dataclass(frozen=True)
class Alert:
    key: str
    until: datetime
    context: dict
    guard: dict


def imminent(event, wall, announced):
    if event.agenda is None:
        return None
    announced.intersection_update(a.id for a in event.agenda)
    for item in sorted(event.agenda, key=lambda a: a.start):
        if (
            item.id not in announced
            and 15 <= (item.start - wall).total_seconds() <= 600
        ):
            return Alert(
                item.id,
                item.start,
                {"upcoming": f"{item.start.isoformat()} {item.title}"},
                {"appointment": item.id},
            )
    return None


def instructions(context):
    prompt = ""
    fields = {}
    if "agenda_next_24_hours" in context:
        prompt += "\nUse the supplied local schedule for local questions, with none. Empty means no timed appointments in that window. Do not use it for another account."
    for name, capability in available(context.get("deviceActions", ())).items():
        prompt += f"\n- {name}: {capability.instructions}"
        fields.update({field: {"type": "STRING"} for field in capability.fields})
    return prompt, fields
