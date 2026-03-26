from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Protocol, runtime_checkable


@dataclass
class ToolCall:
    """A tool call requested by the LLM."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class TokenUsage:
    """Token usage information from LLM response."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class LLMResponse:
    """Complete response from an LLM chat call."""

    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)


@dataclass
class LLMStreamChunk:
    """A single chunk from a streaming LLM response."""

    content_delta: str | None = None
    tool_call_delta: dict[str, Any] | None = None
    is_final: bool = False


# Message type following OpenAI format
Message = dict[str, Any]


@runtime_checkable
class LLMProvider(Protocol):
    """Protocol for LLM provider implementations."""

    @property
    def model_name(self) -> str:
        """Return the model name being used."""
        ...

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """Send a chat completion request.

        Args:
            messages: Conversation history in OpenAI message format.
            tools: Tool definitions in OpenAI function-calling format.
            **kwargs: Additional provider-specific parameters.

        Returns:
            LLMResponse with content and/or tool calls.
        """
        ...

    async def stream_chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Send a streaming chat completion request.

        Args:
            messages: Conversation history in OpenAI message format.
            tools: Tool definitions in OpenAI function-calling format.
            **kwargs: Additional provider-specific parameters.

        Yields:
            LLMStreamChunk with incremental content or tool call deltas.
        """
        ...
        # Make it a valid async generator for type checking
        if False:  # pragma: no cover
            yield LLMStreamChunk()
