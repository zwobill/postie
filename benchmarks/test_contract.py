"""Regression tests for evidence, isolation and opt-in hosted inference."""

import ast
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import run
from history_trial import fixture


class BoundaryTests(unittest.TestCase):
    def test_app_imports_from_its_own_resource_directory(self):
        root = run.ROOT.parent
        home = root / "Home"
        project = (root / "iOS/project.yml").read_text()
        bundle = (root / "iOS/Postie.xcodeproj/project.pbxproj").read_text()
        scripts = set(re.findall(r"path: ../Home/(\S+\.py)", project))
        self.assertTrue(
            {
                "server.py",
                "hermes_service.py",
                "gemini.py",
                "core.py",
                "events.py",
            }
            <= scripts
        )
        runtime = {p.name for p in home.glob("*.py") if not p.name.startswith("test_")}
        self.assertEqual(scripts, runtime)
        self.assertEqual(set(re.findall(r"(\w+\.py) in Resources", bundle)), scripts)
        for spec in (project, bundle):
            self.assertNotIn("benchmarks/", spec)
            self.assertNotIn(".agents/", spec)
        # Runtime entry points must also work with no checkout, uv project or fixtures.
        with tempfile.TemporaryDirectory() as tmp:
            for script in scripts:
                (Path(tmp) / script).write_bytes((home / script).read_bytes())
            subprocess.run(
                [
                    sys.executable,
                    "-IS",
                    "-c",
                    "import sys; sys.path.insert(0,'.'); import server, hermes_service",
                ],
                cwd=tmp,
                check=True,
            )

    def test_home_contains_no_benchmark_workers_or_corpora(self):
        home = run.ROOT.parent / "Home"
        for path in home.rglob("*"):
            if not path.is_file() or any(
                part.startswith(".") for part in path.relative_to(home).parts
            ):
                continue
            if path.suffix == ".py" and not path.name.startswith("test_"):
                for node in ast.walk(ast.parse(path.read_text())):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            self.assertNotEqual(alias.name.split(".")[0], "benchmarks")
                    if isinstance(node, ast.ImportFrom):
                        self.assertNotEqual(
                            (node.module or "").split(".")[0], "benchmarks"
                        )
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        self.assertNotIn("benchmarks", Path(node.value).parts)
            self.assertNotIn(path.name, {"SKILL.md", "examples.yaml", "lessons.yaml"})


class RunnerTests(unittest.TestCase):
    def test_reuse_cannot_lose_a_previously_correct_near_miss(self):
        prior = {"task": {"winner": "current", "current": [True, False, True]}}
        self.assertTrue(run.retained(prior, {"task": {"baseline": [True, True, True]}}))
        self.assertFalse(
            run.retained(prior, {"task": {"baseline": [True, True, False]}})
        )

    def test_inputs_repeat_by_seed(self):
        self.assertEqual(fixture(51), fixture(51))
        self.assertNotEqual(fixture(51), fixture(52))
        self.assertEqual(len(fixture(51)[0].splitlines()), 1000)

    def test_live_only_never_runs_by_default(self):
        for suite in run.LIVE_ONLY:
            with (
                self.subTest(suite=suite),
                patch.object(sys, "argv", ["run.py", suite]),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as error,
            ):
                run.main()
            self.assertEqual(error.exception.code, 2)

    def test_missing_evidence_is_not_a_pass(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(sys, "argv", ["run.py", "history", "--live"]),
            patch.object(run.tempfile, "mkdtemp", return_value=tmp),
            patch.object(
                run, "commands", return_value=[[sys.executable, "-c", "pass"]]
            ),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertNotEqual(run.main(), 0)
            report = json.loads((Path(tmp) / "report.json").read_text())
            self.assertEqual(report["status"], "incomplete")

    def test_failure_is_preserved_even_with_a_successful_row(self):
        argv = ["run.py", "history", "--live"]
        child = "print('POSTIE_CASE {\\\"passed\\\":true}'); raise SystemExit(4)"
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(sys, "argv", argv),
            patch.object(run.tempfile, "mkdtemp", return_value=tmp),
            patch.object(run, "commands", return_value=[[sys.executable, "-c", child]]),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(run.main(), 4)
            report = json.loads((Path(tmp) / "report.json").read_text())
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["rows"], [{"passed": True}])
