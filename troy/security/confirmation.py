from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from troy.security.risk import RiskLevel


@runtime_checkable
class ConfirmationProvider(Protocol):
    """Protocol for requesting user confirmation on risky operations.

    UI-agnostic: TUI implements via modal dialog, CLI via input(),
    Web UI via WebSocket, etc.
    """

    async def confirm(
        self,
        action: str,
        risk_level: RiskLevel,
        details: dict[str, Any],
    ) -> bool:
        """Request user confirmation for a risky operation.

        Args:
            action: Human-readable description of the action to be performed.
            risk_level: The assessed risk level of the operation.
            details: Tool arguments and other context details.

        Returns:
            True if the user approves, False if they decline.
        """
        ...
