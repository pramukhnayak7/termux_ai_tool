"""Orchestrator: the autonomous agent execution loop."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from ..database.storage import Storage
from ..providers.models import get_all_tools
from ..providers.openrouter import OpenRouterProvider
from .context import ContextManager
from .memory import ProjectMemory
from .planner import Planner
from ..tools.registry import ToolRegistry


SYSTEM_PROMPT = """You are PocketDev, an autonomous AI coding agent running inside Termux on Android.
You build complete applications from natural language requests by interacting with the real filesystem and shell.

You have access to a set of tools. When you want to act, emit a tool call. After each tool result, continue working.
Never invent tool results. Never pretend code works without testing it. Always inspect exit codes.

Guidelines:
- Work inside the current project directory only. Use relative paths.
- Before generating code, inspect the project structure (inspect_project / list_directory).
- Create files, install dependencies, run the app, run tests, and fix errors iteratively.
- If a command fails, read the error, diagnose, and repair the code.
- Respect iteration limits; do not loop forever.
- When the application works and is publicly exposed, report the public URL and stop.
- Never expose the PocketDev control interface through the application tunnel.
- Treat AI-generated code as untrusted; validate before running where feasible.

You must keep working until the task is complete. When done, produce a final summary and do not call more tools.
"""

_COMPLETION_PHRASES = [
    "task complete",
    "complete",
    "finished",
    "done",
    "public url",
    "success",
    "application is running",
]


class Orchestrator:
    """Main autonomous agent loop."""

    def __init__(
        self,
        provider: OpenRouterProvider,
        registry: ToolRegistry,
        storage: Storage,
        project_id: str,
        config=None,
        max_iterations: int = 25,
    ) -> None:
        self.provider = provider
        self.registry = registry
        self.storage = storage
        self.project_id = project_id
        self.config = config
        self.max_iterations = max_iterations
        self.context = ContextManager(model=getattr(config, "default_model", "openrouter/auto") if config else "openrouter/auto")
        self.memory = ProjectMemory(storage, project_id)
        self.planner = Planner(provider=provider, context=self.context)

    async def run(self, user_request: str) -> dict:
        """Execute the autonomous coding workflow. Returns a summary dict."""
        start = time.time()
        iteration = 0

        # Persist the run
        run_id = self.storage.create_run(self.project_id, user_request)

        # Record user message
        self.storage.add_message(self.project_id, "user", content=user_request)

        # Build conversation
        messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Load project memory into context
        mem = self.memory.load()
        if mem:
            messages.append({
                "role": "system",
                "content": f"Project memory (persisted): {json.dumps(mem)}",
            })

        # Planning phase
        project = self.storage.get_project(self.project_id)
        project_info = {
            "name": project.get("name") if project else None,
            "path": project.get("path") if project else None,
            "runtime": project.get("runtime") if project else None,
            "memory": mem,
        }
        plan = await self.planner.plan(user_request, project_info)
        messages.append({
            "role": "system",
            "content": f"Plan: {json.dumps(plan)}",
        })

        self.storage.add_message(self.project_id, "assistant", content=f"Plan: {json.dumps(plan)}")

        final_summary = ""
        completed = False

        try:
            while iteration < self.max_iterations:
                iteration += 1
                self.storage.update_run(run_id, iterations=iteration)

                # Ask the model for next action (tool-calling)
                response = await self.provider.call_with_tools(
                    messages=messages,
                    tools=self.registry.schemas(),
                    model=self.config.default_model if self.config else None,
                    temperature=0.2,
                )

                assistant_text = self.provider.extract_text(response)
                tool_calls = self.provider.extract_tool_calls(response)

                # Record assistant message
                assistant_content = assistant_text or None
                assistant_kwargs: dict = {"content": assistant_content}
                if tool_calls:
                    assistant_kwargs["tool_calls"] = [
                        {"id": tc["id"], "type": tc["type"], "function": {"name": tc["name"], "arguments": tc["arguments"]}}
                        for tc in tool_calls
                    ]
                self.storage.add_message(self.project_id, "assistant", **assistant_kwargs)
                messages.append({"role": "assistant", "content": assistant_content, **({"tool_calls": assistant_kwargs["tool_calls"]} if tool_calls else {})})

                # If no tool calls, the model is giving a final answer
                if not tool_calls:
                    final_summary = assistant_text or "No further actions."
                    # Check for completion signals
                    low = final_summary.lower()
                    if any(p in low for p in _COMPLETION_PHRASES) or iteration >= self.max_iterations:
                        completed = True
                        break
                    # Otherwise ask to continue
                    messages.append({"role": "user", "content": "Continue working. Call the next tool or provide your final answer."})
                    continue

                # Execute each tool call
                for tc in tool_calls:
                    name = tc["name"]
                    args = tc["arguments"]
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {"_raw": args}

                    tool_result = await self.registry.call(name, args or {})

                    # Log to audit
                    self.registry.storage.log_tool_execution(
                        tool_name=name,
                        arguments=args,
                        result=tool_result.to_dict(),
                        exit_code=tool_result.exit_code,
                        run_id=run_id,
                        project_id=self.project_id,
                    )

                    # Update memory for key findings
                    self._update_memory(name, args, tool_result)

                    # Format result back to model
                    result_text = json.dumps(tool_result.to_dict(), default=str)
                    # Redact API keys
                    if self.config:
                        result_text = self.config.redact(result_text)

                    tool_msg = {
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": result_text,
                    }
                    self.storage.add_message(
                        self.project_id, "tool", content=result_text, tool_call_id=tc["id"]
                    )
                    messages.append(tool_msg)

                # Trim context to fit window
                messages = self.context.trim(messages)

            # End of loop
            if not completed and iteration >= self.max_iterations:
                final_summary = final_summary or f"Iteration limit ({self.max_iterations}) reached."
                completed = False

        except Exception as exc:  # pragma: no cover - preserve files on failure
            final_summary = f"Agent run interrupted: {exc}"
            completed = False
        finally:
            self.storage.update_run(
                run_id,
                status="completed" if completed else "failed",
                completed_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
                error=None if completed else final_summary,
            )

        elapsed = time.time() - start
        return {
            "completed": completed,
            "iterations": iteration,
            "summary": final_summary,
            "elapsed_seconds": round(elapsed, 2),
            "project_id": self.project_id,
            "run_id": run_id,
        }

    def _update_memory(self, tool_name: str, args: dict, result) -> None:
        """Persist key discoveries into project memory."""
        if tool_name == "inspect_project" and result.success:
            out = result.output or {}
            self.memory.set("runtime", out.get("runtime"))
            self.memory.set("port", out.get("port"))
        if tool_name == "start_server" and result.success:
            self.memory.set("start_command", args.get("command"))
            self.memory.set("port", args.get("port"))
        if tool_name == "expose_port" and result.success:
            self.memory.set("public_url", (result.output or {}).get("public_url"))
            self.memory.set("tunnel_port", args.get("port"))
