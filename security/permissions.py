"""Security: permissions, path validation, command restrictions, audit helpers."""

from __future__ import annotations

import os
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# Destructive / dangerous command patterns that require explicit approval.
DESTRUCTIVE_PATTERNS = [
    r"\brm\b",
    r"\brmdir\b",
    r"\bdel\b",
    r"\bformat\b",
    r"\bmkfs\b",
    r"\bdd\b",
    r"\b>:",
    r"\btruncate\b",
    r"\bchmod\b",
    r"\bchown\b",
    r"\bsudo\b",
    r"\bsu\b",
    r"\bmount\b",
    r"\bumount\b",
    r"\biptables\b",
    r"\bnft\b",
    r"\bshutdown\b",
    r"\breboot\b",
    r"\bhalt\b",
    r"\bpoweroff\b",
    r"\bkill\b\s+(-\w+\s+)?\d",
    r"\bpkill\b",
    r"\bkillall\b",
    r"\bcurl\s.*\|\s*sh\b",
    r"\bcurl\s.*\|\s*bash\b",
    r"\bwget\s.*\|\s*sh\b",
    r"\bwget\s.*\|\s*bash\b",
    r"\beval\b",
    r"\bexec\b",
]

# Network exposure commands (tunnels) require explicit user permission.
NETWORK_EXPOSURE_PATTERNS = [
    r"\bcloudflared\b",
    r"\bngrok\b",
    r"\blocalhost\.run\b",
    r"\bserveo\b",
]

# Commands generally safe to run without special approval.
SAFE_PREFIXES = (
    "ls", "find", "cat", "head", "tail", "grep", "pwd", "whoami", "which",
    "file", "stat", "du", "df", "ps", "top", "git", "python", "node", "go",
    "npm", "npx", "pip", "pip3", "mkdir", "touch", "cp", "mv",
)


@dataclass
class PermissionResult:
    allowed: bool
    reason: str
    requires_approval: bool = False
    redacted_command: str = ""


class SecurityPolicy:
    """Central security policy for PocketDev."""

    def __init__(
        self,
        workspace_root: str,
        allow_network_exposure: bool = False,
        allow_destructive_commands: bool = False,
        command_timeout: int = 120,
    ) -> None:
        self.workspace_root = os.path.abspath(workspace_root)
        self.allow_network_exposure = allow_network_exposure
        self.allow_destructive_commands = allow_destructive_commands
        self.command_timeout = command_timeout
        self._compiled_destructive = [re.compile(p, re.IGNORECASE) for p in DESTRUCTIVE_PATTERNS]
        self._compiled_network = [re.compile(p, re.IGNORECASE) for p in NETWORK_EXPOSURE_PATTERNS]

    # ---- filesystem ----

    def resolve_and_validate(self, project_path: str, target: str) -> tuple[bool, str, Optional[str]]:
        """Resolve a target path inside a project. Returns (ok, resolved_path_or_error, reason)."""
        project_abs = os.path.abspath(project_path)
        # Ensure project itself is within workspace root
        try:
            project_abs = os.path.realpath(project_abs)
        except Exception:
            return False, "", "cannot resolve project path"
        if not self._is_within(self.workspace_root, project_abs):
            return False, "", "project path is outside workspace root"

        # Resolve target relative to project
        target_abs = os.path.realpath(os.path.join(project_abs, target))
        if not self._is_within(project_abs, target_abs):
            return False, "", "target path escapes project directory (path traversal)"
        return True, target_abs, ""

    @staticmethod
    def _is_within(parent: str, child: str) -> bool:
        parent = os.path.realpath(parent) + os.sep
        child = os.path.realpath(child)
        return child == os.path.realpath(parent)[:-1] or child.startswith(parent)

    def is_path_restricted(self, path: str) -> bool:
        """True if path touches sensitive system locations."""
        sensitive = (
            "/etc/", "/var/", "/usr/", "/bin/", "/sbin/", "/boot/",
            "/root/", "/proc/", "/sys/", "/dev/", "/opt/", "/home/",
            "/data/data/com.termux/files/usr/",
        )
        ap = os.path.abspath(path)
        return any(ap.startswith(s) for s in sensitive)

    # ---- commands ----

    def classify_command(self, command: str) -> PermissionResult:
        """Classify a shell command for safety."""
        cmd = command.strip()
        redacted = self.redact_secrets(cmd)

        # Empty
        if not cmd:
            return PermissionResult(False, "empty command")

        # First token
        try:
            tokens = shlex.split(cmd)
        except ValueError as exc:
            return PermissionResult(False, f"cannot parse command: {exc}")
        if not tokens:
            return PermissionResult(False, "empty command")

        first = tokens[0].lower()

        # Network exposure
        if any(p.search(cmd) for p in self._compiled_network):
            if not self.allow_network_exposure:
                return PermissionResult(
                    False,
                    "network exposure (tunnel) requires explicit permission",
                    requires_approval=True,
                    redacted_command=redacted,
                )
            return PermissionResult(True, "network exposure allowed", redacted_command=redacted)

        # Destructive
        if any(p.search(cmd) for p in self._compiled_destructive):
            if not self.allow_destructive_commands:
                return PermissionResult(
                    False,
                    "destructive command requires explicit approval",
                    requires_approval=True,
                    redacted_command=redacted,
                )
            return PermissionResult(True, "destructive command allowed", redacted_command=redacted)

        # Unknown / potentially unsafe binary not in safe list
        # We allow execution but log it; the sandbox flag governs isolation.
        return PermissionResult(True, "command allowed", redacted_command=redacted)

    @staticmethod
    def redact_secrets(text: str) -> str:
        """Redact common secret patterns (API keys, tokens, passwords)."""
        import re as _re

        patterns = [
            (r"(sk-[A-Za-z0-9_\-]{20,})", "***REDACTED***"),
            (r"(OR-[A-Za-z0-9_\-]{20,})", "***REDACTED***"),
            (r"(?i)(api[_-]?key\s*[:=]\s*)([^\s]+)", r"\1***REDACTED***"),
            (r"(?i)(password\s*[:=]\s*)([^\s]+)", r"\1***REDACTED***"),
            (r"(?i)(token\s*[:=]\s*)([^\s]+)", r"\1***REDACTED***"),
            (r"(?i)(secret\s*[:=]\s*)([^\s]+)", r"\1***REDACTED***"),
        ]
        out = text
        for pat, repl in patterns:
            out = _re.sub(pat, repl, out)
        return out
