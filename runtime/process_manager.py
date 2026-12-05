"""Runtime process management."""

from __future__ import annotations

import asyncio
import os
import signal
from typing import Optional


class ProcessManager:
    """Tracks and manages background processes started by PocketDev."""

    def __init__(self) -> None:
        self._processes: dict[int, asyncio.subprocess.Process] = {}

    def register(self, proc: asyncio.subprocess.Process) -> int:
        pid = proc.pid
        self._processes[pid] = proc
        return pid

    def unregister(self, pid: int) -> None:
        self._processes.pop(pid, None)

    def is_alive(self, pid: int) -> bool:
        proc = self._processes.get(pid)
        if proc is None:
            return False
        return proc.returncode is None

    def stop(self, pid: int) -> bool:
        proc = self._processes.get(pid)
        if proc is None:
            return False
        try:
            proc.kill()
            return True
        except Exception:
            return False

    def stop_all(self) -> None:
        for proc in list(self._processes.values()):
            try:
                proc.kill()
            except Exception:
                pass
        self._processes.clear()

    def list(self) -> list[dict]:
        out = []
        for pid, proc in self._processes.items():
            out.append({"pid": pid, "alive": proc.returncode is None})
        return out


def ensure_terminated(proc: Optional[asyncio.subprocess.Process]) -> None:
    if proc is None:
        return
    if proc.returncode is None:
        try:
            proc.kill()
        except Exception:
            pass
