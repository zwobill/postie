"""One Home coordinator for every interface. No HTTP, Swift or provider SDKs."""

import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime

from events import Event


class Stale(Exception):
    """A newer event or visit retired this operation."""


class Busy(Exception):
    """Inference capacity is occupied. Control events remain available."""


@dataclass
class Delivery:
    token: str
    lines: list[str]
    alert: str | None


@dataclass
class Proposal:
    request: str
    operation: str
    arguments: dict
    token: str = field(default_factory=secrets.token_urlsafe)
    issued: bool = False
    heard: bool = False

    def card(self):
        if self.operation == "agenda":
            button = "Use Apple Calendar"
            detail = "Use your calendar to plan the next 24 hours and flag upcoming meetings."
        else:
            button = "Save to Reminders"
            detail = f"{self.arguments['title']} · {self.arguments['due']}"
        return {"id": self.token, "button": button, "detail": detail}


@dataclass
class Session:
    visit: int
    seq: int = 0
    active: int = 0
    touched: float = 0
    history: list[str] = field(default_factory=list)
    pending: Delivery | None = None
    proposal: Proposal | None = None
    announced: set[str] = field(default_factory=set)
    next_offer: float = 0
    seen: bool = False

    def receive(self, receipt, now):
        if self.pending and self.pending.token == receipt:
            self.history = (self.history + self.pending.lines)[-8:]
            if self.proposal:
                self.proposal.heard = True
            if self.pending.alert:
                self.announced.add(self.pending.alert)
            self.pending = None
            self.next_offer = max(self.next_offer, now + 3)

    def opportunity(self, event, now, wall):
        """Sensors report edges. Home decides when to spend a model call."""
        first = event.signal == "appeared" and (not self.seen or event.absence >= 10)
        self.seen = True
        if self.proposal or now < self.next_offer:
            return None, None
        if not first and not event.facing:
            return None, None
        appointments = event.agenda or ()
        if event.agenda is not None:
            self.announced.intersection_update(a.id for a in appointments)
        imminent = next(
            (
                a
                for a in sorted(appointments, key=lambda a: a.start)
                if a.id not in self.announced
                and 15 <= (a.start - wall).total_seconds() <= 600
            ),
            None,
        )
        cue = (
            "arrival"
            if first
            else {
                "appeared": "lookBack",
                "lookBack": "lookBack",
                "parted": "aboutToSpeak",
            }.get(event.signal)
        )
        if imminent:
            cue = "upcomingEvent"
        if cue:
            self.next_offer = now + 4
        return cue, imminent


def prepare_task(decision, question, now):
    if decision["skill"] == "agenda":
        return Proposal(question, "agenda", {})
    title = decision.get("title")
    try:
        due = datetime.fromisoformat(decision.get("due", ""))
        if due <= now or not isinstance(title, str) or not title.strip():
            return None
    except (TypeError, ValueError):
        return None
    return Proposal(
        question,
        "reminder",
        {"title": title.strip()[:180], "due": due.isoformat(timespec="seconds")},
    )


def say(speech, mood="gentle"):
    return {"speech": speech, "mood": mood}


class Core:
    def __init__(
        self,
        brain,
        service,
        *,
        clock=time.monotonic,
        wall=lambda: datetime.now().astimezone(),
    ):
        self.brain = brain
        self.service = service
        self.clock = clock
        self.wall = wall
        self.sessions = {}
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(2)

    def _current(self, event, state):
        if self.sessions.get(event.session) is not state or state.active != event.seq:
            raise Stale

    def handle(self, event: Event):
        now = self.clock()
        wall = self.wall()
        envelope = {"session": event.session, "visit": event.visit, "seq": event.seq}
        cue = alert = task = None
        with self.lock:
            for key in [k for k, s in self.sessions.items() if now - s.touched > 1800]:
                del self.sessions[key]
            state = self.sessions.setdefault(event.session, Session(event.visit))
            if event.visit < state.visit or event.seq <= state.seq:
                raise Stale
            if event.visit > state.visit or event.kind == "lost":
                state = self.sessions[event.session] = Session(
                    event.visit, announced=state.announced, seen=state.seen
                )
            state.seq = event.seq
            state.touched = now
            state.receive(event.receipt, now)
            if event.kind == "delivered":
                return envelope
            if event.kind in ("approve", "result"):
                task = state.proposal
                if (
                    not task
                    or task.token != event.token
                    or task.issued != (event.kind == "result")
                ):
                    raise Stale
            if event.kind == "observation":
                cue, alert = state.opportunity(event, now, wall)
                if not cue:
                    return envelope
            state.active = event.seq
            state.pending = None
            state.proposal = None
            if event.kind in ("interrupt", "lost"):
                state.next_offer = now + 3 if event.kind == "interrupt" else now
                return envelope
            if event.kind == "approve":
                task.issued = True
                task.token = secrets.token_urlsafe()
                state.proposal = task
                return {
                    **envelope,
                    "command": {
                        "id": task.token,
                        "operation": task.operation,
                        **task.arguments,
                    },
                }
            history = state.history.copy()

        if not self.slots.acquire(blocking=False):
            raise Busy
        try:
            question = task.request if task else event.text.strip()
            reply, proposal = self._respond(
                event, state, question, history, task, cue, alert, wall
            )
            with self.lock:
                self._current(event, state)
            if event.speak and reply["speech"]:
                try:
                    reply["audio"] = self.brain.speak(reply["speech"], reply["mood"])
                    reply["voiceName"] = self.brain.voice
                except Exception as exc:  # noqa: BLE001
                    print("Speech unavailable", type(exc).__name__, flush=True)
            with self.lock:
                self._current(event, state)
                if alert and alert.start <= self.wall():
                    return envelope
                if reply["speech"]:
                    lines = (
                        ["You: " + question]
                        if question and (not task or not task.heard)
                        else []
                    )
                    lines.append("Postie: " + reply["speech"])
                    delivery = secrets.token_urlsafe()
                    state.pending = Delivery(
                        delivery, lines, alert.id if alert else None
                    )
                    reply["delivery"] = delivery
                    if proposal:
                        state.proposal = proposal
                        reply["card"] = proposal.card()
                    if cue:
                        reply["requiresFacing"] = (
                            cue != "arrival" and event.signal != "appeared"
                        )
                    if alert:
                        reply["appointment"] = alert.id
                return {**envelope, "reply": reply}
        finally:
            self.slots.release()

    def _respond(self, event, state, question, history, task, cue, alert, wall):
        if task:
            if event.outcome == "unknown":
                return say(
                    "I couldn’t verify the result. Check the app before trying again."
                ), None
            if event.outcome != "ok":
                return say(
                    "That didn’t complete. Check device access and ask again."
                ), None
            if task.operation == "reminder":
                if not event.record:
                    return say(
                        "I couldn’t verify the save. Check Reminders before trying again."
                    ), None
                return say("Saved. " + task.arguments["title"], "happy"), None
            if event.agenda is None:
                return say(
                    "I couldn’t read the calendar. Check calendar access and ask again."
                ), None

        context = {
            "kind": "arrival" if cue else "question",
            "recent_dialogue": history,
            "message": question,
            "localTime": wall.isoformat(timespec="seconds"),
            "deviceActions": event.actions,
        }
        if event.agenda is not None:
            context["agenda_next_24_hours"] = [
                f"{a.start.isoformat()} {a.title}"
                for a in event.agenda
                if a.start >= wall
            ]
        if cue:
            context["cue"] = cue
            if cue == "arrival" and event.invited:
                context["invited"] = True
        if alert:
            context["upcoming"] = f"{alert.start.isoformat()} {alert.title}"
        decision = self.brain.decide(context, event.image)
        skill = "none" if cue else decision.get("skill", "none")
        if skill == "service":
            with self.lock:
                self._current(event, state)
            return self.service(question, history), None
        if skill in ("agenda", "reminder"):
            if skill not in event.actions or task:
                return say("That operation isn’t available here."), None
            proposal = prepare_task(decision, question, wall)
            if proposal is None:
                return say("What should I remind you about, and when?", "curious"), None
            if skill == "agenda":
                return say(
                    "Choose Use Apple Calendar to check your device schedule."
                ), proposal
            return say(
                "Check the time and choose Save to add this to Reminders.", "happy"
            ), proposal
        speech = decision["speech"].strip()
        if skill != "none" or (not cue and not speech):
            raise ValueError("Invalid model decision")
        return say(speech[:600], decision["mood"]), None
