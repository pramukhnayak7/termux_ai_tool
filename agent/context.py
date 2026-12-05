"""Context management: conversation history, token estimation, trimming."""

from __future__ import annotations

from typing import Optional

try:
    import tiktoken  # type: ignore

    _HAS_TIKTOKEN = True
except Exception:  # pragma: no cover - optional
    tiktoken = None
    _HAS_TIKTOKEN = False


class ContextManager:
    """Manages the LLM conversation context and trims it to fit the window."""

    def __init__(self, model: str = "openrouter/auto", max_tokens: int = 12000) -> None:
        self.model = model
        self.max_tokens = max_tokens
        try:
            self._enc = tiktoken.get_encoding("cl100k_base")
        except Exception:
            self._enc = None

    def count_tokens(self, text: str) -> int:
        if _HAS_TIKTOKEN and tiktoken is not None:
            try:
                if self._enc is None:
                    self._enc = tiktoken.get_encoding("cl100k_base")
                return len(self._enc.encode(text))
            except Exception:
                pass
        # Rough fallback: ~4 chars per token
        return max(1, len(text) // 4)

    def count_messages(self, messages: list[dict]) -> int:
        total = 0
        for m in messages:
            total += self.count_tokens(m.get("role", ""))
            total += self.count_tokens(m.get("content") or "")
            for tc in m.get("tool_calls") or []:
                total += self.count_tokens(str(tc))
            total += 4  # per-message overhead
        return total

    def trim(self, messages: list[dict], keep_last: int = 4) -> list[dict]:
        """Trim older messages to fit within max_tokens, keeping the system + last N."""
        if not messages:
            return messages
        total = self.count_messages(messages)
        if total <= self.max_tokens:
            return messages

        # Always keep the first message if it's a system message
        result = []
        if messages and messages[0].get("role") == "system":
            result.append(messages[0])
            rest = messages[1:]
        else:
            rest = messages

        # Keep last `keep_last` messages, then extend backward while under budget
        window = list(rest[-keep_last:]) if rest else []
        idx = len(rest) - keep_last - 1
        while idx >= 0:
            candidate = [rest[idx]] + window
            if self.count_messages(result + candidate) > self.max_tokens:
                break
            window = candidate
            idx -= 1
        return result + window
