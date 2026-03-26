from __future__ import annotations

from typing import Any, AsyncIterator

from troy.llm.base import LLMResponse, LLMStreamChunk, Message
from troy.llm.openai_compat import OpenAICompatProvider
from troy.utils.logging import get_logger

log = get_logger(__name__)

# Default Ollama OpenAI-compatible endpoint
OLLAMA_BASE_URL = "http://localhost:11434/v1/"
OLLAMA_DEFAULT_MODEL = "qwen2.5:7b"


class OllamaProvider:
    """LLM provider for Ollama local models via OpenAI-compatible API."""

    def __init__(
        self,
        model: str = OLLAMA_DEFAULT_MODEL,
        base_url: str = OLLAMA_BASE_URL,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ):
        self._inner = OpenAICompatProvider(
            base_url=base_url,
            api_key="ollama",  # Ollama doesn't need a real key
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            requests_per_minute=999,  # No rate limit for local
        )

    @property
    def model_name(self) -> str:
        return self._inner.model_name

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        return await self._inner.chat(messages, tools, **kwargs)

    async def stream_chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[LLMStreamChunk]:
        async for chunk in self._inner.stream_chat(messages, tools, **kwargs):
            yield chunk
