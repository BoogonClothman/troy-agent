from __future__ import annotations

from textual.widgets import Static


class StatusBar(Static):
    """Status bar showing current agent state."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._status = "ready"
        self._detail = ""

    def on_mount(self) -> None:
        self.set_status("ready")

    def set_status(self, status: str, detail: str = "") -> None:
        self._status = status
        self._detail = detail

        if status == "ready":
            self.update("[green]Ready[/]")
        elif status == "thinking":
            extra = f" ({detail})" if detail else ""
            self.update(f"[yellow]Thinking{extra}...[/]")
        elif status == "tool_call":
            self.update(f"[cyan]Executing: {detail}[/]")
        elif status == "confirming":
            self.update(f"[bold yellow]Awaiting confirmation...[/]")
        else:
            self.update(f"[dim]{status}[/]")
