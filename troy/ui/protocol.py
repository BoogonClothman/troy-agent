from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from troy.core.agent import AgentEvent


@runtime_checkable
class UIProvider(Protocol):
    """Protocol for UI implementations.

    Decouples the agent from any specific UI framework.
    TUI, CLI, Web, and Voice interfaces all implement this protocol.
    """

    async def display_event(self, event: AgentEvent) -> None:
        """Display an agent event to the user."""
        ...

    async def get_user_input(self) -> str:
        """Get input from the user."""
        ...

    async def run(self) -> None:
        """Start the UI main loop."""
        ...
