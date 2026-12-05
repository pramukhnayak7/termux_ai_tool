"""OpenRouter LLM provider integration."""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncIterator, Optional

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger("pocketdev.providers.openrouter")


class OpenRouterError(RuntimeError):
    """Raised on OpenRouter API failures."""


class OpenRouterProvider:
    """Async client for OpenRouter chat/completions with tool calling."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://openrouter.ai/api/v1",
        default_model: str = "openrouter/auto",
        extra_headers: Optional[dict[str, str]] = None,
        timeout: float = 120.0,
        max_retries: int = 3,
        max_output_tokens: int = 4096,
    ) -> None:
        if not api_key:
            raise OpenRouterError("OpenRouter API key is required")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.extra_headers = extra_headers or {}
        self.timeout = timeout
        self.max_retries = max_retries
        self.max_output_tokens = max(256, int(max_output_tokens))
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                **self.extra_headers,
            }
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=headers,
                timeout=self.timeout,
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    # ---- chat completion (non-streaming) ----

    async def chat(
        self,
        messages: list[dict],
        model: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        tool_choice: str = "auto",
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
        stream: bool = False,
    ) -> dict:
        payload: dict[str, Any] = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice
        payload["max_tokens"] = max_tokens or self.max_output_tokens

        client = await self._get_client()
        try:
            resp = await client.post("/chat/completions", json=payload)
        except httpx.HTTPError as exc:
            logger.error("OpenRouter request failed: %s", exc)
            raise OpenRouterError(f"OpenRouter request failed: {exc}") from exc

        if resp.status_code >= 400:
            body = resp.text[:2000]
            logger.error("OpenRouter error %d: %s", resp.status_code, body)
            raise OpenRouterError(f"OpenRouter API error {resp.status_code}: {body}")

        data = resp.json()
        logger.debug("OpenRouter response: %s", self._safe_log(data))
        return data

    async def chat_stream(
        self,
        messages: list[dict],
        model: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        tool_choice: str = "auto",
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[dict]:
        """Yield SSE chunks as dicts."""
        payload: dict[str, Any] = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice
        payload["max_tokens"] = max_tokens or self.max_output_tokens

        client = await self._get_client()
        try:
            async with client.stream("POST", "/chat/completions", json=payload) as resp:
                if resp.status_code >= 400:
                    body = (await resp.aread()).decode(errors="replace")[:2000]
                    logger.error("OpenRouter stream error %d: %s", resp.status_code, body)
                    raise OpenRouterError(
                        f"OpenRouter API error {resp.status_code}: {body}"
                    )
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data = line[6:]
                        if data.strip() == "[DONE]":
                            break
                        try:
                            yield json.loads(data)
                        except json.JSONDecodeError:
                            logger.warning("Non-JSON SSE line: %s", data[:200])
        except httpx.HTTPError as exc:
            logger.error("OpenRouter stream failed: %s", exc)
            raise OpenRouterError(f"OpenRouter stream failed: {exc}") from exc

    # ---- tool calling helper ----

    async def call_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
        stream: bool = False,
    ) -> dict:
        return await self.chat(
            messages=messages,
            model=model,
            tools=tools,
            tool_choice="required" if tools else "auto",
            temperature=temperature,
            max_tokens=max_tokens,
            stream=stream,
        )

    @staticmethod
    def extract_text(response: dict) -> str:
        """Extract assistant text content from a response."""
        try:
            choice = response["choices"][0]
            message = choice.get("message", {})
            content = message.get("content")
            if content is None:
                return ""
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                # Some compatible providers return text as structured content blocks.
                text_parts = []
                for part in content:
                    if isinstance(part, str):
                        text_parts.append(part)
                    elif isinstance(part, dict) and isinstance(part.get("text"), str):
                        text_parts.append(part["text"])
                if text_parts:
                    return "\n".join(text_parts)
            # Keep structured provider responses safe for SQLite and chat context.
            return json.dumps(content, ensure_ascii=False, default=str)
        except (KeyError, IndexError, TypeError):
            return ""

    @staticmethod
    def extract_tool_calls(response: dict) -> list[dict]:
        """Extract tool_calls from a response."""
        try:
            choice = response["choices"][0]
            message = choice.get("message", {})
            calls = message.get("tool_calls") or []
            out = []
            for c in calls:
                out.append(
                    {
                        "id": c.get("id"),
                        "type": c.get("type", "function"),
                        "name": c.get("function", {}).get("name"),
                        "arguments": c.get("function", {}).get("arguments", "{}"),
                    }
                )
            return out
        except (KeyError, IndexError, TypeError):
            return []

    @staticmethod
    def token_usage(response: dict) -> Optional[dict]:
        return response.get("usage")

    @staticmethod
    def _safe_log(data: dict) -> dict:
        """Redact-ish copy for logging (drop message content lengths only)."""
        # We keep it minimal; real redaction done by caller if needed.
        safe = dict(data)
        choices = safe.get("choices")
        if isinstance(choices, list):
            safe_choices = []
            for ch in choices:
                ch = dict(ch)
                msg = ch.get("message")
                if isinstance(msg, dict):
                    msg = dict(msg)
                    if "content" in msg and isinstance(msg["content"], str):
                        msg["content"] = f"<{len(msg['content'])} chars>"
                    if "tool_calls" in msg:
                        msg["tool_calls"] = f"<{len(msg['tool_calls'])} calls>"
                ch["message"] = msg
                safe_choices.append(ch)
            safe["choices"] = safe_choices
        return safe


# Retry decorator for transient failures
def retryable(fn):
    return retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.HTTPError, OpenRouterError)),
    )(fn)
