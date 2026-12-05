"""Tool registry: binds tool implementations to names and schemas."""

from __future__ import annotations

from typing import Any

from ..database.storage import Storage
from ..providers.models import get_all_tools, get_tool_schema
from .base import Tool, ToolResult
from .deployment import DeploymentTools
from .development import DevelopmentTools
from .filesystem import FilesystemTools
from .git import GitTools
from .testing import TestingTools
from .terminal import TerminalTools


class ToolRegistry:
    """Holds tool instances and dispatches calls by name."""

    def __init__(
        self,
        project_path: str,
        storage: Storage | None = None,
        security=None,
        config=None,
    ) -> None:
        self.project_path = project_path
        self.storage = storage
        self.security = security
        self.config = config

        self.filesystem = FilesystemTools(project_path, security, storage, config)
        self.terminal = TerminalTools(project_path, security, storage, config)
        self.development = DevelopmentTools(project_path, storage, security, config)
        self.testing = TestingTools(project_path, security, storage, config)
        self.git = GitTools(project_path, security, storage, config)
        self.deployment = DeploymentTools(security, storage, config)

        # Map tool name -> bound method
        self._tools: dict[str, Any] = {
            "create_file": self.filesystem.create_file,
            "read_file": self.filesystem.read_file,
            "edit_file": self.filesystem.edit_file,
            "delete_file": self.filesystem.delete_file,
            "list_directory": self.filesystem.list_directory,
            "search_files": self.filesystem.search_files,
            "move_file": self.filesystem.move_file,
            "run_command": self.terminal.run_command,
            "install_package": self.terminal.install_package,
            "execute_python": self.terminal.execute_python,
            "execute_node": self.terminal.execute_node,
            "execute_go": self.terminal.execute_go,
            "create_project": self.development.create_project,
            "inspect_project": self.development.inspect_project,
            "run_tests": self.testing.run_tests,
            "start_server": self.development.start_server,
            "stop_server": self.development.stop_server,
            "inspect_server_logs": self.development.inspect_server_logs,
            "git_status": self.git.git_status,
            "git_diff": self.git.git_diff,
            "git_commit": self.git.git_commit,
            "git_log": self.git.git_log,
            "git_rollback": self.git.git_rollback,
            "expose_port": self.deployment.expose_port,
            "stop_tunnel": self.deployment.stop_tunnel,
            "get_public_url": self.deployment.get_public_url,
            "tunnel_status": self.deployment.tunnel_status,
        }

    def schemas(self) -> list[dict]:
        """Return JSON schemas for all tools (for the model)."""
        return get_all_tools()

    def schema_for(self, name: str) -> dict | None:
        return get_tool_schema(name)

    async def call(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        if name not in self._tools:
            return ToolResult(False, error=f"Unknown tool: {name}")
        fn = self._tools[name]
        try:
            return await fn(**arguments)
        except TypeError as exc:
            return ToolResult(False, error=f"Invalid arguments for {name}: {exc}")
        except Exception as exc:  # pragma: no cover
            return ToolResult(False, error=f"Tool {name} raised: {exc}")
