from __future__ import annotations

from typing import Any

from troy.core.prompts import build_system_prompt
from troy.llm.base import Message
from troy.utils.logging import get_logger

log = get_logger(__name__)

# Default max conversation history length (in messages)
DEFAULT_MAX_HISTORY = 50


class ConversationManager:
    """Manages conversation history for the agent.

    Maintains the message list in OpenAI format, handles context window
    management, and injects the system prompt.
    """

    def __init__(self, max_history: int = DEFAULT_MAX_HISTORY):
        self._max_history = max_history
        self._messages: list[Message] = []
        self._system_prompt: str = ""
        self._refresh_system_prompt()

    def _refresh_system_prompt(self) -> None:
        """Refresh the system prompt with current environment info."""
        self._system_prompt = build_system_prompt()

    def add_user_message(self, content: str) -> None:
        """Add a user message to the history."""
        self._messages.append({"role": "user", "content": content})
        self._trim_history()

    def add_assistant_message(self, content: str) -> None:
        """Add an assistant (Troy) message to the history."""
        self._messages.append({"role": "assistant", "content": content})

    def add_assistant_tool_calls(self, tool_calls: list[dict[str, Any]]) -> None:
        """Add an assistant message with tool calls."""
        self._messages.append({
            "role": "assistant",
            "content": None,
            "tool_calls": tool_calls,
        })

    def add_tool_result(self, tool_call_id: str, content: str) -> None:
        """Add a tool result message."""
        self._messages.append({
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": content,
        })

    def get_messages(self) -> list[Message]:
        """Get the full message list including system prompt."""
        # Refresh system prompt for current time/state
        self._refresh_system_prompt()
        return [
            {"role": "system", "content": self._system_prompt},
            *self._messages,
        ]

    def _trim_history(self) -> None:
        """Trim conversation history to stay within max length.

        Preserves the most recent messages. Tool call/result pairs
        are kept together.
        """
        if len(self._messages) <= self._max_history:
            return

        # Keep the most recent messages
        excess = len(self._messages) - self._max_history
        self._messages = self._messages[excess:]

        # Ensure we don't start with an orphan tool result
        while self._messages and self._messages[0].get("role") == "tool":
            self._messages.pop(0)

        log.debug("conversation_trimmed", remaining=len(self._messages))

    def clear(self) -> None:
        """Clear all conversation history."""
        self._messages.clear()

    @property
    def message_count(self) -> int:
        return len(self._messages)
