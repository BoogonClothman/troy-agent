from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def get_project_root() -> Path:
    """Return the project root directory.

    All config/data paths are resolved relative to this anchor.
    This is the directory containing the troy/ package (i.e., two levels
    up from this file: troy/core/config.py -> troy/ -> project_root/).
    """
    return Path(__file__).resolve().parents[2]


# Anchor all relative paths to project root, not CWD
PROJECT_ROOT = get_project_root()


class RateLimitConfig(BaseModel):
    requests_per_minute: int = 30
    tokens_per_minute: int = 100_000


class LLMConfig(BaseModel):
    provider: str = "openai_compat"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    temperature: float = 0.7
    max_tokens: int = 4096
    max_tool_rounds: int = 10
    rate_limit: RateLimitConfig = Field(default_factory=RateLimitConfig)


class SecurityConfig(BaseModel):
    auto_approve_level: str = "LOW"


class UIConfig(BaseModel):
    theme: str = "dark"
    language: str = "zh-CN"
    show_tool_details: bool = True


class LogConfig(BaseModel):
    level: str = "INFO"
    file: str = "logs/troy.log"


def _load_toml_defaults() -> dict[str, Any]:
    """Load default configuration from config/default.toml."""
    config_path = PROJECT_ROOT / "config" / "default.toml"
    if config_path.exists():
        with open(config_path, "rb") as f:
            return tomllib.load(f)
    return {}


def _strip_empty(d: dict[str, Any]) -> None:
    """Recursively remove empty-string values from a dict.

    This allows environment variables to fill in values that are left
    blank in TOML defaults (e.g., api_key = "").
    """
    keys_to_remove = []
    for key, value in d.items():
        if isinstance(value, dict):
            _strip_empty(value)
            if not value:
                keys_to_remove.append(key)
        elif value == "":
            keys_to_remove.append(key)
    for key in keys_to_remove:
        del d[key]


class TroyConfig(BaseSettings):
    """Main configuration for Troy Agent.

    Priority: environment variables > .env file > config/default.toml defaults.
    """

    model_config = SettingsConfigDict(
        env_prefix="TROY_",
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    llm: LLMConfig = Field(default_factory=LLMConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    logging: LogConfig = Field(default_factory=LogConfig)

    @classmethod
    def load(cls) -> TroyConfig:
        """Load config with TOML defaults merged with env overrides.

        TOML provides non-sensitive defaults (model, temperature, etc.).
        Sensitive/per-user values (api_key) come from .env / environment.
        Empty strings in TOML are stripped so env vars can fill them in.
        """
        toml_data = _load_toml_defaults()
        _strip_empty(toml_data)
        return cls(**toml_data)

    def resolve_path(self, relative_path: str) -> Path:
        """Resolve a config path relative to project root."""
        p = Path(relative_path)
        if p.is_absolute():
            return p
        return PROJECT_ROOT / p
