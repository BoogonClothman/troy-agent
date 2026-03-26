from __future__ import annotations

import ctypes

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult


@tool(
    name="clipboard.read_clipboard",
    description="Read the current text content from the system clipboard.",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="clipboard",
)
async def read_clipboard() -> ToolResult:
    try:
        import win32clipboard

        win32clipboard.OpenClipboard()
        try:
            if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
                data = win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
                return ToolResult(
                    success=True,
                    message=f"Clipboard contains {len(data)} characters of text.",
                    data=data,
                )
            else:
                return ToolResult(
                    success=True,
                    message="Clipboard does not contain text data.",
                    data=None,
                )
        finally:
            win32clipboard.CloseClipboard()
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to read clipboard: {e}", error=str(e))


@tool(
    name="clipboard.write_clipboard",
    description="Write text content to the system clipboard.",
    parameters={
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
                "description": "The text to copy to clipboard.",
            },
        },
        "required": ["text"],
    },
    risk_level=RiskLevel.MEDIUM,
    category="clipboard",
    confirm_template="Copy to clipboard: {text:.50}...",
)
async def write_clipboard(text: str) -> ToolResult:
    try:
        import win32clipboard

        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(text, win32clipboard.CF_UNICODETEXT)
        finally:
            win32clipboard.CloseClipboard()

        return ToolResult(
            success=True,
            message=f"Copied {len(text)} characters to clipboard.",
            data={"length": len(text)},
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to write to clipboard: {e}", error=str(e))
