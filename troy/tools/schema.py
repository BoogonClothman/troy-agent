from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Awaitable


class RiskLevel(IntEnum):
    """Risk level for tool operations."""

    LOW = 0       # Read-only, creation - auto-approve
    MEDIUM = 1    # Reversible modifications - require confirmation
    HIGH = 2      # Irreversible / wide impact - require confirmation + details
    CRITICAL = 3  # System-level dangerous - double confirmation


@dataclass
class ToolDefinition:
    """Metadata describing a registered tool."""

    name: str
    description: str
    parameters: dict[str, Any]
    risk_level: RiskLevel = RiskLevel.LOW
    category: str = ""
    confirm_template: str = ""

    def to_openai_tool(self) -> dict[str, Any]:
        """Convert to OpenAI function-calling format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class ToolResult:
    """Result from executing a tool."""

    success: bool
    message: str
    data: Any = None
    error: str | None = None

    def to_llm_message(self) -> str:
        """Format result for LLM consumption."""
        if self.success:
            if self.data is not None:
                return f"{self.message}\n\nData: {self.data}"
            return self.message
        return f"Error: {self.error or self.message}"


# Type alias for tool handler functions
ToolHandler = Callable[..., Awaitable[ToolResult]]


@dataclass
class RegisteredTool:
    """A tool registered in the registry with its handler and definition."""

    definition: ToolDefinition
    handler: ToolHandler
