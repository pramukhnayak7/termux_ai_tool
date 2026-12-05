"""Input validation for tool arguments."""

from __future__ import annotations

import os
import re
from typing import Any


class ValidationError(ValueError):
    """Raised when tool arguments fail validation."""


def require_non_empty(value: Any, field_name: str) -> str:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        raise ValidationError(f"{field_name} must not be empty")
    return str(value)


def require_positive_int(value: Any, field_name: str) -> int:
    try:
        iv = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a positive integer")
    if iv <= 0:
        raise ValidationError(f"{field_name} must be a positive integer")
    return iv


def safe_project_name(value: Any) -> str:
    name = require_non_empty(value, "project name")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValidationError(
            "project name may only contain letters, numbers, underscore, hyphen and dot"
        )
    if name in (".", ".."):
        raise ValidationError("invalid project name")
    return name


def safe_port(value: Any) -> int:
    port = require_positive_int(value, "port")
    if port > 65535:
        raise ValidationError("port must be between 1 and 65535")
    return port


def safe_path_component(value: Any, field_name: str = "path") -> str:
    comp = require_non_empty(value, field_name)
    # Allow "." meaning the current directory
    if comp == ".":
        return comp
    # Reject path traversal, absolute paths, and home shortcuts
    if comp.startswith("/") or comp.startswith("~"):
        raise ValidationError(f"{field_name} contains disallowed path component")
    segments = comp.replace("\\", "/").split("/")
    if any(seg in ("", "..") for seg in segments):
        raise ValidationError(f"{field_name} contains disallowed path component")
    return comp


def safe_command(value: Any) -> str:
    cmd = require_non_empty(value, "command")
    # Null bytes and shell injection characters are not stripped; the security
    # policy classifies them. We only reject truly malformed input here.
    if "\x00" in cmd:
        raise ValidationError("command contains null byte")
    return cmd
