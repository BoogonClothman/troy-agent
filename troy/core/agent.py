from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, AsyncIterator

from troy.core.conversation import ConversationManager
from troy.llm.base import LLMProvider, ToolCall
from troy.security.risk import RiskLevel
from troy.tools.executor import ToolExecutor
from troy.tools.registry import ToolRegistry
from troy.tools.schema import ToolResult
from troy.utils.logging import get_logger

log = get_logger(__name__)


class AgentEventType(Enum):
    """Types of events emitted by the agent during processing."""

    THINKING = auto()       # Agent is calling LLM
    TOOL_CALL = auto()      # Agent is about to execute a tool
    TOOL_RESULT = auto()    # Tool execution completed
    CONFIRMATION = auto()   # Waiting for user confirmation
    RESPONSE = auto()       # Final text response from agent
    ERROR = auto()          # An error occurred


@dataclass
class AgentEvent:
    """An event emitted during agent message processing."""

    type: AgentEventType
    data: dict[str, Any]

    @property
    def text(self) -> str:
        return self.data.get("text", "")


class TroyAgent:
    """The central orchestrator of Troy Agent.

    Implements the ReAct (Reasoning + Acting) loop:
    1. User input -> LLM
    2. LLM responds with text and/or tool calls
    3. Tools are executed (with risk checks)
    4. Tool results fed back to LLM
    5. Repeat until LLM gives final text response
    """

    def __init__(
        self,
        llm: LLMProvider,
        tool_registry: ToolRegistry,
        tool_executor: ToolExecutor,
        conversation: ConversationManager,
        max_tool_rounds: int = 10,
    ):
        self._llm = llm
        self._registry = tool_registry
        self._executor = tool_executor
        self._conversation = conversation
        self._max_tool_rounds = max_tool_rounds

    @property
    def conversation(self) -> ConversationManager:
        return self._conversation

    async def process_message(self, user_input: str) -> AsyncIterator[AgentEvent]:
        """Process a user message through the ReAct loop.

        Yields AgentEvents as the agent thinks, calls tools, and responds.
        """
        # Add user message to conversation
        self._conversation.add_user_message(user_input)

        # Get tool definitions for LLM
        tools = self._registry.get_openai_tools()

        for round_num in range(self._max_tool_rounds):
            # Signal that we're thinking
            yield AgentEvent(
                type=AgentEventType.THINKING,
                data={"round": round_num + 1},
            )

            # Call LLM
            try:
                messages = self._conversation.get_messages()
                response = await self._llm.chat(messages, tools if tools else None)
            except Exception as e:
                log.error("llm_call_failed", error=str(e), exc_info=True)
                yield AgentEvent(
                    type=AgentEventType.ERROR,
                    data={"text": f"LLM call failed: {e}", "error": str(e)},
                )
                return

            # If LLM returned content without tool calls, we're done
            if response.content and not response.tool_calls:
                self._conversation.add_assistant_message(response.content)
                yield AgentEvent(
                    type=AgentEventType.RESPONSE,
                    data={"text": response.content},
                )
                return

            # If LLM returned tool calls, execute them
            if response.tool_calls:
                # Add assistant message with tool calls to conversation
                self._conversation.add_assistant_tool_calls([
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": _serialize_args(tc.arguments),
                        },
                    }
                    for tc in response.tool_calls
                ])

                # Execute each tool call
                for tc in response.tool_calls:
                    yield AgentEvent(
                        type=AgentEventType.TOOL_CALL,
                        data={
                            "tool_name": tc.name,
                            "arguments": tc.arguments,
                            "tool_call_id": tc.id,
                        },
                    )

                    # Get tool definition for risk assessment
                    registered = self._registry.get_tool(tc.name)
                    default_risk = (
                        registered.definition.risk_level
                        if registered
                        else RiskLevel.CRITICAL
                    )

                    # Execute with risk check
                    result = await self._executor.execute(tc)

                    # Add tool result to conversation
                    self._conversation.add_tool_result(
                        tc.id, result.to_llm_message()
                    )

                    yield AgentEvent(
                        type=AgentEventType.TOOL_RESULT,
                        data={
                            "tool_name": tc.name,
                            "tool_call_id": tc.id,
                            "success": result.success,
                            "message": result.message,
                            "data": result.data,
                        },
                    )

                # If there's also content alongside tool calls, emit it
                if response.content:
                    self._conversation.add_assistant_message(response.content)
                    yield AgentEvent(
                        type=AgentEventType.RESPONSE,
                        data={"text": response.content},
                    )

                # Continue the loop - LLM needs to see tool results
                continue

            # Edge case: no content and no tool calls
            yield AgentEvent(
                type=AgentEventType.RESPONSE,
                data={"text": "I received your message but couldn't generate a response. Please try again."},
            )
            return

        # Max rounds exceeded
        log.warning("max_tool_rounds_exceeded", max_rounds=self._max_tool_rounds)
        yield AgentEvent(
            type=AgentEventType.ERROR,
            data={
                "text": f"Reached maximum tool rounds ({self._max_tool_rounds}). Please try a simpler request.",
                "error": "max_rounds_exceeded",
            },
        )


def _serialize_args(args: dict[str, Any]) -> str:
    """Serialize tool call arguments to JSON string."""
    import json
    return json.dumps(args, ensure_ascii=False)
