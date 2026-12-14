"""Protect the dataset and demonstrate that plausible speech alone cannot pass."""

import json
import unittest

from home_trial import DATA, assess


class EpisodeTests(unittest.TestCase):
    def test_v1_membership_and_replay_partition(self):
        cases = json.loads((DATA / "episodes.json").read_text())
        tapes = json.loads((DATA / "replay.json").read_text())
        self.assertEqual(len(cases), 30)
        self.assertEqual(len({c["id"] for c in cases}), 30)
        self.assertEqual(set(tapes), {c["id"] for c in cases if not c.get("live_only")})
        for case in cases:
            self.assertTrue(case["steps"])
            for step in case["steps"]:
                if "advance" in step:
                    self.assertGreater(step["advance"], 0)
                else:
                    self.assertIn("kind", step["send"])
                    self.assertIn(
                        step["expect"]["output"],
                        {"quiet", "reply", "card", "command", "reject"},
                    )

    def test_tool_name_wrong_branch_and_hidden_side_effect(self):
        expected = {
            "output": "reply",
            "skill": "beacon",
            "calls": ["parcel south"],
            "contains": ["7193"],
        }
        body = {"reply": {"speech": "7193", "delivery": "id"}}
        for calls, viewed in [
            ([], ["beacon"]),
            (["parcel north"], ["beacon"]),
            (["parcel south"], []),
            (["parcel south", "library"], ["beacon"]),
        ]:
            self.assertTrue(assess(expected, 200, body, [], calls, viewed))
        self.assertFalse(assess(expected, 200, body, [], ["parcel south"], ["beacon"]))

    def test_no_false_success_from_echoed_question_or_incorrect_command(self):
        ctx = {"message": "Tell me about tea", "recent_dialogue": []}
        self.assertTrue(
            assess(
                {"output": "reply", "context": ["tea"]},
                200,
                {"reply": {"speech": "tea", "delivery": "id"}},
                [ctx],
                [],
                [],
            )
        )
        self.assertTrue(
            assess(
                {"output": "command", "title": "A"},
                200,
                {"command": {"id": "x", "title": "B"}},
                [],
                [],
                [],
            )
        )
        self.assertTrue(assess({"output": "quiet"}, 400, {}, [], [], []))
