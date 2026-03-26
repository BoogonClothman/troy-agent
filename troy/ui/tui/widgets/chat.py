from __future__ import annotations

from textual.containers import VerticalScroll
from textual.widget import Widget
from textual.widgets import Static


class ChatMessage(Static):
    """A single message in the chat panel."""

    def __init__(
        self,
        sender: str,
        role: str,
        content: str,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._sender = sender
        self._role = role
        self._content = content

    def compose(self):
        yield Static(self._format(), classes=f"message-content {self._role}")

    def _format(self) -> str:
        if self._role == "user":
            return f"[bold cyan]> {self._sender}:[/] {self._content}"
        elif self._role == "assistant":
            return f"[bold green]Troy:[/] {self._content}"
        elif self._role == "tool_call":
            return f"[bold yellow]>> {self._content}[/]"
        elif self._role == "tool_result_ok":
            return f"[green]{self._content}[/]"
        elif self._role == "tool_result_fail":
            return f"[red]{self._content}[/]"
        elif self._role == "error":
            return f"[bold red]!! {self._content}[/]"
        return f"{self._sender}: {self._content}"


class ChatPanel(VerticalScroll):
    """Scrollable chat panel that displays conversation messages."""

    def add_message(self, sender: str, role: str, content: str) -> None:
        """Add a new message to the chat."""
        msg = ChatMessage(sender, role, content)
        self.mount(msg)
        # Auto-scroll to bottom
        self.scroll_end(animate=False)

    def clear(self) -> None:
        """Clear all messages."""
        self.remove_children()
