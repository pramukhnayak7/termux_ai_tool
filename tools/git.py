"""Git tools for the PocketDev agent."""

from __future__ import annotations

import asyncio
import os
import subprocess
import time
from typing import Any

from ..security.validation import ValidationError, safe_command
from .base import Tool, ToolResult


class GitTools(Tool):
    """Git version control operations scoped to a project."""

    name = "git"
    description = "Git status, diff, commit, log and rollback within a project."

    def __init__(self, project_path: str, security=None, storage=None, config=None) -> None:
        super().__init__(security=security, storage=storage, config=config)
        self.project_path = os.path.abspath(project_path)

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

    async def _run_git(self, args: list[str]) -> tuple[int, str, str]:
        proc = await asyncio.create_subprocess_exec(
            "git",
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.project_path,
        )
        stdout, stderr = await proc.communicate()
        return (
            proc.returncode or 0,
            stdout.decode("utf-8", errors="replace"),
            stderr.decode("utf-8", errors="replace"),
        )

    # ---- git_status ----

    async def git_status(self) -> ToolResult:
        start = time.time()
        code, out, err = await self._run_git(["status", "--short"])
        res = {"stdout": out, "stderr": err, "exit_code": code}
        self._log("git_status", {}, res, code, int((time.time() - start) * 1000))
        return ToolResult(success=code == 0, output=res, exit_code=code, error=err if code != 0 else None)

    # ---- git_diff ----

    async def git_diff(self) -> ToolResult:
        start = time.time()
        code, out, err = await self._run_git(["diff"])
        res = {"stdout": out, "stderr": err, "exit_code": code}
        self._log("git_diff", {}, res, code, int((time.time() - start) * 1000))
        return ToolResult(success=code == 0, output=res, exit_code=code, error=err if code != 0 else None)

    # ---- git_commit ----

    async def git_commit(self, message: str) -> ToolResult:
        start = time.time()
        try:
            safe_command(message)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        # Stage all changes
        await self._run_git(["add", "-A"])
        code, out, err = await self._run_git(["commit", "-m", message])
        res = {"stdout": out, "stderr": err, "exit_code": code}
        self._log("git_commit", {"message": message}, res, code, int((time.time() - start) * 1000))
        return ToolResult(success=code == 0, output=res, exit_code=code, error=err if code != 0 else None)

    # ---- git_log ----

    async def git_log(self, limit: int = 10) -> ToolResult:
        start = time.time()
        code, out, err = await self._run_git(["log", f"-n{limit}", "--oneline"])
        res = {"stdout": out, "stderr": err, "exit_code": code}
        self._log("git_log", {"limit": limit}, res, code, int((time.time() - start) * 1000))
        return ToolResult(success=code == 0, output=res, exit_code=code, error=err if code != 0 else None)

    # ---- git_rollback ----

    async def git_rollback(self, commit: str) -> ToolResult:
        start = time.time()
        try:
            safe_command(commit)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        # Destructive - check security
        if self.security is not None:
            perm = self.security.classify_command(f"git reset --hard {commit}")
            if not perm.allowed:
                return ToolResult(
                    False,
                    error=perm.reason,
                    metadata={"requires_approval": perm.requires_approval},
                )
        code, out, err = await self._run_git(["reset", "--hard", commit])
        res = {"stdout": out, "stderr": err, "exit_code": code}
        self._log("git_rollback", {"commit": commit}, res, code, int((time.time() - start) * 1000))
        return ToolResult(success=code == 0, output=res, exit_code=code, error=err if code != 0 else None)
