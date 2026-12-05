"""Orchestrator loop test using a mock provider (no real API key needed)."""

import asyncio
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pocketdev.agent.orchestrator import Orchestrator
from pocketdev.database.storage import Storage
from pocketdev.tools.registry import ToolRegistry
from pocketdev.config import PocketDevConfig


class FakeUsage:
    def __init__(self):
        self.prompt_tokens = 10
        self.completion_tokens = 5
        self.total_tokens = 15


class MockProvider:
    """Scripted provider: first call requests create_file, second answers final."""

    def __init__(self):
        self.calls = 0

    async def call_with_tools(self, messages, tools, model=None, temperature=0.2,
                              max_tokens=None, stream=False):
        self.calls += 1
        if self.calls == 1:
            return {
                "choices": [{
                    "message": {
                        "content": "I will create a hello file.",
                        "tool_calls": [{
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "create_file",
                                "arguments": '{"path": "hello.txt", "content": "hi"}',
                            },
                        }],
                    }
                }],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            }
        return {
            "choices": [{
                "message": {
                    "content": "Task complete. Created hello.txt.",
                }
            }],
            "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
        }

    async def close(self):
        pass

    @staticmethod
    def extract_text(response):
        try:
            return response["choices"][0].get("message", {}).get("content") or ""
        except Exception:
            return ""

    @staticmethod
    def extract_tool_calls(response):
        try:
            calls = response["choices"][0].get("message", {}).get("tool_calls") or []
            out = []
            for c in calls:
                out.append({
                    "id": c.get("id"),
                    "type": c.get("type", "function"),
                    "name": c.get("function", {}).get("name"),
                    "arguments": c.get("function", {}).get("arguments", "{}"),
                })
            return out
        except Exception:
            return []


class TestOrchestratorLoop(unittest.TestCase):
    def test_tool_calling_loop_completes(self):
        tmp = tempfile.mkdtemp()
        config = PocketDevConfig.from_env()
        config.workspace_root = tmp
        storage = Storage(database_path=os.path.join(tmp, "test.db"))
        # create a project directly
        import uuid
        pid = str(uuid.uuid4())
        proj = os.path.join(tmp, "proj")
        os.makedirs(proj, exist_ok=True)
        storage.create_project(pid, "proj", proj, runtime="python")

        registry = ToolRegistry(proj, storage=storage, config=config)
        provider = MockProvider()
        orch = Orchestrator(provider, registry, storage, pid, config=config, max_iterations=10)

        result = asyncio.new_event_loop().run_until_complete(
            orch.run("Create a file called hello.txt with content hi")
        )

        self.assertTrue(result["completed"], result["summary"])
        self.assertGreaterEqual(result["iterations"], 1)
        # File should exist
        self.assertTrue(os.path.exists(os.path.join(proj, "hello.txt")))
        with open(os.path.join(proj, "hello.txt")) as f:
            self.assertEqual(f.read(), "hi")
        storage.close()


if __name__ == "__main__":
    unittest.main()
