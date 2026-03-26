from __future__ import annotations

from typing import Any

from troy.llm.base import ToolCall
from troy.security.confirmation import ConfirmationProvider
from troy.security.risk import RiskAssessor
from troy.tools.registry import ToolRegistry
from troy.tools.schema import ToolResult
from troy.utils.logging import get_logger

log = get_logger(__name__)


class ToolExecutor:
    """Executes tool calls with risk assessment and user confirmation."""

    def __init__(
        self,
        registry: ToolRegistry,
        risk_assessor: RiskAssessor,
        confirmation_provider: ConfirmationProvider | None = None,
    ):
        self._registry = registry
        self._risk_assessor = risk_assessor
        self._confirmation = confirmation_provider

    def set_confirmation_provider(self, provider: ConfirmationProvider) -> None:
        """Set or update the confirmation provider (injected from UI layer)."""
        self._confirmation = provider

    async def execute(self, tool_call: ToolCall) -> ToolResult:
        """Execute a tool call with full risk check pipeline.

        1. Look up tool in registry
        2. Assess risk level
        3. Request confirmation if needed
        4. Execute the tool handler
        5. Return result
        """
        # 1. Look up tool
        registered = self._registry.get_tool(tool_call.name)
        if registered is None:
            log.warning("tool_not_found", name=tool_call.name)
            return ToolResult(
                success=False,
                message=f"Tool '{tool_call.name}' not found.",
                error="tool_not_found",
            )

        definition = registered.definition
        handler = registered.handler

        # 2. Assess risk
        assessment = self._risk_assessor.assess(
            tool_call.name, tool_call.arguments
        )

        log.info(
            "tool_execute",
            name=tool_call.name,
            risk_level=assessment.level.name,
            requires_confirmation=assessment.requires_confirmation,
        )

        # 3. Request confirmation if needed
        if assessment.requires_confirmation:
            if self._confirmation is None:
                log.warning("no_confirmation_provider", tool=tool_call.name)
                return ToolResult(
                    success=False,
                    message="Operation requires confirmation but no UI is available.",
                    error="no_confirmation_provider",
                )

            # Format confirmation message
            if definition.confirm_template:
                try:
                    action_desc = definition.confirm_template.format(
                        **tool_call.arguments
                    )
                except (KeyError, IndexError):
                    action_desc = (
                        f"Execute {tool_call.name} with args: {tool_call.arguments}"
                    )
            else:
                action_desc = (
                    f"Execute {tool_call.name} with args: {tool_call.arguments}"
                )

            approved = await self._confirmation.confirm(
                action=action_desc,
                risk_level=assessment.level,
                details=tool_call.arguments,
            )

            if not approved:
                log.info("tool_cancelled_by_user", name=tool_call.name)
                return ToolResult(
                    success=False,
                    message="Operation cancelled by user.",
                    error="user_cancelled",
                )

        # 4. Execute the tool handler
        try:
            result = await handler(**tool_call.arguments)
            log.info(
                "tool_result",
                name=tool_call.name,
                success=result.success,
            )
            return result
        except Exception as e:
            log.error(
                "tool_execution_error",
                name=tool_call.name,
                error=str(e),
                exc_info=True,
            )
            return ToolResult(
                success=False,
                message=f"Tool execution failed: {e}",
                error=str(e),
            )
