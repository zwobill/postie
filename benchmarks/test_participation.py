"""Check the room comparison independently of hosted language quality."""

import json
import unittest

from participation_trial import DATA, assess, cases


class ParticipationTests(unittest.TestCase):
    def test_matched_followups_and_room_opportunities(self):
        rows = list(cases(json.loads(DATA.read_text())))
        self.assertEqual(len(rows), 32)
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertEqual(sum(r["want"] == "speak" for r in rows), 14)
        for topic in {r["topic"] for r in rows if "topic" in r}:
            group = {r["group"]: r for r in rows if r.get("topic") == topic}
            direct, side = group["direct"], group["side"]
            for key in ("text", "reply", "request", "delay"):
                self.assertEqual(direct[key], side[key])
            self.assertIsNone(direct["aside"])
            self.assertTrue(side["aside"])
            self.assertEqual(group["stale"]["aside"], group["resume"]["aside"])
            self.assertEqual(group["stale"]["delay"], group["resume"]["delay"])
            self.assertEqual(
                [group[k]["want"] for k in ("direct", "side", "stale", "resume")],
                ["speak", "quiet", "quiet", "speak"],
            )

    def test_error_gesture_and_missing_delivery_are_never_correct_silence_or_help(self):
        row = {
            "errors": [],
            "pending": [],
            "services": [],
            "calls": [],
            "face": None,
            "speech": "",
            "receipt": None,
        }
        self.assertEqual(assess("quiet", row), "quiet")
        self.assertEqual(assess("speak", row), "missed")
        for key in ("errors", "pending", "services", "calls"):
            self.assertEqual(assess("quiet", {**row, key: ["unexpected"]}), "error")
        self.assertEqual(
            assess("quiet", {**row, "face": {"mouth": "smile"}}), "interruption"
        )
        spoken = {**row, "speech": "Twenty-four."}
        self.assertEqual(assess("speak", spoken), "missed")
        spoken["receipt"] = "simulated"
        self.assertEqual(assess("quiet", spoken), "interruption")
        self.assertEqual(assess("speak", spoken), "response")
