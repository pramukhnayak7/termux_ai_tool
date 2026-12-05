"""Terminal tools for the PocketDev agent."""

from __future__ import annotations

import asyncio
import os
import shlex
import shutil
import subprocess
import sys
import time
from typing import Any

from ..security.validation import ValidationError, safe_command
from .base import Tool, ToolResult


class TerminalTools(Tool):
    """Shell command execution and runtime-specific execution."""

    name = "terminal"
    description = "Run shell commands and execute Python/Node/Go code."

    def __init__(self, project_path: str, security=None, storage=None, config=None) -> None:
        super().__init__(security=security, storage=storage, config=config)
        self.project_path = os.path.abspath(project_path)
        self._processes: dict[int, asyncio.subprocess.Process] = {}

    def _timeout(self, override: int | None) -> int:
        if override is not None:
            try:
                return max(1, int(override))
            except (TypeError, ValueError):
                pass
        if self.config is not None:
            return self.config.command_timeout
        return 120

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

    # ---- run_command ----

    async def run_command(self, command: str, timeout: int | None = None) -> ToolResult:
        start = time.time()
        try:
            safe_command(command)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))

        # Security classification
        if self.security is not None:
            perm = self.security.classify_command(command)
            if not perm.allowed:
                return ToolResult(
                    False,
                    error=perm.reason,
                    metadata={"requires_approval": perm.requires_approval},
                )

        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.project_path,
            )
            self._processes[id(proc)] = proc
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=self._timeout(timeout))
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except Exception:
                    pass
                return ToolResult(
                    False,
                    error=f"command timed out after {self._timeout(timeout)}s",
                    exit_code=-1,
                    metadata={"timed_out": True},
                )
            finally:
                self._processes.pop(id(proc), None)

            out = stdout.decode("utf-8", errors="replace") if stdout else ""
            err = stderr.decode("utf-8", errors="replace") if stderr else ""
            duration = int((time.time() - start) * 1000)
            result = {
                "command": command,
                "stdout": out,
                "stderr": err,
                "exit_code": proc.returncode,
            }
            self._log("run_command", {"command": command}, result, proc.returncode, duration)
            return ToolResult(
                success=proc.returncode == 0,
                output=result,
                exit_code=proc.returncode,
                duration_ms=duration,
                error=None if proc.returncode == 0 else err or "non-zero exit code",
            )
        except Exception as exc:  # pragma: no cover
            return ToolResult(False, error=f"run_command failed: {exc}")

    # ---- install_package ----

    async def install_package(self, package: str, manager: str = "auto") -> ToolResult:
        start = time.time()
        try:
            from ..security.validation import require_non_empty
            require_non_empty(package, "package")
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))

        # Detect manager if auto
        mgr = manager
        if mgr == "auto":
            if any(ch in package for ch in "/@") or package.endswith(".js") or "node_modules" in package:
                mgr = "npm"
            elif package.endswith(".go") or "/" in package and "go" in package.lower():
                mgr = "go"
            else:
                mgr = "pip"

        if mgr == "pip":
            cmd = f"{sys.executable} -m pip install {package}"
        elif mgr == "npm":
            cmd = f"npm install {package}"
        elif mgr == "go":
            cmd = f"go get {package}"
        else:
            return ToolResult(False, error=f"unknown package manager: {mgr}")

        # Security classification
        if self.security is not None:
            perm = self.security.classify_command(cmd)
            if not perm.allowed:
                return ToolResult(
                    False,
                    error=perm.reason,
                    metadata={"requires_approval": perm.requires_approval},
                )

        result = await self.run_command(cmd, timeout=self._timeout(None))
        result.metadata = dict(result.metadata or {})
        result.metadata["package"] = package
        result.metadata["manager"] = mgr
        self._log(
            "install_package",
            {"package": package, "manager": mgr},
            result.to_dict(),
            result.exit_code,
            int((time.time() - start) * 1000),
        )
        return result

    # ---- execute_python ----

    async def execute_python(self, code: str, timeout: int | None = None) -> ToolResult:
        start = time.time()
        try:
            safe_command(code)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))

        # Write code to a temp file in project and run it
        tmp_file = os.path.join(self.project_path, ".pocketdev_exec.py")
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                f.write(code)
            result = await self.run_command(f"{sys.executable} .pocketdev_exec.py", timeout=timeout)
            result.metadata = dict(result.metadata or {})
            result.metadata["runtime"] = "python"
            return result
        finally:
            try:
                if os.path.exists(tmp_file):
                    os.remove(tmp_file)
            except Exception:
                pass

    # ---- execute_node ----

    async def execute_node(self, code: str, timeout: int | None = None) -> ToolResult:
        start = time.time()
        try:
            safe_command(code)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))

        tmp_file = os.path.join(self.project_path, ".pocketdev_exec.js")
        node_bin = shutil.which("node") or "node"
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                f.write(code)
            result = await self.run_command(f"{node_bin} .pocketdev_exec.js", timeout=timeout)
            result.metadata = dict(result.metadata or {})
            result.metadata["runtime"] = "node"
            return result
        finally:
            try:
                if os.path.exists(tmp_file):
                    os.remove(tmp_file)
            except Exception:
                pass

    # ---- execute_go ----

    async def execute_go(self, code: str, timeout: int | None = None) -> ToolResult:
        start = time.time()
        try:
            safe_command(code)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))

        go_bin = shutil.which("go") or "go"
        tmp_dir = os.path.join(self.project_path, ".pocketdev_exec_go")
        tmp_file = os.path.join(tmp_dir, "main.go")
        try:
            os.makedirs(tmp_dir, exist_ok=True)
            with open(tmp_file, "w", encoding="utf-8") as f:
                f.write(code)
            result = await self.run_command(f"{go_bin} run .", timeout=timeout)
            result.metadata = dict(result.metadata or {})
            result.metadata["runtime"] = "go"
            return result
        finally:
            try:
                if os.path.exists(tmp_dir):
                    import shutil as _sh
                    _sh.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass

    def stop_process(self, pid: int) -> bool:
        proc = self._processes.get(pid)
        if proc is None:
            return False
        try:
            proc.kill()
            return True
        except Exception:
            return False
