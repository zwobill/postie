"""Optional shared conversation archive. Only Home selects the audience."""

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from importlib.resources import files

from blackbox_memory.ontology import load_ontology
from blackbox_memory.ontology.rdf import CONCEPTS, Request, S, message_graph
from blackbox_memory.storage import Store
from rdflib import Graph, URIRef
from rdflib.namespace import RDFS


class ChatMemory:
    """Serialize journal, graph and read jobs off Home's control path."""

    types = sorted(str(iri).removeprefix(str(S)) for iri in CONCEPTS)

    def __init__(self, path, *, actor="household"):
        profile = load_ontology(
            files("blackbox_memory").joinpath("messages.yaml").read_text()
        )
        vocabulary = Graph().parse(data=profile["vocabulary"], format="turtle")
        self.parents = {
            name: set(vocabulary.transitive_objects(S[name], RDFS.subClassOf))
            for name in self.types
        }
        self.store = Store(f"sqlite:///{path}", workspace="postie")
        self.actor = actor
        self.reader = self.store.reader(actor)
        self.build = self.store.install(profile, profile="default", pipeline="postie@1")
        if not self.store.is_active(self.build):
            self.store.close()
            raise ValueError("Chat profile changed. Replay and activate before use.")
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="chat")
        self.worker.submit(self._index)

    def close(self):
        self.worker.shutdown()
        self.store.close()

    def remember(self, exchange):
        self.worker.submit(self._index, exchange)

    def _index(self, exchange=None):
        try:
            if exchange:
                self.store.append(self._events(exchange))
            # Resume any committed work left by a restart.
            while self.store.process_one(self.build, self):
                pass
        except Exception as exc:  # noqa: BLE001
            print("Chat indexing failed", type(exc).__name__, flush=True)

    def _events(self, exchange):
        # Never persist bearer tokens, pairing codes, media or the device agenda.
        key = json.dumps([self.actor, exchange.session, exchange.visit])
        visit = hashlib.sha256(key.encode()).hexdigest()
        base = f"{visit}/{exchange.seq}"
        events = []
        for role, kind, text in (
            ("user", "accepted", exchange.question),
            ("assistant", "generated", exchange.answer),
            ("receipt", "delivered", ""),
        ):
            topics = []
            for item in exchange.mentions[:8]:
                if not isinstance(item, dict) or item.get("type") not in self.types:
                    continue
                name = item.get("name")
                if isinstance(name, str) and name.strip() and name in text:
                    topics.append([item["type"], name])
            events.append(
                {
                    "event_id": f"{base}/{role}",
                    "user_id": self.actor,
                    "session_id": visit,
                    "task_id": "",
                    "event_type": f"message.{kind}",
                    "timestamp_ns": int(exchange.when.timestamp() * 1_000_000_000),
                    "content": text,
                    "attributes": {"mentions": topics},
                    "ref": f"{base}/assistant" if role == "receipt" else "",
                    "trace_id": "",
                    "span_id": "",
                    "signal": "log",
                }
            )
        return events

    def process(self, event, existing, ontology):
        """Blackbox validates each typed mention against the original message."""
        if event["event_type"] == "message.delivered":
            return []
        topics = [(S[k], name) for k, name in event["attributes"]["mentions"]]
        return [Request(message_graph(URIRef(event["speaker_iri"]), event, topics))]

    def recall(self, query, kind):
        # Queue behind earlier receipts, but never hold up a conversation on a backlog.
        job = self.worker.submit(self._search, query, kind)
        try:
            return job.result(timeout=0.5)
        except Exception as exc:  # noqa: BLE001
            job.cancel()
            print("Chat lookup failed", type(exc).__name__, flush=True)
            return None

    def _matches(self, query, kind):
        terms = set(re.findall(r"\w+", query.casefold()))
        options = {"query": query} if terms else {"types": [str(S[kind])]}
        page = self.reader.recall(self.actor, limit=16, **options)
        matches = {}
        for hit in page["items"]:
            source = self.reader.get(hit["value"], self.actor)
            topics = source["attributes"]["mentions"]
            # A sender can be a Person and every Message is a CreativeWork.
            # Only subjects linked by schema:mentions count for type searches.
            subject = kind in self.types and any(
                S[kind] in self.parents[t] for t, _ in topics
            )
            words = set(re.findall(r"\w+", source["content"].casefold()))
            overlap = len(terms & words)
            if not overlap and (terms or not subject):
                continue
            named = any(name.casefold() in query.casefold() for _, name in topics)
            base, role = source["id"].rsplit("/", 1)
            score = (overlap, named, subject, source["commit"])
            if base not in matches or score > matches[base][0]:
                matches[base] = (score, source, role)
        return sorted(matches.items(), key=lambda pair: pair[1][0], reverse=True)

    def _search(self, query, kind):
        query = query.strip()[:240]
        matches = self._matches(query, kind) if re.search(r"\w", query) else []
        # Fall back to typed evidence even when there is no word in common.
        # Do not pad a specific hit with unrelated instances of the same class.
        if not matches and kind in self.types:
            matches = self._matches("", kind)
        selected = []
        remaining = 4800
        for base, (_, source, role) in matches:
            # Each batch is contiguous. Require both visible messages and
            # Blackbox's own matching-receipt check, including on later reads.
            end = source["commit"] + (2 if role == "user" else 1)
            pair = self.reader.history(
                source["session_id"], self.actor, limit=2, before=end
            )["items"]
            if [row["id"] for row in pair] != [f"{base}/user", f"{base}/assistant"]:
                continue
            user, answer = (row["content"] for row in pair)
            size = len(user) + len(answer)
            if size > remaining:
                continue
            remaining -= size
            when = datetime.fromtimestamp(source["timestamp_ns"] / 1e9, UTC)
            selected.append(
                (end, {"when": when.isoformat(), "user": user, "assistant": answer})
            )
            if len(selected) == 4:
                break
        return [turn for _, turn in sorted(selected)]
