"""Deployment tools: Cloudflare Tunnel integration."""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import time
from typing import Optional

from ..security.validation import ValidationError, safe_port
from .base import Tool, ToolResult

_TUNNEL_URL_RE = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")


class DeploymentTools(Tool):
    """Expose local ports via Cloudflare Tunnel (cloudflared quick tunnels)."""

    name = "deployment"
    description = "Start/stop Cloudflare Tunnels and retrieve public URLs."

    def __init__(self, security=None, storage=None, config=None) -> None:
        super().__init__(security=security, storage=storage, config=config)
        self._tunnel_proc: Optional[asyncio.subprocess.Process] = None
        self._public_url: Optional[str] = None
        self._port: Optional[int] = None
        self._tunnel_log: list[str] = []

    def _log(self, tool_name, args, result, exit_code, duration_ms):
        if self.storage is not None:
            try:
                self.storage.log_tool_execution(
                    tool_name=tool_name,
                    arguments=args,
                    result=result,
                    exit_code=exit_code,
                    duration_ms=duration_ms,
                )
            except Exception:
                pass

    @staticmethod
    def _cloudflared() -> Optional[str]:
        return shutil.which("cloudflared")

    # ---- expose_port ----

    async def expose_port(self, port: int) -> ToolResult:
        start = time.time()
        try:
            safe_port(port)
        except ValidationError as exc:
            return ToolResult(False, error=str(exc))

        if self._tunnel_proc is not None:
            return ToolResult(False, error="A tunnel is already running")

        cf = self._cloudflared()
        if cf is None:
            return ToolResult(
                False,
                error="cloudflared not installed. Install with: pkg install cloudflared (Termux) or brew install cloudflared",
                metadata={"install_hint": True},
            )

        # Security: network exposure requires explicit permission
        if self.security is not None:
            perm = self.security.classify_command(f"cloudflared tunnel --url http://localhost:{port}")
            if not perm.allowed:
                return ToolResult(
                    False,
                    error=perm.reason,
                    metadata={"requires_approval": perm.requires_approval},
                )

        self._port = port
        self._tunnel_log = []
        self._public_url = None

        try:
            proc = await asyncio.create_subprocess_exec(
                cf,
                "tunnel",
                "--url",
                f"http://localhost:{port}",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            self._tunnel_proc = proc

            # Read a few lines from stderr to capture the URL quickly
            url = await self._capture_tunnel_url(proc, timeout=20)
            if url:
                self._public_url = url

            res = {
                "port": port,
                "public_url": self._public_url,
                "pid": proc.pid,
            }
            self._log("expose_port", {"port": port}, res, None, int((time.time() - start) * 1000))
            if self._public_url:
                return ToolResult(True, output=res)
            return ToolResult(
                True,
                output=res,
                error="Tunnel started but public URL not yet captured; check tunnel_status",
            )
        except Exception as exc:
            return ToolResult(False, error=f"expose_port failed: {exc}")

    async def _capture_tunnel_url(self, proc, timeout: int = 20) -> Optional[str]:
        """Read stderr until a trycloudflare URL appears or timeout."""
        try:
            import asyncio as _asyncio
            buffer = ""
            deadline = _asyncio.get_event_loop().time() + timeout
            while _asyncio.get_event_loop().time() < deadline:
                line = await _asyncio.wait_for(proc.stderr.readline(), timeout=2.0)
                if not line:
                    break
                text = line.decode("utf-8", errors="replace")
                self._tunnel_log.append(text.rstrip())
                buffer += text
                m = _TUNNEL_URL_RE.search(buffer)
                if m:
                    return m.group(0)
            return None
        except _asyncio.TimeoutError:
            return None

    # ---- stop_tunnel ----

    async def stop_tunnel(self) -> ToolResult:
        start = time.time()
        if self._tunnel_proc is None:
            return ToolResult(False, error="No tunnel running")
        try:
            self._tunnel_proc.kill()
            await self._tunnel_proc.wait()
            res = {"port": self._port, "public_url": self._public_url}
            proc = self._tunnel_proc
            self._tunnel_proc = None
            self._port = None
            url = self._public_url
            self._public_url = None
            self._log("stop_tunnel", {}, res, None, int((time.time() - start) * 1000))
            return ToolResult(True, output={**res, "stopped_url": url})
        except Exception as exc:
            return ToolResult(False, error=f"stop_tunnel failed: {exc}")

    # ---- get_public_url ----

    async def get_public_url(self) -> ToolResult:
        start = time.time()
        res = {
            "public_url": self._public_url,
            "port": self._port,
            "running": self._tunnel_proc is not None,
        }
        self._log("get_public_url", {}, res, None, int((time.time() - start) * 1000))
        return ToolResult(True, output=res, error=None if self._public_url else "no public URL available")

    # ---- tunnel_status ----

    async def tunnel_status(self) -> ToolResult:
        start = time.time()
        running = self._tunnel_proc is not None
        # Also check process return code if it has exited
        if self._tunnel_proc is not None:
            rc = self._tunnel_proc.returncode
            if rc is not None:
                running = False
                self._tunnel_proc = None
                self._public_url = None
        res = {
            "running": running,
            "port": self._port,
            "public_url": self._public_url,
            "cloudflared_installed": self._cloudflared() is not None,
            "recent_log": self._tunnel_log[-5:] if self._tunnel_log else [],
        }
        self._log("tunnel_status", {}, res, None, int((time.time() - start) * 1000))
        return ToolResult(True, output=res)
