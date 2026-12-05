"""PocketDev configuration management.

Configuration is loaded from environment variables and an optional .env file.
API keys are never hardcoded and are redacted from logs/UI.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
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
        if _HAS_DOTENV and env_file and os.path.exists(env_file):
            load_dotenv(env_file, override=False)
        elif _HAS_DOTENV:
            # Try default .env locations
            for candidate in (".env", os.path.join(os.getcwd(), ".env")):
                if os.path.exists(candidate):
                    load_dotenv(candidate, override=False)
                    break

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
