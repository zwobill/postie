"""A prompt comparison must use the same data and preserve the decision contract."""

import contextlib
import io
import json
import unittest
from unittest.mock import patch

from topic_trial.short_prompt import MODEL, freehand, inline_task


class PromptTest(unittest.TestCase):
    def setUp(self):
        self.request = {
            "packs": ["restock"],
            "history": ["We buy jasmine tea."],
            "turn": {"event": {"summary": "Tea is empty."}},
            "skills": {"restock": "---\nname: restock\n---\nA revised procedure."},
            "expected": "Never send the answer key",
        }
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_reuse_selected_body_without_answer_key(self):
        task = inline_task(self.request)
        instructions, data = task.rsplit("\n\n", 1)
        self.assertIn("A revised procedure.", instructions)
        self.assertNotIn("name: restock", instructions)
        self.assertNotIn("Never send the answer key", task)
        self.assertEqual(
            json.loads(data), {k: self.request[k] for k in ("history", "turn")}
        )

    @patch("topic_trial.short_prompt.subprocess.run")
    def test_single_call_with_no_tools(self, run):
        decision = {"action": "defer", "value": "jasmine tea"}
        result = {
            "type": "result",
            "model": MODEL,
            "usage": {"model_calls": 1, "tool_calls": 0},
            "summary": json.dumps(decision),
        }
        run.return_value.stdout = json.dumps(result)
        self.assertEqual(freehand(self.request)["decision"], decision)
        self.assertEqual(run.call_args.kwargs["input"], inline_task(self.request))
        run.return_value.stdout = '{"type":"tool_start"}\n' + json.dumps(result)
        with self.assertRaises(RuntimeError):
            freehand(self.request)
        result["usage"]["model_calls"] = 2
        run.return_value.stdout = json.dumps(result)
        with self.assertRaises(RuntimeError):
            freehand(self.request)
