"""Testing tools: auto-detect and run project test suites."""

from __future__ import annotations

import asyncio
import os
import sys
import time
from typing import Optional

from .base import Tool, ToolResult


class TestingTools(Tool):
    """Run a project's test suite, auto-detecting the test framework."""

    name = "testing"
    description = "Run tests (pytest for Python, npm test for Node, go test for Go)."

    def __init__(self, project_path: str, security=None, storage=None, config=None) -> None:
        super().__init__(security=security, storage=storage, config=config)
        self.project_path = os.path.abspath(project_path)
        from .terminal import TerminalTools
        self._terminal = TerminalTools(project_path, security=security, storage=storage, config=config)

    def _log(self, tool_name, args, result, exit_code, duration_ms):
        if self.storage is not None:
            try:
                self.storage.log_tool_execution(
                    tool_name=tool_name,
                    arguments=args,
                    result=result,
                    exit_code=exit_code,
                    duration_ms=duration_ms,
                )
            except Exception:
                pass

    async def run_tests(self, command: Optional[str] = None, timeout: int | None = None) -> ToolResult:
        start = time.time()
        if not command:
            if os.path.exists(os.path.join(self.project_path, "package.json")):
                command = "npm test"
            elif os.path.exists(os.path.join(self.project_path, "go.mod")):
                command = "go test ./..."
            else:
                command = f"{sys.executable} -m pytest -q"
        result = await self._terminal.run_command(command, timeout=timeout)
        result.metadata = dict(result.metadata or {})
        result.metadata["command"] = command
        self._log("run_tests", {"command": command}, result.to_dict(), result.exit_code, int((time.time() - start) * 1000))
        return result
