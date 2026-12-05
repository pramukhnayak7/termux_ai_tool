"""PocketDev configuration management.

Configuration is loaded from environment variables and an optional .env file.
API keys are never hardcoded and are redacted from logs/UI.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:  # python-dotenv is optional but recommended
    from dotenv import load_dotenv  # type: ignore

    _HAS_DOTENV = True
except Exception:  # pragma: no cover - dependency may be missing
    _HAS_DOTENV = False


@dataclass
class PocketDevConfig:
    """Runtime configuration for PocketDev."""

    # OpenRouter
    openrouter_api_key: Optional[str] = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    default_model: str = "openrouter/auto"

    # Application
    app_name: str = "PocketDev"
    workspace_root: str = "./workspace"
    max_iterations: int = 25
    command_timeout: int = 120
    max_output_tokens: int = 4096

    # Security
    allow_network_exposure: bool = False
    allow_destructive_commands: bool = False
    isolated_execution: bool = False

    # UI
    stream_responses: bool = True
    syntax_theme: str = "monokai"

    # Persistence
    database_path: str = "./pocketdev.db"

    # Extra provider headers (OpenRouter routing, etc.)
    extra_headers: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls, env_file: Optional[str] = None) -> "PocketDevConfig":
        """Build configuration from environment (.env file then os.environ)."""
        if _HAS_DOTENV:
            if env_file:
                candidates = [Path(env_file)]
            else:
                package_root = Path(__file__).resolve().parent
                candidates = [
                    Path.cwd() / ".env",
                    package_root / ".env",
                    Path.home() / "pocketdev" / ".env",
                    Path.home() / ".config" / "pocketdev" / ".env",
                ]
            for candidate in candidates:
                if candidate.is_file():
                    load_dotenv(candidate, override=False)

        def _get(key: str, default: Optional[str] = None) -> Optional[str]:
            return os.environ.get(key, default)

        extra_headers = {}
        referer = _get("OPENROUTER_HTTP_REFERER")
        title = _get("OPENROUTER_X_TITLE")
        if referer:
            extra_headers["HTTP-Referer"] = referer
        if title:
            extra_headers["X-Title"] = title

        return cls(
            openrouter_api_key=_get("OPENROUTER_API_KEY"),
            openrouter_base_url=_get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
            default_model=_get("POCKETDEV_DEFAULT_MODEL", "openrouter/auto"),
            workspace_root=_get("POCKETDEV_WORKSPACE_ROOT", "./workspace"),
            max_iterations=int(_get("POCKETDEV_MAX_ITERATIONS", "25") or "25"),
            command_timeout=int(_get("POCKETDEV_COMMAND_TIMEOUT", "120") or "120"),
            max_output_tokens=int(_get("POCKETDEV_MAX_OUTPUT_TOKENS", "4096") or "4096"),
            allow_network_exposure=_get("POCKETDEV_ALLOW_NETWORK_EXPOSURE", "false").lower()
            in ("1", "true", "yes"),
            allow_destructive_commands=_get("POCKETDEV_ALLOW_DESTRUCTIVE", "false").lower()
            in ("1", "true", "yes"),
            isolated_execution=_get("POCKETDEV_ISOLATED", "false").lower() in ("1", "true", "yes"),
            stream_responses=_get("POCKETDEV_STREAM", "true").lower() in ("1", "true", "yes"),
            syntax_theme=_get("POCKETDEV_SYNTAX_THEME", "monokai"),
            database_path=_get("POCKETDEV_DATABASE_PATH", "./pocketdev.db"),
            extra_headers=extra_headers,
        )

    def redact(self, text: str) -> str:
        """Redact the OpenRouter API key from a string."""
        if not self.openrouter_api_key:
            return text
        return text.replace(self.openrouter_api_key, "***REDACTED***")

    def is_configured(self) -> bool:
        return bool(self.openrouter_api_key)

    def save_api_key(self, api_key: str) -> Path:
        """Persist the API key in a private .env file without replacing other settings."""
        target = Path(__file__).resolve().parent / ".env"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("a", encoding="utf-8"):
                pass
        except OSError:
            target = Path.home() / ".config" / "pocketdev" / ".env"
            target.parent.mkdir(parents=True, exist_ok=True)

        lines = target.read_text(encoding="utf-8").splitlines() if target.exists() else []
        key_line = f"OPENROUTER_API_KEY={json.dumps(api_key)}"
        for index, line in enumerate(lines):
            if line.partition("=")[0].strip() == "OPENROUTER_API_KEY":
                lines[index] = key_line
                break
        else:
            lines.append(key_line)
        target.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
        try:
            target.chmod(0o600)
        except OSError:
            pass
        self.openrouter_api_key = api_key
        os.environ["OPENROUTER_API_KEY"] = api_key
        return target
