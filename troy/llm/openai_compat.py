from __future__ import annotations

import asyncio
import json
import time
from typing import Any, AsyncIterator

from openai import AsyncOpenAI

from troy.llm.base import (
    LLMResponse,
    LLMStreamChunk,
    Message,
    TokenUsage,
    ToolCall,
)
from troy.utils.logging import get_logger

log = get_logger(__name__)


class RateLimiter:
    """Simple token-bucket style rate limiter for API calls."""

    def __init__(self, requests_per_minute: int = 30):
        self._rpm = requests_per_minute
        self._semaphore = asyncio.Semaphore(requests_per_minute)
        self._timestamps: list[float] = []

    async def acquire(self) -> None:
        """Wait until a request slot is available."""
        now = time.monotonic()
        # Clean timestamps older than 60 seconds
        self._timestamps = [t for t in self._timestamps if now - t < 60.0]

        if len(self._timestamps) >= self._rpm:
            # Wait until the oldest request expires
            sleep_time = 60.0 - (now - self._timestamps[0])
            if sleep_time > 0:
                log.debug("rate_limit_wait", sleep_seconds=round(sleep_time, 2))
                await asyncio.sleep(sleep_time)

        self._timestamps.append(time.monotonic())


class OpenAICompatProvider:
    """LLM provider for any OpenAI-compatible API (GLM, DeepSeek, custom servers)."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        requests_per_minute: int = 30,
    ):
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._client = AsyncOpenAI(
            base_url=base_url,
            api_key=api_key,
        )
        self._rate_limiter = RateLimiter(requests_per_minute)

    @property
    def model_name(self) -> str:
        return self._model

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """Send a chat completion request."""
        await self._rate_limiter.acquire()

        request_kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": kwargs.get("temperature", self._temperature),
            "max_tokens": kwargs.get("max_tokens", self._max_tokens),
        }

        if tools:
            request_kwargs["tools"] = tools
            request_kwargs["tool_choice"] = "auto"

        log.debug(
            "llm_request",
            model=self._model,
            message_count=len(messages),
            tool_count=len(tools) if tools else 0,
        )

        response = await self._client.chat.completions.create(**request_kwargs)

        choice = response.choices[0]
        message = choice.message

        # Parse tool calls if present
        tool_calls: list[ToolCall] = []
        if message.tool_calls:
            for tc in message.tool_calls:
                try:
                    args = json.loads(tc.function.arguments)
                except (json.JSONDecodeError, TypeError):
                    args = {}
                tool_calls.append(
                    ToolCall(
                        id=tc.id,
                        name=tc.function.name,
                        arguments=args,
                    )
                )

        usage = TokenUsage()
        if response.usage:
            usage = TokenUsage(
                prompt_tokens=response.usage.prompt_tokens,
                completion_tokens=response.usage.completion_tokens,
                total_tokens=response.usage.total_tokens,
            )

        log.debug(
            "llm_response",
            has_content=message.content is not None,
            tool_call_count=len(tool_calls),
            total_tokens=usage.total_tokens,
        )

        return LLMResponse(
            content=message.content,
            tool_calls=tool_calls,
            usage=usage,
        )

    async def stream_chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Send a streaming chat completion request."""
        await self._rate_limiter.acquire()

        request_kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": kwargs.get("temperature", self._temperature),
            "max_tokens": kwargs.get("max_tokens", self._max_tokens),
            "stream": True,
        }

        if tools:
            request_kwargs["tools"] = tools
            request_kwargs["tool_choice"] = "auto"

        stream = await self._client.chat.completions.create(**request_kwargs)

        async for chunk in stream:
            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta
            is_final = chunk.choices[0].finish_reason is not None

            content_delta = delta.content if delta.content else None

            tool_call_delta = None
            if delta.tool_calls:
                tc = delta.tool_calls[0]
                tool_call_delta = {
                    "index": tc.index,
                    "id": tc.id,
                    "name": getattr(tc.function, "name", None),
                    "arguments": getattr(tc.function, "arguments", ""),
                }

            yield LLMStreamChunk(
                content_delta=content_delta,
                tool_call_delta=tool_call_delta,
                is_final=is_final,
            )
