from __future__ import annotations

import json
from typing import Any

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.widgets import Footer, Header, Input, Static

from troy.core.agent import AgentEvent, AgentEventType, TroyAgent
from troy.security.confirmation import ConfirmationProvider
from troy.security.risk import RiskLevel
from troy.ui.tui.widgets.chat import ChatMessage, ChatPanel
from troy.ui.tui.widgets.confirm import ConfirmDialog
from troy.ui.tui.widgets.status import StatusBar
from troy.utils.logging import get_logger

log = get_logger(__name__)


class TUIConfirmationProvider:
    """Confirmation provider that uses TUI modal dialogs."""

    def __init__(self, app: TroyTUI):
        self._app = app

    async def confirm(
        self,
        action: str,
        risk_level: RiskLevel,
        details: dict[str, Any],
    ) -> bool:
        return await self._app.show_confirm_dialog(action, risk_level, details)


class TroyTUI(App):
    """Troy Agent Terminal User Interface."""

    TITLE = "Troy Agent"
    SUB_TITLE = "Natural Language PC Control"

    CSS_PATH = "styles/troy.tcss"

    BINDINGS = [
        Binding("ctrl+c", "quit", "Quit"),
        Binding("ctrl+l", "clear_chat", "Clear"),
    ]

    def __init__(self, agent: TroyAgent):
        super().__init__()
        self._agent = agent
        self._processing = False
        self._confirm_result: bool | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield ChatPanel(id="chat-panel")
        yield StatusBar(id="status-bar")
        yield Input(
            placeholder="Type your command here...",
            id="user-input",
        )
        yield Footer()

    def on_mount(self) -> None:
        # Set up confirmation provider
        confirmation = TUIConfirmationProvider(self)
        self._agent._executor.set_confirmation_provider(confirmation)

        # Focus input
        self.query_one("#user-input", Input).focus()

        # Welcome message
        chat = self.query_one("#chat-panel", ChatPanel)
        chat.add_message(
            "Troy",
            "assistant",
            "你好！我是 Troy，你的 PC 控制助手。\n"
            "告诉我你需要什么，比如：\n"
            "  - 查看系统信息\n"
            "  - 列出 D 盘的文件\n"
            "  - 打开记事本\n"
            "  - 搜索文件\n"
            "输入你的指令开始吧！",
        )

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle user input submission."""
        user_text = event.value.strip()
        if not user_text or self._processing:
            return

        input_widget = self.query_one("#user-input", Input)
        input_widget.value = ""

        chat = self.query_one("#chat-panel", ChatPanel)
        status = self.query_one("#status-bar", StatusBar)

        # Display user message
        chat.add_message("You", "user", user_text)

        self._processing = True
        status.set_status("thinking")

        try:
            async for event in self._agent.process_message(user_text):
                await self._handle_agent_event(event, chat, status)
        except Exception as e:
            log.error("agent_error", error=str(e), exc_info=True)
            chat.add_message("System", "error", f"Error: {e}")
        finally:
            self._processing = False
            status.set_status("ready")
            input_widget.focus()

    async def _handle_agent_event(
        self,
        event: AgentEvent,
        chat: ChatPanel,
        status: StatusBar,
    ) -> None:
        """Handle different types of agent events."""
        if event.type == AgentEventType.THINKING:
            status.set_status("thinking", f"Round {event.data.get('round', '?')}")

        elif event.type == AgentEventType.TOOL_CALL:
            tool_name = event.data["tool_name"]
            args = event.data["arguments"]
            status.set_status("tool_call", tool_name)

            args_str = json.dumps(args, ensure_ascii=False, indent=2)
            chat.add_message(
                "Tool",
                "tool_call",
                f"Calling: {tool_name}\nArgs: {args_str}",
            )

        elif event.type == AgentEventType.TOOL_RESULT:
            tool_name = event.data["tool_name"]
            success = event.data["success"]
            message = event.data["message"]

            icon = "OK" if success else "FAIL"
            chat.add_message(
                "Tool",
                "tool_result_ok" if success else "tool_result_fail",
                f"[{icon}] {tool_name}: {message}",
            )

        elif event.type == AgentEventType.RESPONSE:
            chat.add_message("Troy", "assistant", event.text)

        elif event.type == AgentEventType.ERROR:
            chat.add_message("System", "error", event.text)

    async def show_confirm_dialog(
        self,
        action: str,
        risk_level: RiskLevel,
        details: dict[str, Any],
    ) -> bool:
        """Show a confirmation dialog and wait for user response."""
        dialog = ConfirmDialog(action, risk_level, details)
        result = await self.push_screen_wait(dialog)
        return bool(result)

    def action_clear_chat(self) -> None:
        """Clear chat history."""
        chat = self.query_one("#chat-panel", ChatPanel)
        chat.clear()
        self._agent.conversation.clear()

    def action_quit(self) -> None:
        """Quit the application."""
        self.exit()
