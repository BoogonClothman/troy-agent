from __future__ import annotations

from troy.core.config import LLMConfig
from troy.llm.base import LLMProvider
from troy.llm.ollama import OllamaProvider
from troy.llm.openai_compat import OpenAICompatProvider
from troy.utils.logging import get_logger

log = get_logger(__name__)


def create_provider(config: LLMConfig) -> LLMProvider:
    """Create an LLM provider based on configuration.

    Args:
        config: LLM configuration section (includes api_key, base_url, model, etc.)

    Returns:
        An LLMProvider instance.
    """
    provider_type = config.provider.lower()

    if provider_type == "ollama":
        log.info("llm_init", provider="ollama", model=config.model)
        return OllamaProvider(
            model=config.model,
            base_url=config.base_url or "http://localhost:11434/v1/",
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    # Default: openai_compat (covers any OpenAI-compatible API)
    log.info(
        "llm_init",
        provider="openai_compat",
        model=config.model,
        base_url=config.base_url,
    )
    return OpenAICompatProvider(
        base_url=config.base_url,
        api_key=config.api_key,
        model=config.model,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        requests_per_minute=config.rate_limit.requests_per_minute,
    )
