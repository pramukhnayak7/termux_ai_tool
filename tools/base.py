"""Base classes for PocketDev tools."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ToolResult:
    """Standard result from a tool execution."""

    success: bool
    output: Any = None
    error: Optional[str] = None
    exit_code: Optional[int] = None
    duration_ms: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms,
            "metadata": self.metadata,
        }


class Tool:
    """Base class for a PocketDev tool."""

    name: str = ""
    description: str = ""
    schema: dict = {}

    def __init__(self, security=None, storage=None, config=None) -> None:
        self.security = security
        self.storage = storage
        self.config = config

    async def execute(self, **kwargs: Any) -> ToolResult:
        raise NotImplementedError

    def validate(self, **kwargs: Any) -> None:
        """Validate arguments; raise ValueError on failure."""
        return None
