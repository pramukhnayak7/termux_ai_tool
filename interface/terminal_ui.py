"""Interactive terminal UI: chat-style interface with streaming and tool indicators."""

from __future__ import annotations

import asyncio
import json
import os
from typing import Optional

from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from rich.text import Text
from rich.prompt import Prompt

from ..agent.orchestrator import Orchestrator, SYSTEM_PROMPT
from ..config import PocketDevConfig
from ..database.storage import Storage
from ..providers.openrouter import OpenRouterProvider
from .renderer import Renderer
from ..security.permissions import SecurityPolicy
from ..tools.registry import ToolRegistry
import uuid


class TerminalUI:
    """Chat-style interactive interface for PocketDev."""

    def __init__(self, config: PocketDevConfig) -> None:
        self.config = config
        self.console = Console()
        self.renderer = Renderer(console=self.console, theme=config.syntax_theme)
        self.storage = Storage(database_path=config.database_path)
        self.security = SecurityPolicy(
            workspace_root=config.workspace_root,
            allow_network_exposure=config.allow_network_exposure,
            allow_destructive_commands=config.allow_destructive_commands,
            command_timeout=config.command_timeout,
        )
        self.provider: Optional[OpenRouterProvider] = None
        self.current_project_id: Optional[str] = None
        self.current_project_path: Optional[str] = None
        self.registry: Optional[ToolRegistry] = None
        self.orchestrator: Optional[Orchestrator] = None

    # ---- setup ----

    def ensure_api_key(self) -> bool:
        """Ask once for a missing OpenRouter key and save it for future runs."""
        if self.config.is_configured():
            return True
        self.console.print(Panel(
            "PocketDev needs an OpenRouter API key to connect to a model.\n"
            "Get a key from openrouter.ai/keys. Your key is stored locally in a private .env file.",
            title="First-time setup",
            border_style="cyan",
        ))
        try:
            api_key = Prompt.ask("OpenRouter API key", password=True).strip()
        except (EOFError, KeyboardInterrupt):
            self.console.print("\n[dim]Setup cancelled.[/dim]")
            return False
        if not api_key:
            self.renderer.error("No API key entered. Run `bison` again when you are ready to set it up.")
            return False
        self.config.openrouter_api_key = api_key
        os.environ["OPENROUTER_API_KEY"] = api_key
        saved_to = self.config.save_api_key(api_key)
        self.console.print(f"[green]API key saved securely to {saved_to}[/green]")
        return True

    def ensure_provider(self) -> OpenRouterProvider:
        if self.provider is None:
            if not self.config.is_configured():
                raise RuntimeError("OpenRouter API key not configured. Set OPENROUTER_API_KEY.")
            self.provider = OpenRouterProvider(
                api_key=self.config.openrouter_api_key or "",
                base_url=self.config.openrouter_base_url,
                default_model=self.config.default_model,
                extra_headers=self.config.extra_headers,
                timeout=float(self.config.command_timeout),
                max_output_tokens=self.config.max_output_tokens,
            )
        return self.provider

    def select_or_create_project(self, name: Optional[str] = None) -> str:
        """Select an existing project or create a new one. Returns project_id."""
        projects = self.storage.list_projects()
        if name:
            existing = self.storage.get_project_by_name(name)
            if existing:
                self._load_project(existing["id"])
                return existing["id"]
            # create new
            return self._create_project(name)
        if projects:
            self.renderer.project_table(projects)
            choice = Prompt.ask("Select project number or type a new name", default=str(len(projects)))
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(projects):
                    self._load_project(projects[idx]["id"])
                    return projects[idx]["id"]
            except ValueError:
                pass
            # treat as new name
            return self._create_project(choice)
        return self._create_project(Prompt.ask("Enter a name for the new project"))

    def _create_project(self, name: str) -> str:
        project_id = str(uuid.uuid4())
        path = f"{self.config.workspace_root}/{name}"
        self.storage.create_project(
            project_id=project_id,
            name=name,
            path=path,
            description="",
            runtime="python",
        )
        self.current_project_id = project_id
        self.current_project_path = path
        self._build_tools()
        self.security  # ensure policy
        # Update project path to absolute
        self.storage.update_project(project_id, path=os.path.abspath(path))
        self.console.print(f"[green]Created project '{name}' at {path}[/green]")
        return project_id

    def _load_project(self, project_id: str) -> None:
        project = self.storage.get_project(project_id)
        if not project:
            raise ValueError(f"Project not found: {project_id}")
        self.current_project_id = project_id
        self.current_project_path = project["path"]
        self._build_tools()

    def _build_tools(self) -> None:
        if not self.current_project_path:
            return
        self.registry = ToolRegistry(
            project_path=self.current_project_path,
            storage=self.storage,
            security=self.security,
            config=self.config,
        )
        self.orchestrator = Orchestrator(
            provider=self.ensure_provider(),
            registry=self.registry,
            storage=self.storage,
            project_id=self.current_project_id,
            config=self.config,
            max_iterations=self.config.max_iterations,
        )

    # ---- chat loop ----

    async def run(self) -> None:
        self.renderer.header()
        if not self.ensure_api_key():
            return

        self.console.print("[dim]Type your request, or use commands: /help, /project, /model, /quit[/dim]\n")

        # Select project
        self.select_or_create_project()

        while True:
            try:
                user_input = Prompt.ask("\n[bold green]You[/bold green]")
            except (EOFError, KeyboardInterrupt):
                self.console.print("\n[dim]Goodbye.[/dim]")
                break

            user_input = user_input.strip()
            if not user_input:
                continue
            if user_input.startswith("/"):
                await self._handle_command(user_input)
                continue

            await self._process_request(user_input)

    async def _process_request(self, user_request: str) -> None:
        if not self.orchestrator:
            self.renderer.error("No project selected. Use /project.")
            return

        self.renderer.status_line("AGENT", "Starting autonomous workflow...")
        self.storage.add_message(self.current_project_id, "user", content=user_request)

        try:
            result = await self.orchestrator.run(user_request)
        except Exception as exc:
            self.renderer.error(str(exc))
            return

        self.renderer.status_line("AGENT", f"Finished in {result['elapsed_seconds']}s ({result['iterations']} iterations)")
        if result["completed"]:
            self.renderer.success(result["summary"])
        else:
            self.renderer.error(result["summary"])

    async def _handle_command(self, command: str) -> None:
        parts = command[1:].strip().split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""

        if cmd in ("quit", "exit", "q"):
            raise KeyboardInterrupt
        if cmd == "help":
            self._show_help()
        elif cmd == "project":
            await self._cmd_project(arg)
        elif cmd == "model":
            self._cmd_model(arg)
        elif cmd == "list":
            self.renderer.project_table(self.storage.list_projects())
        elif cmd == "status":
            self._cmd_status()
        else:
            self.renderer.error(f"Unknown command: /{cmd}")

    def _show_help(self) -> None:
        help_text = """
**PocketDev Commands**
- `/project <name>` — select or create a project
- `/list` — list all projects
- `/model <name>` — set the OpenRouter model
- `/status` — show current project and tunnel status
- `/help` — show this help
- `/quit` — exit

Just type a natural-language request to start building.
"""
        self.renderer.markdown(help_text)

    async def _cmd_project(self, arg: str) -> None:
        if not arg:
            self.renderer.project_table(self.storage.list_projects())
            return
        existing = self.storage.get_project_by_name(arg)
        if existing:
            self._load_project(existing["id"])
            self.console.print(f"[green]Switched to project '{arg}'[/green]")
        else:
            pid = self._create_project(arg)
            self.console.print(f"[green]Created and switched to project '{arg}'[/green]")

    def _cmd_model(self, arg: str) -> None:
        if not arg:
            self.console.print(f"Current model: {self.config.default_model}")
            return
        self.config.default_model = arg
        self.console.print(f"[green]Model set to: {arg}[/green]")

    def _cmd_status(self) -> None:
        if not self.current_project_id:
            self.console.print("[dim]No project selected.[/dim]")
            return
        proj = self.storage.get_project(self.current_project_id)
        self.console.print(f"Project: {proj['name']} ({proj['runtime']})")
        self.console.print(f"Path: {proj['path']}")
        mem = self.orchestrator.memory.load() if self.orchestrator else {}
        if mem.get("public_url"):
            self.console.print(f"Public URL: {mem['public_url']}")

    async def close(self) -> None:
        if self.provider:
            await self.provider.close()
        self.storage.close()
