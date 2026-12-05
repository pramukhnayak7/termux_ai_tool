"""Server management: port detection and local health checks."""

from __future__ import annotations

import asyncio
import socket
import time
from typing import Optional

import httpx


def find_free_port(preferred: int = 8000) -> int:
    """Return a free local port, preferring `preferred` if available."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def is_port_listening(port: int, host: str = "127.0.0.1", timeout: float = 2.0) -> bool:
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout
        )
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False


async def wait_for_server(
    url: str,
    timeout: float = 30.0,
    interval: float = 1.0,
) -> bool:
    """Poll an HTTP URL until it responds successfully or times out."""
    import asyncio

    deadline = time.time() + timeout
    async with httpx.AsyncClient() as client:
        while time.time() < deadline:
            try:
                resp = await client.get(url, timeout=2.0)
                if resp.status_code < 500:
                    return True
            except Exception:
                pass
            await asyncio.sleep(interval)
    return False
