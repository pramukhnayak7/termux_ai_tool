"""Filesystem tools for the PocketDev agent."""

from __future__ import annotations

import glob
import os
import shutil
import time
from typing import Any

from ..security.validation import ValidationError, safe_path_component
from .base import Tool, ToolResult


class FilesystemTools(Tool):
    """Filesystem operations scoped to a project directory."""

    name = "filesystem"
    description = "Read, write, edit, list and search files within a project."

    def __init__(self, project_path: str, security=None, storage=None, config=None) -> None:
        super().__init__(security=security, storage=storage, config=config)
        self.project_path = os.path.abspath(project_path)

    # ---- internal helpers ----

    def _resolve(self, path: str) -> tuple[bool, str, str]:
        """Resolve path within project. Returns (ok, abs_path, error)."""
        if self.security is not None:
            ok, resolved, reason = self.security.resolve_and_validate(self.project_path, path)
            if not ok:
                return False, "", reason
            return True, resolved, ""
        # Fallback without security module
        safe_path_component(path, "path")
        resolved = os.path.realpath(os.path.join(self.project_path, path))
        project_real = os.path.realpath(self.project_path)
        if not (resolved == project_real or resolved.startswith(project_real + os.sep)):
            return False, "", "path escapes project directory"
        return True, resolved, ""

    def _log(self, tool_name: str, args: dict, result: dict, exit_code: int | None, duration_ms: int) -> None:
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

    # ---- tools ----

    async def create_file(self, path: str, content: str = "", overwrite: bool = False) -> ToolResult:
        start = time.time()
        try:
            ok, abs_path, err = self._resolve(path)
            if not ok:
                return ToolResult(False, error=err)
            if os.path.exists(abs_path) and not overwrite:
                return ToolResult(False, error=f"File already exists: {path}")
            os.makedirs(os.path.dirname(abs_path) or abs_path, exist_ok=True)
            if os.path.isdir(abs_path):
                return ToolResult(False, error=f"Path is a directory: {path}")
            with open(abs_path, "w", encoding="utf-8") as f:
                f.write(content)
            res = {"path": path, "bytes": len(content.encode("utf-8"))}
            self._log("create_file", {"path": path}, res, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        except Exception as exc:  # pragma: no cover
            return ToolResult(False, error=f"create_file failed: {exc}")

    async def read_file(self, path: str) -> ToolResult:
        start = time.time()
        try:
            ok, abs_path, err = self._resolve(path)
            if not ok:
                return ToolResult(False, error=err)
            if not os.path.isfile(abs_path):
                return ToolResult(False, error=f"Not a file: {path}")
            size = os.path.getsize(abs_path)
            MAX_READ = 2_000_000  # 2MB cap
            if size > MAX_READ:
                return ToolResult(False, error=f"File too large ({size} bytes), max {MAX_READ}")
            with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            res = {"path": path, "content": content, "size": size}
            self._log("read_file", {"path": path}, {"size": size}, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        except Exception as exc:
            return ToolResult(False, error=f"read_file failed: {exc}")

    async def edit_file(
        self, path: str, old_string: str, new_string: str, replace_all: bool = False
    ) -> ToolResult:
        start = time.time()
        try:
            ok, abs_path, err = self._resolve(path)
            if not ok:
                return ToolResult(False, error=err)
            if not os.path.isfile(abs_path):
                return ToolResult(False, error=f"Not a file: {path}")
            with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            if old_string not in content:
                return ToolResult(False, error=f"old_string not found in {path}")
            if replace_all:
                new_content = content.replace(old_string, new_string)
            else:
                new_content = content.replace(old_string, new_string, 1)
            with open(abs_path, "w", encoding="utf-8") as f:
                f.write(new_content)
            res = {"path": path, "replacements": content.count(old_string) if replace_all else 1}
            self._log("edit_file", {"path": path}, res, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        except Exception as exc:
            return ToolResult(False, error=f"edit_file failed: {exc}")

    async def delete_file(self, path: str) -> ToolResult:
        start = time.time()
        try:
            ok, abs_path, err = self._resolve(path)
            if not ok:
                return ToolResult(False, error=err)
            if not os.path.exists(abs_path):
                return ToolResult(False, error=f"Not found: {path}")
            if os.path.isdir(abs_path):
                shutil.rmtree(abs_path)
            else:
                os.remove(abs_path)
            res = {"path": path}
            self._log("delete_file", {"path": path}, res, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        except Exception as exc:
            return ToolResult(False, error=f"delete_file failed: {exc}")

    async def list_directory(self, path: str = ".") -> ToolResult:
        start = time.time()
        try:
            ok, abs_path, err = self._resolve(path)
            if not ok:
                return ToolResult(False, error=err)
            if not os.path.isdir(abs_path):
                return ToolResult(False, error=f"Not a directory: {path}")
            entries = []
            for name in sorted(os.listdir(abs_path)):
                full = os.path.join(abs_path, name)
                entries.append(
                    {
                        "name": name,
                        "path": os.path.relpath(full, self.project_path),
                        "is_dir": os.path.isdir(full),
                        "size": os.path.getsize(full) if os.path.isfile(full) else None,
                    }
                )
            res = {"path": path, "entries": entries}
            self._log("list_directory", {"path": path}, {"count": len(entries)}, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        except Exception as exc:
            return ToolResult(False, error=f"list_directory failed: {exc}")

    async def search_files(self, pattern: str, path: str = ".") -> ToolResult:
        start = time.time()
        try:
            ok, abs_path, err = self._resolve(path)
            if not ok:
                return ToolResult(False, error=err)
            if not os.path.isdir(abs_path):
                return ToolResult(False, error=f"Not a directory: {path}")
            matches = []
            for p in glob.glob(os.path.join(abs_path, "**", pattern), recursive=True):
                rel = os.path.relpath(p, self.project_path)
                matches.append(
                    {"path": rel, "is_dir": os.path.isdir(p)}
                )
            res = {"pattern": pattern, "path": path, "matches": matches}
            self._log("search_files", {"pattern": pattern, "path": path}, {"count": len(matches)}, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        except Exception as exc:
            return ToolResult(False, error=f"search_files failed: {exc}")

    async def move_file(self, source: str, destination: str) -> ToolResult:
        start = time.time()
        try:
            ok, src_abs, err = self._resolve(source)
            if not ok:
                return ToolResult(False, error=err)
            ok, dst_abs, err = self._resolve(destination)
            if not ok:
                return ToolResult(False, error=err)
            if not os.path.exists(src_abs):
                return ToolResult(False, error=f"Source not found: {source}")
            os.makedirs(os.path.dirname(dst_abs) or dst_abs, exist_ok=True)
            shutil.move(src_abs, dst_abs)
            res = {"source": source, "destination": destination}
            self._log("move_file", {"source": source, "destination": destination}, res, None, int((time.time() - start) * 1000))
            return ToolResult(True, output=res)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))
        except Exception as exc:
            return ToolResult(False, error=f"move_file failed: {exc}")
