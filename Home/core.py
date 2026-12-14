"""One Home coordinator. Only a device turn can take the conversational floor."""

import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime

from device import CAPABILITIES, Plan, available, device_context, imminent, say
from events import Event
from household import Entry, Fact, Household


class Stale(Exception):
    """A newer event or visit retired this operation."""


class Busy(Exception):
    """Inference capacity is occupied. Control events remain available."""


@dataclass
class Delivery:
    token: str
    lines: list[str]
    alert: str | None
    fact: Entry | None
    until: float


@dataclass
class Proposal:
    request: str
    plan: Plan
    token: str = field(default_factory=secrets.token_urlsafe)
    issued: bool = False
    heard: bool = False

    def card(self):
        return {
            "id": self.token,
            "button": self.plan.button,
            "detail": self.plan.detail,
        }

    def issue(self):
        self.issued = True
        self.token = secrets.token_urlsafe()
        return {
            "id": self.token,
            "operation": self.plan.operation,
            **self.plan.arguments,
        }

    def finish(self, event):
        if event.outcome == "unknown":
            return say(
                "I couldn’t verify the result. Check the app before trying again."
            )
        if event.outcome != "ok":
            return say("That didn’t complete. Check device access and ask again.")
        return CAPABILITIES[self.plan.operation].complete(self.plan, event)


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
    offering: Entry | None = None

    def receive(self, receipt, now):
        if self.pending and self.pending.token == receipt:
            self.history = (self.history + self.pending.lines)[-8:]
            if self.proposal:
                self.proposal.heard = True
            if self.pending.alert:
                self.announced.add(self.pending.alert)
            if self.pending.fact:
                self.pending.fact.announced = True
            self.pending = None
            self.next_offer = max(self.next_offer, now + 3)

    def opportunity(self, event, now, wall, candidate):
        first = event.signal == "appeared" and (not self.seen or event.absence >= 10)
        self.seen = True
        if (
            self.active
            or self.proposal
            or now < self.next_offer
            or (not first and not event.facing)
        ):
            return None, None, None
        alert = imminent(event, wall, self.announced)
        cue = (
            "arrival"
            if first
            else {
                "appeared": "lookBack",
                "lookBack": "lookBack",
                "parted": "aboutToSpeak",
            }.get(event.signal)
        )
        selected = None
        if alert:
            cue = "upcomingEvent"
        elif candidate and event.facing and event.signal != "parted":
            cue = "householdUpdate"
            selected = candidate
        if cue:
            self.next_offer = now + 4
        return cue, alert, selected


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
        self.household = Household()
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(2)

    def _current(self, event, state):
        if self.sessions.get(event.session) is not state or state.active != event.seq:
            raise Stale

    def _candidate(self, updates, now):
        # Reserve an offer through generation and playback, across interfaces.
        reserved = set()
        for s in self.sessions.values():
            if s.offering:
                reserved.add(id(s.offering))
            if s.pending and s.pending.fact and now < s.pending.until:
                reserved.add(id(s.pending.fact))
        return next(
            (
                f
                for f in updates
                if not f.announced and f.reconsider <= now and id(f) not in reserved
            ),
            None,
        )

    def handle(self, event: Event | Fact):
        now = self.clock()
        wall = self.wall()
        cue = alert = task = selected = None
        with self.lock:
            if isinstance(event, Fact):
                return self.household.publish(event, now)
            envelope = {
                "session": event.session,
                "visit": event.visit,
                "seq": event.seq,
            }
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
                if event.kind == "approve":
                    state.pending = None
                    return {**envelope, "command": task.issue()}
            updates = self.household.snapshot(now)
            if event.kind == "observation":
                cue, alert, selected = state.opportunity(
                    event, now, wall, self._candidate(updates, now)
                )
                if not cue:
                    return envelope
            state.pending = state.proposal = state.offering = None
            state.active = 0
            if event.kind in ("interrupt", "lost"):
                state.next_offer = now + 3 if event.kind == "interrupt" else now
                return envelope
            if not self.slots.acquire(blocking=False):
                raise Busy
            state.active = event.seq
            state.offering = selected
            history = state.history.copy()

        try:
            question = task.request if task else event.text.strip()
            # A proactive prompt considers a single update. Direct requests can
            # resolve references against the household independently of history.
            relevant = ((selected,) if selected else ()) if cue else updates
            facts = [item.context() for item in relevant]
            reply, proposal = self._respond(
                event, state, question, history, task, cue, alert, wall, facts
            )
            with self.lock:
                self._current(event, state)
                if selected and not self.household.current(selected, self.clock()):
                    return envelope
            if event.speak and reply["speech"]:
                try:
                    reply["audio"] = self.brain.speak(reply["speech"], reply["mood"])
                    reply["voiceName"] = self.brain.voice
                except Exception as exc:  # noqa: BLE001
                    print("Speech unavailable", type(exc).__name__, flush=True)
            with self.lock:
                self._current(event, state)
                if alert and alert.until <= self.wall():
                    return envelope
                if selected and not self.household.current(selected, self.clock()):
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
                        delivery,
                        lines,
                        alert.key if alert else None,
                        selected,
                        self.clock() + 60,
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
                        reply.update(alert.guard)
                elif selected:
                    selected.reconsider = self.clock() + 60
                return {**envelope, "reply": reply}
        finally:
            with self.lock:
                if state.active == event.seq:
                    state.active = 0
                    state.offering = None
                self.slots.release()

    def _respond(self, event, state, question, history, task, cue, alert, wall, facts):
        if task:
            outcome = task.finish(event)
            if outcome is not None:
                return outcome, None
        actions = available(event.actions) if not cue and not task else {}
        context = {
            "kind": "arrival" if cue else "question",
            "recent_dialogue": history,
            "message": question,
            "localTime": wall.isoformat(timespec="seconds"),
            "deviceActions": tuple(actions),
            **device_context(event, wall),
        }
        if facts:
            context["household_updates"] = facts
        if cue:
            context["cue"] = cue
            if cue == "arrival" and event.invited:
                context["invited"] = True
        if alert:
            context.update(alert.context)
        decision = self.brain.decide(context, event.image)
        skill = "none" if cue else decision.get("skill", "none")
        if skill == "service":
            with self.lock:
                self._current(event, state)
            return self.service(question, history, facts), None
        if skill != "none":
            if skill not in actions:
                return say("That operation isn’t available here."), None
            prepared = actions[skill].prepare(decision, wall)
            if isinstance(prepared, Plan):
                return prepared.reply, Proposal(question, prepared)
            return prepared, None
        speech = decision["speech"].strip()
        if not cue and not speech:
            raise ValueError("Invalid model decision")
        return say(speech[:600], decision["mood"]), None
