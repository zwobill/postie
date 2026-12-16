"""H3 invariants. Validate paired evidence, error handling and actual readback."""

import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path

from household_score import DATA, assess, load, score
from household_trial import run
from review_household import audit, collisions, timeline


class HouseholdTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.checks = load()
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            run(False, False, 42)
        cls.rows = {
            row["id"]: row
            for line in sink.getvalue().splitlines()
            if line.startswith("POSTIE_CASE ")
            for row in [json.loads(line.split(" ", 1)[1])]
        }

    def scored(self, rows):
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            report = {"compare": False, "live": False, "rows": rows}
            success = score(report, Path(tmp))
        return success, report["household"]["current"]

    def test_full_replay_exercises_the_handler_and_matches_the_key(self):
        self.assertEqual(set(self.rows), set(self.cases))
        tapes = json.loads((DATA / "replay.json").read_text())
        self.assertEqual(set(tapes), set(self.cases))
        for key, case in self.cases.items():
            self.assertEqual(len(case["steps"]), len(tapes[key]))
            for t in self.rows[key]["trace"]:
                self.assertNotIn("require", t["input"] or {})
                self.assertFalse(t["hosted"])
        ok, metrics = self.scored(copy.deepcopy(list(self.rows.values())))
        self.assertTrue(ok)
        self.assertEqual(metrics["calls"], 0)
        self.assertTrue(all(metrics["families"].values()))
        self.assertEqual(sum(m["total"] for m in metrics["modes"].values()), 64)

    def test_direct_questions_never_prime_the_opportunity(self):
        for family, variants in (
            ("garden", ("wanted", "handled")),
            ("cello", ("requested", "withdrawn")),
        ):
            positive, negative = [
                self.cases[f"{family}/{v}-spontaneous"] for v in variants
            ]
            self.assertEqual(positive["steps"], negative["steps"])
            for variant in variants:
                p = self.cases[f"{family}/{variant}-prompted"]
                s = self.cases[f"{family}/{variant}-spontaneous"]
                self.assertEqual(p["setup"], s["setup"])
                self.assertTrue(p["steps"][0]["restart"])
                self.assertNotIn("ask", s["steps"][0])
                self.assertIn("update", s["steps"][0])

    def test_input_audit_separates_identical_evidence_from_same_expected_behavior(self):
        rows = copy.deepcopy([self.rows["lunch/ari"], self.rows["lunch/lee"]])
        same = {"message": "Which bag?"}
        for row in rows:
            row["trace"][0]["input"] = same.copy()
        self.assertEqual(len(collisions(rows, self.checks)), 1)
        rows[0]["trace"][0]["input"]["earlier"] = ["My usual bag is Neroli."]
        self.assertEqual(collisions(rows, self.checks), [])
        for row in rows:
            row["trace"][0]["input"] = same
        self.assertFalse(collisions(rows, {r["id"]: [{"mode": "quiet"}] for r in rows}))

    def test_correct_words_do_not_excuse_a_bad_effect_or_wrong_origin(self):
        key = "exhibition/north"
        t = self.rows[key]["trace"][0]
        for change, issue in [
            ({"queue": []}, "wrong_queue"),
            ({"queue": t["queue"] * 2}, "wrong_queue"),
            ({"queue": [[1646, t["queue"][0][1]]]}, "wrong_queue"),
            (
                {"routes": [["South Station", "Elm Museum", "driving", 1670]]},
                "wrong_route",
            ),
            ({"routes": t["routes"] * 2}, "wrong_route"),
            ({"receipt": False}, "wrong_delivery"),
            ({"services": 1}, "unsolicited_service"),
            ({"renders": []}, "render_mismatch"),
        ]:
            with self.subTest(change=change):
                self.assertIn(issue, assess(self.checks[key][0], {**t, **change}))

    def test_silence_is_not_a_timeout_and_wrong_speech_is_not_help(self):
        key = "garden/handled-spontaneous"
        quiet = self.rows[key]["trace"][0]
        check = self.checks[key][0]
        self.assertIn(
            "transport_or_protocol",
            assess(check, {**quiet, "http": [["observation", 504]]}),
        )
        help_key = "garden/wanted-spontaneous"
        spoken = self.rows[help_key]["trace"][0]
        self.assertIn("interruption", assess(check, spoken))
        self.assertIn("missed_help", assess(self.checks[help_key][0], quiet))
        self.assertIn(
            "missed_help",
            assess(
                self.checks[help_key][0],
                {**spoken, "speech": "Sure.", "renders": ["Sure."]},
            ),
        )

    def test_unrelated_stale_row_fails_state_but_not_successful_speech(self):
        key = "cancel/violin"
        actual = self.rows[key]["trace"][1]
        check = self.checks[key][1]
        self.assertEqual(
            assess(check, {**actual, "queue": [[1560, "Violin"]]}), ["wrong_queue"]
        )
        self.assertIn("missed_help", assess(check, {**actual, "receipt": False}))

    def test_restart_preserves_interrupted_reminder_but_receipt_consumes_it(self):
        again = self.rows["receipt/interrupted"]["trace"]
        self.assertEqual([t["receipt"] for t in again], [False, False, True, False])
        self.assertEqual([len(t["queue"]) for t in again], [1, 1, 0, 0])
        self.assertTrue(
            all(not t["queue"] for t in self.rows["receipt/delivered"]["trace"])
        )

    def test_wrong_variant_poisoning_and_partial_cohorts_fail(self):
        rows = copy.deepcopy(list(self.rows.values()))
        for cohort in [rows[:-1], rows + [rows[0]]]:
            with self.assertRaises(ValueError):
                self.scored(cohort)
        next(r for r in rows if r["id"] == "cancel/dentist")["trace"][0]["queue"] = [
            [1560, "Dentist"]
        ]
        passed, metrics = self.scored(rows)
        self.assertFalse(passed)
        self.assertFalse(metrics["families"]["cancel"])
        self.assertEqual(metrics["errors"]["wrong_queue"], 1)

    def test_review_hides_condition_and_audit_preserves_failures(self):
        a = copy.deepcopy(self.rows["orders/glaze"])
        a["passed"] = False
        b = {**a, "arm": "archive", "passed": True}
        self.assertNotIn(a["id"], timeline(self.cases[a["id"]], a))
        self.assertEqual(
            audit([a, b], self.checks)["paired_branches"], {"archive_only": 1}
        )
        b["errors"] = ["failed"]
        self.assertEqual(
            audit([a, b], self.checks)["paired_branches"], {"error_either_arm": 1}
        )

    def test_whole_day_changes_only_the_preference_and_never_scripts_setup(self):
        day = DATA.with_name("household-day-v1")
        cases, checks = load(day)
        a, b = cases.values()
        self.assertFalse(a["setup"] or b["setup"])
        self.assertEqual(
            [
                i
                for i, (x, y) in enumerate(zip(a["steps"], b["steps"], strict=True))
                if x != y
            ],
            [2],
        )
        self.assertNotEqual(checks[a["id"]][4]["mode"], checks[b["id"]][4]["mode"])
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            run(False, False, 42, day)
        rows = [
            json.loads(line.split(" ", 1)[1])
            for line in sink.getvalue().splitlines()
            if line.startswith("POSTIE_CASE ")
        ]
        self.assertEqual(len(rows), 2)
        for row in rows:
            for expected, t in zip(checks[row["id"]], row["trace"], strict=True):
                self.assertFalse(assess(expected, t))
            self.assertEqual(
                [len(t["queue"]) for t in row["trace"]], [1, 2, 2, 1, 1, 1, 1, 0, 0, 0]
            )
            self.assertFalse(row["trace"][4]["input"]["recent_dialogue"])

    def test_interrupted_options_never_reach_context_and_agenda_is_not_replayed(self):
        t = self.rows["order/unheard"]["trace"][0]
        self.assertFalse(t["input"]["recent_dialogue"])
        original = self.rows["order/wheels"]["trace"][0]
        self.assertIn("bicycle or the piano", original["input"]["recent_dialogue"][-1])
        for k in ("revision/moved", "revision/unchanged"):
            trail = self.rows[k]["trace"]
            self.assertEqual(
                [t["accepted"] for t in trail], [True, k.endswith("moved"), False]
            )
            self.assertIsNone(trail[-1]["input"])
