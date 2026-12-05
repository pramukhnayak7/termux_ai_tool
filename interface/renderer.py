"""Rich rendering helpers for the PocketDev terminal UI."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from rich.markdown import Markdown
from rich.live import Live
from rich.spinner import Spinner


class Renderer:
    """Rich-based terminal rendering."""

    def __init__(self, console: Console | None = None, theme: str = "monokai") -> None:
        self.console = console or Console()
        self.theme = theme

    def header(self, title: str = "POCKETDEV", subtitle: str = "Autonomous Coding Agent") -> None:
        panel = Panel(
            f"[bold]{title}[/bold]\n[dim]{subtitle}[/dim]",
            border_style="cyan",
            padding=(1, 2),
        )
        self.console.print(panel)
        self.console.print()

    def user_message(self, text: str) -> None:
        self.console.print(Panel(text, title="You", border_style="green", padding=(0, 1)))

    def agent_message(self, text: str) -> None:
        self.console.print(Panel(text, title="PocketDev", border_style="blue", padding=(0, 1)))

    def tool_indicator(self, tool_name: str, message: str = "") -> None:
        extra = f" — {message}" if message else ""
        self.console.print(f"[dim][{tool_name}][/dim]{extra}")

    def status_line(self, label: str, message: str, style: str = "cyan") -> None:
        self.console.print(f"[{style}][{label}][/{style}] {message}")

    def error(self, message: str) -> None:
        self.console.print(Panel(message, title="Error", border_style="red", padding=(0, 1)))

    def success(self, message: str) -> None:
        self.console.print(Panel(message, title="Success", border_style="green", padding=(0, 1)))

    def code_block(self, code: str, language: str = "python", title: str | None = None) -> None:
        syntax = Syntax(code, language, theme=self.theme, line_numbers=True)
        if title:
            self.console.print(Panel(syntax, title=title, border_style="magenta", padding=(0, 1)))
        else:
            self.console.print(syntax)

    def tool_output(self, tool_name: str, output: str) -> None:
        self.console.print(Panel(output, title=f"Tool: {tool_name}", border_style="yellow", padding=(0, 1)))

    def project_table(self, projects: list[dict]) -> Table:
        table = Table(title="Projects", border_style="cyan")
        table.add_column("Name", style="bold")
        table.add_column("Runtime")
        table.add_column("Path")
        table.add_column("Updated", style="dim")
        for p in projects:
            table.add_row(
                p.get("name", ""),
                p.get("runtime", ""),
                p.get("path", ""),
                (p.get("updated_at") or "")[:16],
            )
        return table

    def markdown(self, text: str) -> None:
        self.console.print(Markdown(text))

    def live_spinner(self, text: str) -> Live:
        return Live(Spinner("dots", text=text), console=self.console, transient=True)
