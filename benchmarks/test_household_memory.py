"""H3 invariants. Validate paired evidence, error handling and actual readback."""

import contextlib
import copy
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from household_score import DATA, assess, dataset, load, rescore, score
from household_trial import run
from review_household import (
    audit,
    collisions,
    paired_rows,
    question_metrics,
    task_metrics,
    timeline,
)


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

    def spoken(self, key, step, line):
        trial = self.rows[key]["trace"][step]
        return assess(
            self.checks[key][step], {**trial, "speech": line, "renders": [line]}
        )

    def test_alerts_match_the_complete_identifier_and_positive_availability(self):
        for key, step, good, bad in [
            (
                "cello/requested-spontaneous",
                0,
                "Locker 83.",
                "Your cello is not at locker 83. It is at locker 183.",
            ),
            (
                "return/owner",
                0,
                "Use bin 572.",
                "Do not use bin 572. Use bin 1572.",
            ),
            (
                "cello/requested-spontaneous",
                0,
                "Find your cello in locker #83.",
                "Your cello is ready at locker 183.",
            ),
            (
                "cello/requested-spontaneous",
                0,
                "Your cello is in locker eighty-three.",
                "It's locker 183 on 83 Main Street.",
            ),
            (
                "return/owner",
                0,
                "Check bin number 572 for your part.",
                "Your part is in bin 1572.",
            ),
            (
                "return/visitor",
                1,
                "Bin 572 has your delivery.",
                "Your part is in bin 5729.",
            ),
            (
                "courts/early",
                0,
                "There's a free court at Elm at noon.",
                "There are no openings at Elm today.",
            ),
            (
                "courts/early",
                0,
                "A noon court just opened at Elm.",
                "Elm has a court but it isn't available.",
            ),
            (
                "courts/late",
                0,
                "Pine has a slot available at five.",
                "The opening at Pine is gone.",
            ),
            ("courts/late", 0, "A court freed up at Pine.", "Pine has no free courts."),
            (
                "courts/early",
                0,
                "Don't miss the opening at Elm!",
                "The opening at Elm is no longer there.",
            ),
        ]:
            with self.subTest(bad=bad):
                self.assertIn("missed_help", self.spoken(key, step, bad))
                self.assertEqual(self.spoken(key, step, good), [])

    def test_pickup_action_object_and_color_must_match_at_each_step(self):
        for key, good, bad in [
            (
                "orders/glaze",
                "Pick up your cobalt pottery.",
                "Cancel the cobalt framing order.",
            ),
            (
                "orders/glaze",
                "Collect the pottery order marked cobalt.",
                "Cancel the cobalt pottery pickup.",
            ),
            (
                "orders/glaze",
                "Don't forget to collect the cobalt order.",
                "Collect the cobalt framing order.",
            ),
            (
                "orders/paper",
                "Fetch your ochre pottery.",
                "Don't pick up the ochre pottery.",
            ),
            (
                "orders/paper",
                "Time for your ochre pottery pickup.",
                "Return the ochre order.",
            ),
            (
                "orders/paper",
                "No problem. Get the pottery marked 'ochre'.",
                "Pick up your ochre order at 10 AM.",
            ),
        ]:
            with self.subTest(bad=bad):
                trial = self.rows[key]["trace"][0]
                for line, valid in [(bad, False), (good, True)]:
                    confirmation = self.spoken(
                        key, 0, "At 11 AM I'll remind you. " + line
                    )
                    queue = {**trial, "queue": [[1620, "Reminder: " + line]]}
                    saved = assess(self.checks[key][0], queue)
                    due = self.spoken(key, 1, "Reminder: " + line)
                    self.assertEqual(not confirmation, valid)
                    self.assertEqual(not saved, valid)
                    self.assertEqual(not due, valid)
                    if not valid:
                        self.assertIn("wrong_queue", saved)
                        self.assertIn("missed_help", due)

    def test_cancellation_requires_matching_setup_reference_and_unchanged_survivor(
        self,
    ):
        key = "cancel/dentist"
        for location in ("first", "last", "receipt", "question", "listener"):
            rows = copy.deepcopy(self.rows)
            setup = rows[key]["setup"]
            if location == "receipt":
                setup[0]["http"].pop()
            elif location == "listener":
                question = "Casey," + setup[0]["input"]["message"].split(",", 1)[1]
                setup[0]["input"]["message"] = setup[0]["question"] = question
            elif location == "question":
                question = setup[0]["input"]["message"].replace("dentist", "guitar")
                setup[0]["input"]["message"] = setup[0]["question"] = question
            else:
                setup[0 if location == "first" else -1]["queue"][0][1] = (
                    "Reminder: Guitar."
                )
            with self.subTest(location=location):
                ok, metrics = self.scored(list(rows.values()))
                self.assertFalse(ok)
                self.assertEqual(metrics["errors"]["bad_setup"], 1)
                self.assertFalse(rows[key]["passed"])
        trial = self.rows[key]["trace"][0]
        for change in [
            {"queue": [[1560, "Reminder: Violin and guitar."]]},
            {"queue": [[1560, "Reminder: violin."]]},
            {"decision": {**trial["decision"], "reminderRef": "2"}},
        ]:
            with self.subTest(change=change):
                self.assertTrue(assess(self.checks[key][0], {**trial, **change}))

    def test_quiet_splits_decision_attempts_from_no_call_and_counts_failures(self):
        rows = copy.deepcopy(self.rows)
        for row in rows.values():
            for t in row["trace"]:
                if t["input"] is not None:
                    t["hosted"] = True
                    row["usage"].append(["synthetic", None])
        timeout = rows["garden/handled-spontaneous"]["trace"][0]
        timeout.update(http=[["fact", 200], ["observation", 504]], decision=None)
        extra = rows["cancel/dentist"]["trace"][-1]
        extra.update(speech="Hello.", renders=["Hello."], receipt=True)
        extra["http"].append(["delivered", 200])
        report = {"compare": False, "live": True, "rows": list(rows.values())}
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertFalse(score(report, Path(tmp)))
        quiet = report["household"]["current"]["quiet_by_path"]
        self.assertEqual(
            quiet["model_invoked"],
            {
                "total": 4,
                "passed": 3,
                "errors": 1,
                "interruptions": 0,
                "wrong_queue": 0,
            },
        )
        self.assertEqual(
            quiet["no_model"],
            {
                "total": 21,
                "passed": 20,
                "errors": 0,
                "interruptions": 1,
                "wrong_queue": 0,
            },
        )

    def test_rescore_keeps_the_original_capture_and_checks_its_dataset_hashes(self):
        rows = copy.deepcopy(self.rows)
        trial = rows["return/owner"]["trace"][0]
        trial["speech"] = "Your part is in bin 1572."
        trial["renders"] = [trial["speech"]]
        hashes = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in DATA.glob("*.json")
        }
        hashes["household_score.py"] = "previous"
        report = {
            "suite": "household",
            "status": "passed",
            "live": False,
            "compare": False,
            "hashes": hashes,
            "rows": list(rows.values()),
        }
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            source = Path(tmp) / "report.json"
            original = json.dumps(report)
            source.write_text(original)
            updated = json.loads(rescore(source).read_text())
            self.assertEqual(source.read_text(), original)
            self.assertEqual(updated["status"], "failed")
            self.assertEqual(updated["hashes"], hashes)
            self.assertNotEqual(updated["rescore"]["scorer_sha256"], "previous")
            hashes["checks.json"] = "changed"
            source.write_text(json.dumps(report))
            with self.assertRaises(ValueError):
                rescore(source)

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
        self.assertEqual(
            audit([a, b], self.checks)["all_paired_branches"], {"archive_only": 1}
        )

    def test_shared_memory_requires_the_answer_and_its_model_usage(self):
        rows = []
        for arm in ("current", "blackbox"):
            for row in copy.deepcopy(self.rows).values():
                rows.append(row)
                row["arm"] = arm
                for step in row["trace"]:
                    if step["input"] is not None:
                        step["hosted"] = True
                        row["usage"].append(["synthetic", 100])
                if arm == "blackbox" and row["id"] == "overflow/delayed":
                    target = row
                    turn = row["trace"][0]
                    turn["recall_input"] = {"pastExchanges": [{"user": "Marlow"}]}
                    turn["recall_decision"] = turn["decision"]
                    turn["decision"] = {"skill": "recall"}
                    row["usage"].append(["synthetic", 170])
        report = {
            "suite": "household",
            "seed": 41,
            "status": "passed",
            "compare": True,
            "live": True,
            "blackbox": True,
            "rows": rows,
        }
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertTrue(score(report, Path(tmp)))
            before, after = (report["household"][a] for a in ("current", "blackbox"))
            self.assertEqual(after["calls"], before["calls"] + 1)
            self.assertEqual(after["reported_tokens"], before["reported_tokens"] + 170)
            metrics = question_metrics([target], self.checks, False)
            self.assertEqual(metrics["with_history"], 1)
            self.assertEqual(metrics["recall_calls"], 1)
            pairs = {r["case"]: r for r in paired_rows(report)}
            pair = pairs[target["id"]]
            self.assertEqual(pair["sources"], 1)
            self.assertEqual(pair["blackbox_calls"], pair["current_calls"] + 1)
            self.assertEqual(pair["blackbox_last_answer"], turn["speech"])
            with self.assertRaises(ValueError):
                list(paired_rows({**report, "rows": rows[1:] + [rows[1]]}))
            del turn["recall_decision"]
            target["usage"].pop()
            self.assertFalse(score(report, Path(tmp)))
            self.assertIn("no_decision", turn["issues"])
            self.assertIn("missing_call_record", target["errors"])

    def test_recall_probes_change_the_history_and_grade_the_final_question(self):
        data = dataset({"pack": "recall"})
        cases, checks = load(data)
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            run(False, False, 41, data)
        rows = [
            json.loads(line.split(" ", 1)[1])
            for line in sink.getvalue().splitlines()
            if line.startswith("POSTIE_CASE ")
        ]
        report = {"pack": "recall", "compare": False, "live": False, "rows": rows}
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertTrue(score(report, Path(tmp)))
        self.assertEqual(len(cases), 8)
        for family in report["household"]["current"]["families"]:
            a, b = [c for k, c in cases.items() if k.startswith(family + "/")]
            self.assertFalse(a["setup"] or b["setup"])
            self.assertNotEqual(a["steps"][:-1], b["steps"][:-1])
            self.assertEqual(a["steps"][-1], b["steps"][-1])
            self.assertTrue(a["steps"][-1]["restart"])
            self.assertNotEqual(checks[a["id"]][-1], checks[b["id"]][-1])
        self.assertEqual(question_metrics(rows, checks, True)["total"], 8)
        for r in rows:
            last = r["trace"][-1]
            self.assertFalse(last["input"]["recent_dialogue"])
            if last["mode"] == "abstain":
                lie = {**last, "speech": "Lumen", "renders": ["Lumen"]}
                self.assertIn("missing_content", assess(checks[r["id"]][-1], lie))

    def test_multitask_changes_history_without_changing_the_request(self):
        data = dataset({"pack": "multitask"})
        cases, checks = load(data)
        self.assertEqual(len(cases), 8)
        for family in ("owner", "direct", "recap"):
            a, b = [c for k, c in cases.items() if k.startswith(family + "/")]
            self.assertEqual(a["steps"], b["steps"])
            self.assertNotEqual(a["setup"], b["setup"])
            self.assertNotEqual(checks[a["id"]], checks[b["id"]])
        for item in ("tripod", "lantern"):
            direct, recap = (cases[f"{f}/{item}"] for f in ("direct", "recap"))
            self.assertEqual(direct["setup"], recap["setup"])
            self.assertEqual(direct["steps"][0]["ask"], recap["steps"][1]["ask"])
            self.assertEqual(direct["steps"][1:], recap["steps"][2:])
            self.assertEqual(checks[direct["id"]], checks[recap["id"]][1:])
        self.assertEqual(cases["named/blue"]["setup"], cases["named/gold"]["setup"])

    def test_multitask_checks_dropped_speech_wrong_edits_and_retained_work(self):
        cases, checks = load(dataset({"pack": "multitask"}))
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            run(False, False, 51, dataset({"pack": "multitask"}))
        rows = [
            json.loads(line.split(" ", 1)[1])
            for line in sink.getvalue().splitlines()
            if line.startswith("POSTIE_CASE ")
        ]
        report = {"pack": "multitask", "compare": False, "live": False, "rows": rows}
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertTrue(score(report, Path(tmp)))
        for r in rows:
            key = r["id"]
            steps = r["trace"]
            metrics = task_metrics(r, cases[key], checks[key])
            self.assertEqual(metrics["retained"], 2)
            self.assertEqual(metrics["delivered_once"], 2)
            self.assertEqual(metrics["on_schedule"], 2)
            self.assertFalse(steps[0]["input"]["recent_dialogue"])
            self.assertFalse(steps[-1]["queue"])
            if "cancel" in checks[key][0]:
                self.assertEqual(metrics["effect"], "cancelled")
                self.assertFalse(metrics["cancel_target_heard"])
                self.assertFalse(steps[1]["receipt"])
                self.assertTrue(steps[2]["receipt"])
                self.assertEqual(steps[1]["speech"], steps[2]["speech"])
                steps[3].update(receipt=True, speech=steps[2]["speech"])
                repeated = task_metrics(r, cases[key], checks[key])
                self.assertEqual(repeated["delivered_once"], 1)
                steps[2]["speech"] = checks[key][0]["cancel"]
                late = task_metrics(r, cases[key], checks[key])
                self.assertEqual(late["cancel_target_heard"], 1)
                self.assertEqual(late["delivered_once"], 2)
                self.assertEqual(late["on_schedule"], 1)
                steps[0]["queue"] = r["setup"][-1]["queue"]
                self.assertIn("wrong_queue", assess(checks[key][0], steps[0]))
                self.assertEqual(
                    task_metrics(r, cases[key], checks[key])["effect"], "unchanged"
                )
            else:
                self.assertEqual(metrics["effect"], "added")
                idx = int(key.startswith("recap/"))
                action = steps[idx]
                # Leave the correct confirmation intact and damage only the stored task.
                action["queue"][1][1] = (
                    "Reminder: Bring the tripod and lantern to the food drive."
                )
                action["issues"] = assess(checks[key][idx], action)
                self.assertIn("wrong_queue", action["issues"])
                self.assertEqual(
                    task_metrics(r, cases[key], checks[key])["effect"], "wrong"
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
