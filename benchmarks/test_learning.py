"""Exercise selection independently of the hosted agent."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from topics.learn import ROOT, check_skill, improves, learn, load_selected


def case(event):
    return {"event": event, "expected": ["skip", ""]}


class LearningTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "round"
        self.lessons = {
            name: {
                "lesson": case("example"),
                "correction": "Drop duplicates",
                "unseen": [case("withheld")],
            }
            for name in ("restock", "library")
        }
        self.original = {
            n: (ROOT / n / "SKILL.md").read_text() for n in [*self.lessons, "improve"]
        }
        self.edits = []
        self.tie = False

    def agent(self, request):
        skills = request["skills"]
        if name := request.get("edit"):
            self.assertNotIn("withheld", json.dumps(request))
            self.assertNotIn("expected", json.dumps(request))
            self.edits.append(name)
            self.assertEqual(skills[name], self.original[name])
            improved = skills["improve"] != self.original["improve"]
            suffix = "better" if improved else "changed"
            return {"model": "fixed", "candidate": skills[name] + suffix}
        (name,) = request["packs"]
        passed = skills[name] != self.original[name] and (
            self.tie
            or name == "restock"
            or request["turn"]["event"] == "example"
            or skills[name].endswith("better")
        )
        return {
            "model": "fixed",
            "viewed": [name],
            "decision": {"action": "skip" if passed else "defer", "value": ""},
        }

    def run_round(self, previous=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return learn(
                self.folder,
                self.lessons,
                {key: [] for key in self.lessons},
                self.agent,
                previous,
            )

    def test_editor_transfer_and_reuse(self):
        self.assertTrue(self.run_round()["editor_changed"])
        self.assertEqual(self.edits, ["restock", "improve", "library", "library"])
        selected = load_selected(self.folder, ["library"])
        self.assertEqual(selected, {"library": self.original["library"] + "better"})
        previous = self.folder
        self.folder = previous.with_name("next")
        self.edits.clear()
        self.assertFalse(self.run_round(previous)["editor_changed"])
        self.assertEqual(self.edits, [])
        self.assertEqual(
            load_selected(previous, self.original),
            load_selected(self.folder, self.original),
        )

    def test_reject_repeated_teaching_case_before_any_inference(self):
        self.lessons["library"]["unseen"] = [case("example")]
        with self.assertRaises(ValueError):
            self.run_round()
        self.assertFalse(self.folder.exists())

    def test_same_text_cannot_win_by_sampling_noise(self):
        def unchanged(request):
            result = self.agent(request)
            if request.get("edit"):
                result["candidate"] = self.original[request["edit"]]
            elif self.edits:
                result["decision"]["action"] = "skip"
            return result

        with contextlib.redirect_stdout(io.StringIO()):
            scores = learn(
                self.folder, self.lessons, {k: [] for k in self.lessons}, unchanged
            )
        self.assertEqual(scores["restock"]["winner"], "baseline")
        self.assertFalse(scores["editor_changed"])

    def test_tie_keeps_original_editor(self):
        self.tie = True
        report = self.run_round()
        self.assertFalse(report["editor_changed"])
        self.assertEqual(report["library"]["winner"], "current")

    def test_reject_overfit_and_regression(self):
        self.assertFalse(improves([False, False], [True, False]))
        self.assertFalse(improves([False, False], [False, True]))
        self.assertFalse(
            improves([False, True, False, False], [True, False, True, True])
        )

    def test_reject_metadata_change(self):
        with self.assertRaises(ValueError):
            check_skill(self.original["library"], self.original["restock"])

    def test_interrupted_round_cannot_replace_selection(self):
        attempt = self.agent

        def interrupted(request):
            if request.get("edit") == "improve":
                raise TimeoutError
            return attempt(request)

        self.agent = interrupted
        with self.assertRaises(TimeoutError):
            self.run_round()
        self.assertFalse((self.folder / "selected.json").exists())
        with self.assertRaises(FileExistsError):
            self.run_round()
