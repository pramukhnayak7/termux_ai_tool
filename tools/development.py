"""Development tools: project scaffolding, inspection, testing, server management."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import time
from typing import Any, Optional

from ..database.storage import Storage
from ..security.validation import ValidationError, safe_port, safe_project_name
from .base import Tool, ToolResult


class DevelopmentTools(Tool):
    """Project lifecycle and development operations."""

    name = "development"
    description = "Create, inspect, test and serve projects."

    def __init__(
        self,
        project_path: str,
        storage: Optional[Storage] = None,
        security=None,
        config=None,
    ) -> None:
        super().__init__(security=security, storage=storage, config=config)
        self.project_path = os.path.abspath(project_path)
        self._server_proc: Optional[Any] = None
        self._server_port: Optional[int] = None
        self._server_command: Optional[str] = None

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

    # ---- create_project ----

    async def create_project(
        self, name: str, description: str = "", runtime: str = "python"
    ) -> ToolResult:
        start = time.time()
        try:
            safe_project_name(name)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))

        workspace_root = "./workspace"
        if self.config is not None:
            workspace_root = self.config.workspace_root
        workspace_root = os.path.abspath(workspace_root)

        project_dir = os.path.join(workspace_root, name)
        if os.path.exists(project_dir):
            return ToolResult(False, error=f"Project already exists: {name}")

        try:
            os.makedirs(project_dir, exist_ok=True)
            if runtime == "python":
                with open(os.path.join(project_dir, "README.md"), "w", encoding="utf-8") as f:
                    f.write(f"# {name}\n\n{description}\n")
                with open(os.path.join(project_dir, "main.py"), "w", encoding="utf-8") as f:
                    f.write('def main():\n    print("Hello from PocketDev!")\n\nif __name__ == "__main__":\n    main()\n')
            elif runtime == "node":
                pkg = {"name": name, "version": "1.0.0", "description": description, "main": "index.js"}
                with open(os.path.join(project_dir, "package.json"), "w", encoding="utf-8") as f:
                    json.dump(pkg, f, indent=2)
                with open(os.path.join(project_dir, "index.js"), "w", encoding="utf-8") as f:
                    f.write('console.log("Hello from PocketDev!");\n')
            elif runtime == "go":
                os.makedirs(os.path.join(project_dir, "cmd", name), exist_ok=True)
                with open(os.path.join(project_dir, "go.mod"), "w", encoding="utf-8") as f:
                    f.write(f"module {name}\n\ngo 1.21\n")
                with open(os.path.join(project_dir, "cmd", name, "main.go"), "w", encoding="utf-8") as f:
                    f.write(f'package main\n\nimport "fmt"\n\nfunc main() {{\n    fmt.Println("Hello from PocketDev!")\n}}\n')
            else:  # mixed
                with open(os.path.join(project_dir, "README.md"), "w", encoding="utf-8") as f:
                    f.write(f"# {name}\n\n{description}\n")

        except Exception as exc:  # pragma: no cover
            return ToolResult(False, error=f"create_project scaffold failed: {exc}")

        import uuid
        project_id = str(uuid.uuid4())
        if self.storage is not None:
            self.storage.create_project(
                project_id=project_id,
                name=name,
                path=project_dir,
                description=description,
                runtime=runtime,
            )

        res = {
            "project_id": project_id,
            "name": name,
            "path": project_dir,
            "runtime": runtime,
        }
        self._log("create_project", {"name": name}, res, None, int((time.time() - start) * 1000))
        return ToolResult(True, output=res)

    # ---- inspect_project ----

    async def inspect_project(self, path: str = ".") -> ToolResult:
        start = time.time()
        try:
            target = os.path.join(self.project_path, path) if path != "." else self.project_path
            if not os.path.isdir(target):
                return ToolResult(False, error=f"Not a directory: {path}")
            entries = []
            for name in sorted(os.listdir(target)):
                full = os.path.join(target, name)
                entries.append(
                    {
                        "name": name,
                        "path": os.path.relpath(full, self.project_path),
                        "is_dir": os.path.isdir(full),
                        "size": os.path.getsize(full) if os.path.isfile(full) else None,
                    }
                )
            runtime = "unknown"
            port = None
            files = {e["name"] for e in entries}
            if "package.json" in files:
                runtime = "node"
                try:
                    with open(os.path.join(target, "package.json")) as f:
                        pkg = json.load(f)
                    scripts = pkg.get("scripts", {})
                    port = self._guess_port_from_scripts(scripts)
                except Exception:
                    pass
            elif any(f.endswith(".py") for f in files):
                runtime = "python"
            elif any(f.endswith(".go") for f in files):
                runtime = "go"
            res = {
                "path": path,
                "entries": entries,
                "runtime": runtime,
                "port": port,
                "file_count": len(entries),
            }
            self._log("inspect_project", {"path": path}, {"runtime": runtime, "count": len(entries)}, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except Exception as exc:
            return ToolResult(False, error=f"inspect_project failed: {exc}")

    @staticmethod
    def _guess_port_from_scripts(scripts: dict) -> int | None:
        import re
        for cmd in scripts.values():
            m = re.search(r"--port\s+(\d+)|:(\d+)|PORT=(\d+)", str(cmd))
            if m:
                for g in m.groups():
                    if g:
                        return int(g)
        return None

    # ---- start_server ----

    async def start_server(self, command: Optional[str] = None, port: Optional[int] = None) -> ToolResult:
        start = time.time()
        if self._server_proc is not None:
            return ToolResult(False, error="A server is already running for this project")

        import sys
        if not command:
            if os.path.exists(os.path.join(self.project_path, "package.json")):
                command = "npm start"
                port = port or 3000
            elif any(f.endswith(".py") for f in os.listdir(self.project_path)):
                command = f"{sys.executable} -m http.server {port or 8000}"
                port = port or 8000
            else:
                return ToolResult(False, error="Cannot auto-detect start command; please provide one")

        if port is not None:
            try:
                safe_port(port)
            except ValidationError as exc:
                return ToolResult(False, error=str(exc))
        self._server_port = port
        self._server_command = command

        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.project_path,
            )
            self._server_proc = proc
            res = {"command": command, "port": port, "pid": proc.pid}
            self._log("start_server", {"command": command, "port": port}, res, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except Exception as exc:
            return ToolResult(False, error=f"start_server failed: {exc}")

    # ---- stop_server ----

    async def stop_server(self) -> ToolResult:
        start = time.time()
        if self._server_proc is None:
            return ToolResult(False, error="No server running")
        try:
            self._server_proc.kill()
            await self._server_proc.wait()
            res = {"command": self._server_command, "port": self._server_port}
            proc = self._server_proc
            self._server_proc = None
            self._server_port = None
            self._server_command = None
            self._log("stop_server", {}, res, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except Exception as exc:
            return ToolResult(False, error=f"stop_server failed: {exc}")

    # ---- inspect_server_logs ----

    async def inspect_server_logs(self, lines: int = 50) -> ToolResult:
        start = time.time()
        running = self._server_proc is not None
        res = {
            "running": running,
            "command": self._server_command,
            "port": self._server_port,
            "pid": self._server_proc.pid if self._server_proc else None,
            "note": "Server stdout/stderr are captured by run_command; this tool reports status.",
        }
        self._log("inspect_server_logs", {"lines": lines}, res, None, int((time.time() - start) * 1000))
        return ToolResult(True, output=res)
