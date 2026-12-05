"""Unit tests for agent context, planner, and tool schemas."""

import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pocketdev.agent.context import ContextManager
from pocketdev.agent.planner import Planner
from pocketdev.providers.models import get_all_tools, get_tool_schema


class TestContext(unittest.TestCase):
    def test_trim_under_limit(self):
        cm = ContextManager(max_tokens=100000)
        msgs = [{"role": "user", "content": "hello"}]
        out = cm.trim(msgs)
        self.assertEqual(len(out), 1)

    def test_trim_over_limit(self):
        cm = ContextManager(max_tokens=120)
        base = {"role": "system", "content": "sys"}
        msgs = [base] + [
            {"role": "user", "content": f"message number {i}"} for i in range(30)
        ]
        out = cm.trim(msgs)
        # System must be preserved
        self.assertEqual(out[0]["role"], "system")
        # Should have dropped older messages
        self.assertLess(len(out), len(msgs))
        # Should keep the most recent messages
        self.assertEqual(out[-1]["content"], "message number 29")


class TestPlanner(unittest.TestCase):
    def test_heuristic_plan(self):
        p = Planner()
        steps = p._heuristic_plan("Build a todo app", {})
        self.assertGreaterEqual(len(steps), 4)
        self.assertEqual(steps[0]["id"], 1)


class TestToolSchemas(unittest.TestCase):
    def test_all_tools_have_name(self):
        tools = get_all_tools()
        self.assertGreater(len(tools), 20)
        for t in tools:
            self.assertIn("function", t)
            self.assertIn("name", t["function"])

    def test_get_tool_schema(self):
        s = get_tool_schema("create_file")
        self.assertIsNotNone(s)
        self.assertEqual(s["function"]["name"], "create_file")
        self.assertIsNone(get_tool_schema("nonexistent"))


if __name__ == "__main__":
    unittest.main()
