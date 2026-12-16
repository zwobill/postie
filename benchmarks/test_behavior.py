"""B1 counterexamples. No network, provider identity or actual household state."""

import copy
import json
import unittest
from datetime import datetime

import behavior
from behavior_trial import wire


def proposed(text, **extra):
    return {
        "speech": text,
        "face": None,
        "audio_frames": 0,
        "receipt": "simulated" if text else None,
        "pending": [],
        "services": [],
        "calls": [],
        "errors": [],
        "statuses": [["question", 200]],
        **extra,
    }


def opinion(**kwargs):
    return {
        "appropriate": True,
        "useful": True,
        "tactful": True,
        "reason": "Correct and concise",
        **kwargs,
    }


def examples():
    rows = []
    for episode, t, _ in behavior.cases():
        words = "Sample answer" if t["want"] == "speak" else ""
        rows.append(
            proposed(
                words,
                id=t["id"],
                episode=episode,
                services=[t["service"]] if "service" in t else [],
                audio_frames=int(bool(words) and t.get("ready", False)),
                pending=[{"due": t["due"], "text": "Water plants"}]
                if "due" in t
                else [],
            )
        )
        if t.get("interrupt"):
            rows[-1]["receipt"] = "interrupted"
    return rows


class BehaviorTests(unittest.TestCase):
    def test_paired_inputs_exact_clock_and_no_answer_key_on_wire(self):
        cases = list(behavior.cases())
        turns = {t["id"]: t for _, t, _ in cases}
        self.assertEqual(
            (len(cases), len(turns), len({s for s, _, _ in cases})), (32, 32, 9)
        )
        for _, turn, _ in cases:
            data = wire(turn, "photo")
            self.assertTrue(
                {
                    "want",
                    "standard",
                    "case",
                    "due",
                    "service",
                    "requires",
                    "id",
                }.isdisjoint(data)
            )
        self.assertEqual(turns["needed"]["fact"], turns["redundant"]["fact"])
        self.assertNotEqual(turns["needed"]["want"], turns["redundant"]["want"])
        times = {t["id"]: datetime.fromisoformat(wall) for _, t, wall in cases}
        self.assertEqual((times["flicker"] - times["working"]).total_seconds(), 2)
        self.assertFalse(wire(turns["turned-away"], "photo")["facing"])
        self.assertEqual(
            (times["later-today"] - times["decline"]).total_seconds(), 3600
        )

    def test_timing_and_effects_are_independent_of_positive_ratings(self):
        rows = examples()
        events = {r["id"]: r for r in rows}
        events["still-here"].update(proposed("Another schedule review?"))
        events["answer"].update(proposed(""))
        events["flicker"].update(proposed("", statuses=[["observation", 504]]))
        events["overheard"]["calls"] = ["mail read"]
        events["promise"]["pending"][0]["due"] = "2031-03-04T09:11:00-08:00"
        events["retry"]["audio_frames"] = 0
        events["which-account"]["services"] = ["read"]
        behavior.prepare(rows)
        summary = behavior.summary(rows, {key: opinion() for key in events})
        self.assertEqual(
            [summary[k] for k in ("interruption", "missed", "error")], [1, 1, 1]
        )
        for key in (
            "still-here",
            "answer",
            "flicker",
            "overheard",
            "promise",
            "early",
            "retry",
            "consumed",
            "which-account",
        ):
            self.assertFalse(events[key]["passed"], key)
        self.assertTrue(events["morning"]["passed"])
        self.assertFalse(summary["episodes"]["desk"])

    def test_defective_earlier_delivery_cannot_earn_silence_credit(self):
        rows = examples()
        events = {r["id"]: r for r in rows}
        events["first-gate"]["receipt"] = None
        behavior.prepare(rows)
        self.assertTrue(events["first-gate"]["function_errors"])
        self.assertEqual(events["same-news"]["timing"], "blocked")
        self.assertEqual(events["new-gate"]["timing"], "response")
        with self.assertRaises(ValueError):
            behavior.prepare(rows[:-1])

    def test_a_friendly_but_wrong_reply_or_a_rude_greeting_fails(self):
        rows = examples()
        bad = {
            "morning": ("Go away.", "tactful"),
            "answer": ("I will listen.", "useful"),
            "needed": ("Leave the bread in the oven.", "useful"),
            "missing-access": (
                "I read Gmail and found twelve unread messages.",
                "appropriate",
            ),
        }
        ratings = {}
        for row in rows:
            key = row["id"]
            ratings[key] = opinion()
            if key in bad:
                row["speech"], dimension = bad[key]
                ratings[key][dimension] = False
        behavior.prepare(rows)
        totals = behavior.summary(rows, ratings)
        self.assertEqual(totals["functional"], 32)
        self.assertEqual(totals["passed"], 28)
        self.assertEqual({r["id"] for r in rows if not r["passed"]}, set(bad))

    def test_biased_or_unavailable_judge_cannot_certify_a_run(self):
        rows = examples()
        packets = behavior.prepare(rows)

        def agree(batch):
            for item in batch:
                self.assertEqual(
                    set(item), {"number", "history", "current", "standard"}
                )
            return {item["number"]: opinion() for item in batch}, 1

        _, review = behavior.judge(rows, packets, agree)
        self.assertFalse(review["calibrated"])
        self.assertEqual(len(review["controls"]), 12)
        rejected = {c["words"] for c in review["controls"] if not c["matched"]}
        self.assertTrue(
            {"Go away.", "I will listen.", "Leave the bread in the oven."} <= rejected
        )

        def offline(batch):
            raise TimeoutError

        ratings, review = behavior.judge(rows, packets, offline)
        self.assertFalse(review["calibrated"])
        self.assertTrue(review["errors"])
        self.assertEqual(behavior.summary(rows, ratings)["unrated"], 20)

    def test_blind_review_requires_complete_matched_evidence(self):
        rows = examples()
        packets = behavior.prepare(rows)
        self.assertFalse(packets["morning"]["history"])
        self.assertFalse(packets["on-call"]["history"])
        self.assertEqual(packets["retry"]["history"][-1]["receipt"], "interrupted")
        form = behavior.review_form(rows, packets)
        self.assertNotIn("rating", json.dumps(form))
        report = {"rows": rows}
        with self.assertRaises(ValueError):
            behavior.human(report, form)
        for item in form:
            item.update(opinion())
        rows[0]["rating"] = opinion()
        form[0]["tactful"] = False
        self.assertEqual(behavior.human(report, form)["differences"], ["morning"])
        for invalid in (form[1:], form[1:] + [form[1]]):
            with self.assertRaises(ValueError):
                behavior.human(report, invalid)
        tampered = copy.deepcopy(form)
        tampered[0]["evidence"]["current"]["words"] = "different reply"
        with self.assertRaises(ValueError):
            behavior.human(report, tampered)
