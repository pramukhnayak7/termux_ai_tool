"""PocketDev CLI entry point."""

from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich.console import Console
from rich.prompt import Prompt

from .config import PocketDevConfig
from .interface.terminal_ui import TerminalUI
from .database.storage import Storage
from .security.permissions import SecurityPolicy
from .interface.renderer import Renderer
from .providers.openrouter import OpenRouterProvider

app = typer.Typer(
    name="pocketdev",
    help="PocketDev — Autonomous AI Coding Agent for Termux",
    rich_markup_mode="rich",
)


def _load_config() -> PocketDevConfig:
    return PocketDevConfig.from_env()


@app.command()
def chat(
    model: Optional[str] = typer.Option(None, "--model", "-m", help="OpenRouter model to use"),
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Project to open/create"),
) -> None:
    """Start the interactive chat interface."""
    config = _load_config()
    if model:
        config.default_model = model
    ui = TerminalUI(config)
    try:
        if not ui.ensure_api_key():
            return
        if project:
            # Pre-select project
            import uuid
            from .database.storage import Storage as _S
            storage = _S(database_path=config.database_path)
            existing = storage.get_project_by_name(project)
            if existing:
                ui._load_project(existing["id"])
            else:
                ui._create_project(project)
            storage.close()
        asyncio.run(ui.run())
    finally:
        asyncio.run(ui.close())


@app.command()
def build(
    request: str = typer.Argument(..., help="Natural language description of the app to build"),
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Project name"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="OpenRouter model"),
) -> None:
    """One-shot: describe an app and let PocketDev build and deploy it."""
    config = _load_config()
    if model:
        config.default_model = model

    async def _run():
        ui = TerminalUI(config)
        try:
            if not ui.ensure_api_key():
                return
            if project:
                import uuid
                storage = Storage(database_path=config.database_path)
                existing = storage.get_project_by_name(project)
                if existing:
                    ui._load_project(existing["id"])
                else:
                    ui._create_project(project)
                storage.close()
            else:
                ui.select_or_create_project()
            await ui._process_request(request)
        finally:
            await ui.close()

    asyncio.run(_run())


@app.command()
def configure() -> None:
    """Set or replace the OpenRouter API key using a hidden prompt."""
    config = _load_config()
    console = Console()
    console.print("Get an API key from https://openrouter.ai/keys")
    try:
        api_key = Prompt.ask("OpenRouter API key", password=True).strip()
    except (EOFError, KeyboardInterrupt):
        typer.echo("Setup cancelled.")
        raise typer.Exit(code=1)
    if not api_key:
        typer.echo("No API key entered.", err=True)
        raise typer.Exit(code=1)
    saved_to = config.save_api_key(api_key)
    typer.echo(f"API key saved to {saved_to}")


@app.command()
def project(
    name: Optional[str] = typer.Argument(None, help="Project name to create/switch"),
    list: bool = typer.Option(False, "--list", "-l", help="List all projects"),
) -> None:
    """Manage projects."""
    config = _load_config()
    storage = Storage(database_path=config.database_path)
    renderer = Renderer()
    try:
        if list or not name:
            renderer.project_table(storage.list_projects())
        else:
            existing = storage.get_project_by_name(name)
            if existing:
                typer.echo(f"Switched to project '{name}' (id={existing['id']})")
            else:
                typer.echo(f"Project '{name}' not found. Create it via 'pocketdev chat --project {name}'.")
    finally:
        storage.close()


@app.command()
def config_show() -> None:
    """Show current configuration (API key redacted)."""
    config = _load_config()
    renderer = Renderer()
    renderer.console.print(f"Model: {config.default_model}")
    renderer.console.print(f"Workspace: {config.workspace_root}")
    renderer.console.print(f"Database: {config.database_path}")
    renderer.console.print(f"API key configured: {bool(config.openrouter_api_key)}")
    renderer.console.print(f"Network exposure allowed: {config.allow_network_exposure}")
    renderer.console.print(f"Destructive commands allowed: {config.allow_destructive_commands}")


if __name__ == "__main__":
    app()
