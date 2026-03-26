from __future__ import annotations

import json
from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from troy.security.risk import RiskLevel


RISK_COLORS = {
    RiskLevel.LOW: "green",
    RiskLevel.MEDIUM: "yellow",
    RiskLevel.HIGH: "red",
    RiskLevel.CRITICAL: "bold red",
}


class ConfirmDialog(ModalScreen[bool]):
    """Modal dialog for confirming risky operations."""

    CSS = """
    ConfirmDialog {
        align: center middle;
    }

    #confirm-container {
        width: 60;
        max-height: 20;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }

    #confirm-title {
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }

    #confirm-action {
        margin-bottom: 1;
    }

    #confirm-details {
        margin-bottom: 1;
        color: $text-muted;
    }

    #confirm-buttons {
        align: center middle;
        height: 3;
    }

    #confirm-buttons Button {
        margin: 0 2;
    }
    """

    def __init__(
        self,
        action: str,
        risk_level: RiskLevel,
        details: dict[str, Any],
    ):
        super().__init__()
        self._action = action
        self._risk_level = risk_level
        self._details = details

    def compose(self) -> ComposeResult:
        color = RISK_COLORS.get(self._risk_level, "white")
        risk_name = self._risk_level.name

        details_str = ""
        if self._details:
            details_str = json.dumps(self._details, ensure_ascii=False, indent=2)

        with Vertical(id="confirm-container"):
            yield Static(
                f"[{color}][ {risk_name} Risk Confirmation ][/]",
                id="confirm-title",
            )
            yield Static(
                f"Action: {self._action}",
                id="confirm-action",
            )
            if details_str:
                yield Static(
                    f"Details:\n{details_str}",
                    id="confirm-details",
                )
            with Horizontal(id="confirm-buttons"):
                yield Button("Approve", variant="success", id="btn-approve")
                yield Button("Deny", variant="error", id="btn-deny")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-approve":
            self.dismiss(True)
        else:
            self.dismiss(False)
