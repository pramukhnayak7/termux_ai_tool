"""Planner: turns a user request into an ordered task list."""

from __future__ import annotations

from typing import Any


class Planner:
    """Generates a development plan from a user request."""

    def __init__(self, provider=None, context=None) -> None:
        self.provider = provider
        self.context = context

    async def plan(self, user_request: str, project_info: dict | None = None) -> list[dict]:
        """Return a list of steps: [{id, title, description, tool, args_hint}]."""
        project_info = project_info or {}

        # If an LLM provider is available, ask it to plan
        if self.provider is not None:
            try:
                return await self._llm_plan(user_request, project_info)
            except Exception:
                pass  # fall back to heuristic

        return self._heuristic_plan(user_request, project_info)

    async def _llm_plan(self, user_request: str, project_info: dict) -> list[dict]:
        system = (
            "You are a planning agent. Given a user request and project info, "
            "produce a JSON array of ordered steps to build the application. "
            "Each step: {id, title, description, tool, args_hint}. "
            "Tools available: create_file, read_file, edit_file, delete_file, "
            "list_directory, search_files, move_file, run_command, install_package, "
            "execute_python, execute_node, execute_go, create_project, inspect_project, "
            "run_tests, start_server, stop_server, inspect_server_logs, git_status, "
            "git_diff, git_commit, git_log, git_rollback, expose_port, stop_tunnel, "
            "get_public_url, tunnel_status. Respond ONLY with valid JSON."
        )
        user = {
            "request": user_request,
            "project_info": project_info,
        }
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(user)},
        ]
        resp = await self.provider.chat(messages=messages, temperature=0.2)
        text = self.provider.extract_text(resp)
        try:
            data = json.loads(text)
            if isinstance(data, list):
                return data
        except Exception:
            pass
        # Try to extract JSON array from text
        import re
        m = re.search(r"\[.*\]", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                pass
        return self._heuristic_plan(user_request, project_info)

    def _heuristic_plan(self, user_request: str, project_info: dict) -> list[dict]:
        req = user_request.lower()
        steps = [
            {"id": 1, "title": "Analyse requirements", "description": "Understand what the user wants to build.", "tool": "inspect_project", "args_hint": {}},
            {"id": 2, "title": "Create project structure", "description": "Scaffold directories and initial files.", "tool": "create_file", "args_hint": {}},
            {"id": 3, "title": "Generate source code", "description": "Write the application source files.", "tool": "create_file", "args_hint": {}},
            {"id": 4, "title": "Install dependencies", "description": "Install required packages for the detected runtime.", "tool": "install_package", "args_hint": {}},
            {"id": 5, "title": "Run the application", "description": "Start the development server locally.", "tool": "start_server", "args_hint": {}},
            {"id": 6, "title": "Test and debug", "description": "Run tests, read errors, fix issues iteratively.", "tool": "run_tests", "args_hint": {}},
            {"id": 7, "title": "Expose publicly", "description": "Start Cloudflare Tunnel and return the public URL.", "tool": "expose_port", "args_hint": {}},
        ]
        return steps
