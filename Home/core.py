"""One Home coordinator. Only a device turn can take the conversational floor."""

import re
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

from device import (
    CAPABILITIES,
    Plan,
    alert_keys,
    available,
    device_context,
    expression,
    imminent,
    say,
)
from events import Event
from household import Entry, Fact, Household, Presence
from schedule import SKILLS, Schedule, plan

SESSION_SECONDS = 30 * 60
LISTEN_SECONDS = 12
ADDRESS = re.compile(r"^\W*(?:hey\W+)?postie\b", re.IGNORECASE)


class Stale(Exception):
    """A newer event or visit retired this operation."""


class Busy(Exception):
    """Inference capacity is occupied. Control events remain available."""


@dataclass
class Exchange:
    session: str
    visit: int
    seq: int
    when: datetime
    question: str
    answer: str = ""
    mentions: list = field(default_factory=list)


@dataclass
class Delivery:
    token: str
    lines: list[str]
    alert: str | None
    fact: Entry | None
    until: float
    kind: str
    activity: str = ""
    listen_seconds: int = 0
    exchange: Exchange | None = None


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

    def finish(self, event, wall):
        if event.outcome == "unknown":
            return say(
                "I couldn’t verify the result. Check the app before trying again."
            )
        return CAPABILITIES[self.plan.operation].complete(self.plan, event, wall)


@dataclass
class RoomTurn:
    at: float
    text: str
    audience: str = "unconfirmed"


@dataclass
class Session:
    visit: int
    seq: int = 0
    active: int = 0
    touched: float = 0
    history: list[str] = field(default_factory=list)
    last_delivery: float | None = None
    listen_until: float = 0
    awaiting_request: bool = False
    room: deque[RoomTurn] = field(default_factory=lambda: deque(maxlen=4))
    pending: Delivery | None = None
    proposal: Proposal | None = None
    next_offer: float = 0
    seen: bool = False
    opening: dict | None = None
    # A separate cue-only record survives loss. No prior transcript, proposal
    # or identity is carried into a new conversation.
    recent: deque[tuple[float, str, str]] = field(
        default_factory=lambda: deque(maxlen=12)
    )
    deferred: set[str | Fact] = field(default_factory=set)
    handled: set[str | Fact] = field(default_factory=set)
    offering: Entry | None = None

    def conversation(self, event, now, room_participation):
        context = {"recent_dialogue": self.history.copy()}
        if not event.microphone and event.kind != "observation":
            return context
        if self.last_delivery is not None:
            context["secondsSinceDelivery"] = max(0, int(now - self.last_delivery))
        if not room_participation:
            return context
        if self.room:
            context["roomSpeech"] = [
                {
                    "secondsAgo": max(0, int(now - turn.at)),
                    "text": turn.text,
                    "audience": turn.audience,
                }
                for turn in self.room
            ]
        # Capture before inference. The next utterance may supersede this one
        # before the model can judge who was addressed.
        if event.microphone:
            self.room.append(RoomTurn(now, event.text.strip()[:320]))
        return context

    def receive(self, receipt, now):
        if self.pending and self.pending.token == receipt:
            self.history = (self.history + self.pending.lines)[-8:]
            self.last_delivery = now
            self.listen_until = now + self.pending.listen_seconds
            self.awaiting_request = False
            self.room.clear()
            if self.proposal:
                self.proposal.heard = True
            self.recent.append((now, self.pending.kind, self.pending.activity))
            self.deferred.clear()
            if self.pending.alert:
                self.handled.add(self.pending.alert)
            if self.pending.fact:
                self.pending.fact.announced = True
            delivered = self.pending
            self.pending = None
            self.next_offer = max(self.next_offer, now + 3)
            return delivered

    def refresh(self, event, updates):
        # Keep decisions scoped to exact evidence. A fresh attention signal
        # reopens deferred items. A changed revision is always eligible.
        keys = {item.fact for item in updates}
        if event.agenda is not None:
            keys.update(alert_keys(event.agenda))
        else:
            # A missing calendar snapshot is not a withdrawal.
            keys.update(k for k in self.handled | self.deferred if isinstance(k, str))
        self.handled.intersection_update(keys)
        if event.signal == "sample":
            self.deferred.intersection_update(keys)
        else:
            self.deferred.clear()

    def opportunity(self, event, now, wall, candidate, planned):
        first = event.signal == "appeared" and (not self.seen or event.absence >= 10)
        self.seen = True
        if (
            self.active
            or self.proposal
            or now < self.next_offer
            or (not first and not event.facing)
        ):
            return None, None, None
        alert = imminent(event, wall, self.handled | self.deferred, planned)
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
            cue = alert.cue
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
        schedule=None,
        presence=None,
        memory=None,
        room_participation=False,
        clock=time.monotonic,
        wall=lambda: datetime.now().astimezone(),
    ):
        self.brain = brain
        self.service = service
        self.schedule = schedule if schedule is not None else Schedule()
        self.clock = clock
        self.wall = wall
        self.sessions = {}
        self.household = Household()
        self.presence = presence if presence is not None else Presence()
        self.memory = memory
        self.room_participation = room_participation
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(2)

    def _current(self, event, state):
        if self.sessions.get(event.session) is not state or state.active != event.seq:
            raise Stale

    def _candidate(self, updates, now, state):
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
                if not f.announced
                and f.fact not in state.handled
                and f.fact not in state.deferred
                and id(f) not in reserved
            ),
            None,
        )

    def handle(self, event: Event | Fact):
        now = self.clock()
        wall = self.wall()
        cue = alert = task = selected = slot = None
        with self.lock:
            if isinstance(event, Fact):
                return self.household.publish(event, now)
            envelope = {
                "session": event.session,
                "visit": event.visit,
                "seq": event.seq,
            }
            for key in [
                k for k, s in self.sessions.items() if now - s.touched > SESSION_SECONDS
            ]:
                del self.sessions[key]
            state = self.sessions.setdefault(event.session, Session(event.visit))
            if event.visit < state.visit or event.seq <= state.seq:
                raise Stale
            if event.visit > state.visit or event.kind == "lost":
                state = self.sessions[event.session] = Session(
                    event.visit,
                    seen=state.seen,
                    recent=state.recent,
                    handled=state.handled,
                )
            state.seq = event.seq
            state.touched = now
            if delivered := state.receive(event.receipt, now):
                state.opening = None
                if delivered.kind == "reminder":
                    self.schedule.delivered(event.receipt)
                else:
                    self.presence.delivered(wall, delivered.kind)
                if delivered.exchange:
                    self.memory.remember(delivered.exchange)
            if event.kind == "ready":
                # Speaker readiness has no audience/vision inference side effects.
                if (
                    not event.speak
                    or not event.speaker
                    or state.active
                    or state.proposal
                    or (state.pending and state.pending.until > now)
                    or now < state.next_offer
                    or not self.slots.acquire(blocking=False)
                ):
                    return envelope
                try:
                    slot = self.schedule.claim(wall, event.agenda)
                finally:
                    if not slot:
                        self.slots.release()
                if not slot:
                    return envelope
            if event.kind == "delivered":
                return envelope
            voice_entry = None
            if event.microphone and not self.room_participation:
                address = ADDRESS.match(event.text)
                if not (address or event.tapped or now < state.listen_until):
                    # Idle room speech cannot preempt an offer, approval or pending delivery.
                    return {**envelope, "reply": {**say(""), "assessment": "asleep"}}
                if address and not re.search(r"\w", event.text[address.end() :]):
                    # A name on its own is a request to listen. No greeting or model round trip.
                    state.listen_until = now + LISTEN_SECONDS
                    state.awaiting_request = True
                    state.active = 0
                    state.pending = state.proposal = state.offering = None
                    return {
                        **envelope,
                        "reply": {
                            **say(""),
                            "assessment": "listening",
                            "listenSeconds": LISTEN_SECONDS,
                        },
                    }
                voice_entry = (
                    "addressed"
                    if address or event.tapped or state.awaiting_request
                    else "followUp"
                )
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
                opening = self.presence.observe(wall, event, SESSION_SECONDS)
                if event.signal == "appeared":
                    state.opening = opening
                if state.opening and event.speaker and self.schedule.has_due(wall):
                    state.opening = None
                    return envelope
                state.refresh(event, updates)
                cue, alert, selected = state.opportunity(
                    event,
                    now,
                    wall,
                    self._candidate(updates, now, state),
                    self.schedule.planned(wall),
                )
                if not cue:
                    return envelope
                if alert or selected or event.signal == "parted":
                    state.opening = None
            else:
                state.opening = None
            state.pending = state.proposal = state.offering = None
            state.active = 0
            if event.kind not in ("observation", "ready"):
                state.listen_until = 0
                state.awaiting_request = False
            if event.kind in ("interrupt", "lost"):
                state.next_offer = now + 3 if event.kind == "interrupt" else now
                return envelope
            conversation = state.conversation(event, now, self.room_participation)
            if voice_entry:
                conversation["voiceEntry"] = voice_entry
            if not slot and not self.slots.acquire(blocking=False):
                raise Busy
            state.active = event.seq
            state.offering = selected

        try:
            question = task.request if task else event.text.strip()
            exchange = None
            if self.memory and event.kind == "question" and not self.room_participation:
                exchange = Exchange(
                    event.session, event.visit, event.seq, wall, question
                )
            # A proactive prompt considers a single update. Direct requests can
            # resolve references against the household independently of history.
            relevant = ((selected,) if selected else ()) if cue else updates
            facts = [item.context() for item in relevant]
            if slot:
                reply, proposal, activity = say(slot.line), None, ""
            else:
                reply, proposal, activity = self._respond(
                    event,
                    state,
                    question,
                    conversation,
                    task,
                    cue,
                    alert,
                    wall,
                    facts,
                    exchange,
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
                if slot and not self.schedule.current(slot, self.wall()):
                    return envelope
                if alert and alert.until <= self.wall():
                    return envelope
                if selected and not self.household.current(selected, self.clock()):
                    return envelope
                if cue and (
                    reply.get("assessment") != "wait" or event.signal != "appeared"
                ):
                    state.opening = None
                if reply["speech"] or reply.get("face"):
                    joined = reply.get("assessment") == "join"
                    lines = (
                        ["You: " + question]
                        if question and not joined and (not task or not task.heard)
                        else []
                    )
                    line = reply["speech"]
                    if exchange:
                        exchange.answer = line
                    if face := reply.get("face"):
                        parts = " ".join(
                            f"{key}={value}" for key, value in face.items()
                        )
                        line = f"[face {parts}] {line}".rstrip()
                    lines.append("Postie: " + line)
                    delivery = slot.receipt if slot else secrets.token_urlsafe()
                    kind = "reminder" if slot else "exchange"
                    if cue or joined:
                        kind = (
                            "greeting"
                            if reply.get("assessment") == "greet"
                            else "offer"
                        )
                    if not self.room_participation and (
                        event.microphone or kind == "offer"
                    ):
                        reply["listenSeconds"] = LISTEN_SECONDS
                    state.pending = Delivery(
                        delivery,
                        lines,
                        alert.key if alert else None,
                        selected,
                        self.clock() + 60,
                        kind=kind,
                        activity=activity,
                        listen_seconds=reply.get("listenSeconds", 0),
                        exchange=exchange if reply["speech"] else None,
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
                elif event.microphone and self.room_participation:
                    if reply.get("assessment") in ("other", "uncertain"):
                        state.room[-1].audience = reply["assessment"]
                elif cue:
                    if activity:
                        state.recent.append((self.clock(), "observation", activity))
                    key = alert.key if alert else selected.fact if selected else None
                    if key is not None:
                        if reply.get("assessment") == "skip":
                            state.handled.add(key)
                        else:
                            state.deferred.add(key)
                return {**envelope, "reply": reply}
        finally:
            with self.lock:
                if state.active == event.seq:
                    state.active = 0
                    state.offering = None
                self.slots.release()

    def _respond(
        self,
        event,
        state,
        question,
        conversation,
        task,
        cue,
        alert,
        wall,
        facts,
        exchange,
    ):
        if task:
            outcome = task.finish(event, wall)
            if outcome is not None:
                return outcome, None, ""
        # A completed read can unlock a different action on this same request.
        actions = available(event.actions) if not cue else {}
        if task:
            actions.pop(task.plan.operation, None)
        context = {
            "kind": "arrival" if cue else "question",
            **conversation,
            "message": question,
            "localTime": wall.isoformat(timespec="seconds"),
            "deviceActions": tuple(actions),
            # Only questions need the full agenda. An opportunity can have one
            # selected event or update. A glance cannot reopen the whole schedule.
            **({} if cue else device_context(event, wall)),
        }
        if event.expressions:
            context["expressions"] = True
        if event.speaker and not cue:
            context["homeActions"] = tuple(SKILLS)
            with self.lock:
                context["pendingSpeech"] = self.schedule.upcoming(wall)
        if facts:
            context["household_updates"] = facts
        if cue:
            context["cue"] = cue
            context["facing"] = event.facing
            with self.lock:
                now = self.clock()
                if state.opening and cue in ("arrival", "lookBack"):
                    context["arrivalHistory"] = state.opening
                context["recentActivity"] = [
                    {"secondsAgo": max(0, int(now - at)), "kind": kind, "note": note}
                    for at, kind, note in state.recent
                ]
        elif event.microphone:
            context["microphone"] = True
            context["facing"] = event.facing if event.image else None
        if alert:
            context.update(alert.context)
        if exchange:
            context["chatTypes"] = self.memory.types
        decision = self.brain.decide(context, event.image)
        activity = decision.get("activity", "")
        activity = activity.strip()[:240] if isinstance(activity, str) else ""
        if event.microphone and decision.get("addressee") != "postie":
            audience = decision.get("addressee")
            # A useful contribution to the room never authorizes an action.
            if (
                self.room_participation
                and audience == "join"
                and decision.get("skill") == "none"
            ):
                line = decision["speech"].strip()[:600]
                if line:
                    reply = {**say(line, decision["mood"]), "assessment": "join"}
                    return reply, None, activity
            if audience != "other":
                audience = "uncertain"
            return {**say(""), "assessment": audience}, None, ""
        if exchange:
            if isinstance(decision.get("mentions"), list):
                exchange.mentions = decision["mentions"]
            if decision.get("skill") == "recall":
                return self._recall(event, state, context, decision), None, activity
        face = expression(decision.get("face")) if event.expressions else None
        if cue:
            initiative = decision.get("initiative", "wait")
            if initiative == "greet" and "arrivalHistory" not in context:
                initiative = "skip"
            line = (
                decision["speech"].strip()[:600]
                if initiative in ("speak", "greet")
                else ""
            )
            reply = {**say(line, decision["mood"]), "assessment": initiative}
            if line and face:
                reply["face"] = face
            return reply, None, activity
        skill = decision.get("skill", "none")
        if skill in context.get("homeActions", ()):
            with self.lock:
                self._current(event, state)
            prepared = plan(decision, wall, event, self.schedule.lookup)
            with self.lock:
                self._current(event, state)
                return self.schedule.commit(prepared, self.wall()), None, activity
        if skill == "service":
            with self.lock:
                self._current(event, state)
            return (
                self.service(question, context["recent_dialogue"], facts),
                None,
                activity,
            )
        if skill != "none":
            if skill not in actions:
                return say("That operation isn’t available here."), None, activity
            prepared = actions[skill].prepare(decision, wall, event)
            if isinstance(prepared, Plan):
                return prepared.reply, Proposal(question, prepared), activity
            return prepared, None, activity
        speech = decision["speech"].strip()
        if not speech and not face:
            raise ValueError("Invalid model decision")
        reply = say(speech[:600], decision["mood"])
        if face:
            reply["face"] = face
        return reply, None, activity

    def _recall(self, event, state, context, decision):
        """A history lookup may answer a question. It cannot dispatch work."""
        with self.lock:
            self._current(event, state)
        evidence = self.memory.recall(
            decision.get("searchTerms", ""), decision.get("subjectType", "")
        )
        if evidence is None:
            return say("I couldn’t check our earlier conversations.")
        with self.lock:
            self._current(event, state)
        omit = {"chatTypes", "deviceActions", "homeActions", "microphone", "voiceEntry"}
        followup = {k: v for k, v in context.items() if k not in omit}
        answer = self.brain.decide({**followup, "pastExchanges": evidence}, None)
        if answer.get("skill") != "none" or not answer["speech"].strip():
            return say("I couldn’t find a clear answer in our conversations.")
        return say(answer["speech"].strip()[:600], answer["mood"])
