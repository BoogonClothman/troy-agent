from __future__ import annotations

import ctypes
import ctypes.wintypes

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult

# Windows API constants
SW_MINIMIZE = 6
SW_MAXIMIZE = 3
SW_RESTORE = 9
SW_HIDE = 0
SW_SHOW = 5

user32 = ctypes.windll.user32


def _enum_windows() -> list[dict]:
    """Enumerate all visible windows."""
    windows = []

    def callback(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value
                if title.strip():
                    # Get window rect
                    rect = ctypes.wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    windows.append({
                        "hwnd": hwnd,
                        "title": title,
                        "x": rect.left,
                        "y": rect.top,
                        "width": rect.right - rect.left,
                        "height": rect.bottom - rect.top,
                    })
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    user32.EnumWindows(WNDENUMPROC(callback), 0)
    return windows


def _find_window(title_filter: str) -> list[dict]:
    """Find windows matching a title filter."""
    windows = _enum_windows()
    return [w for w in windows if title_filter.lower() in w["title"].lower()]


@tool(
    name="window.list_windows",
    description="List all visible windows with their titles, positions, and sizes.",
    parameters={
        "type": "object",
        "properties": {
            "filter_title": {
                "type": "string",
                "description": "Optional filter to match window titles (case-insensitive).",
            },
        },
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="window",
)
async def list_windows(filter_title: str | None = None) -> ToolResult:
    windows = _enum_windows()
    if filter_title:
        windows = [w for w in windows if filter_title.lower() in w["title"].lower()]

    # Convert hwnd to string for JSON serialization
    serializable = []
    for w in windows:
        serializable.append({
            "hwnd": str(w["hwnd"]),
            "title": w["title"],
            "x": w["x"],
            "y": w["y"],
            "width": w["width"],
            "height": w["height"],
        })

    return ToolResult(
        success=True,
        message=f"Found {len(serializable)} windows" + (f" matching '{filter_title}'" if filter_title else ""),
        data=serializable,
    )


@tool(
    name="window.move_window",
    description="Move a window to a new position by title.",
    parameters={
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Window title to match (partial, case-insensitive).",
            },
            "x": {
                "type": "integer",
                "description": "New X position.",
            },
            "y": {
                "type": "integer",
                "description": "New Y position.",
            },
        },
        "required": ["title", "x", "y"],
    },
    risk_level=RiskLevel.MEDIUM,
    category="window",
    confirm_template="Move window '{title}' to ({x}, {y})",
)
async def move_window(title: str, x: int, y: int) -> ToolResult:
    matches = _find_window(title)
    if not matches:
        return ToolResult(success=False, message=f"No window found matching '{title}'", error="not_found")

    w = matches[0]
    hwnd = w["hwnd"]
    user32.MoveWindow(hwnd, x, y, w["width"], w["height"], True)
    return ToolResult(
        success=True,
        message=f"Moved '{w['title']}' to ({x}, {y})",
        data={"title": w["title"], "x": x, "y": y},
    )


@tool(
    name="window.resize_window",
    description="Resize a window by title.",
    parameters={
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Window title to match (partial, case-insensitive).",
            },
            "width": {
                "type": "integer",
                "description": "New width in pixels.",
            },
            "height": {
                "type": "integer",
                "description": "New height in pixels.",
            },
        },
        "required": ["title", "width", "height"],
    },
    risk_level=RiskLevel.MEDIUM,
    category="window",
    confirm_template="Resize window '{title}' to {width}x{height}",
)
async def resize_window(title: str, width: int, height: int) -> ToolResult:
    matches = _find_window(title)
    if not matches:
        return ToolResult(success=False, message=f"No window found matching '{title}'", error="not_found")

    w = matches[0]
    hwnd = w["hwnd"]
    user32.MoveWindow(hwnd, w["x"], w["y"], width, height, True)
    return ToolResult(
        success=True,
        message=f"Resized '{w['title']}' to {width}x{height}",
        data={"title": w["title"], "width": width, "height": height},
    )


@tool(
    name="window.minimize_window",
    description="Minimize a window by title.",
    parameters={
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Window title to match (partial, case-insensitive).",
            },
        },
        "required": ["title"],
    },
    risk_level=RiskLevel.LOW,
    category="window",
)
async def minimize_window(title: str) -> ToolResult:
    matches = _find_window(title)
    if not matches:
        return ToolResult(success=False, message=f"No window found matching '{title}'", error="not_found")

    w = matches[0]
    user32.ShowWindow(w["hwnd"], SW_MINIMIZE)
    return ToolResult(success=True, message=f"Minimized '{w['title']}'")


@tool(
    name="window.maximize_window",
    description="Maximize a window by title.",
    parameters={
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Window title to match (partial, case-insensitive).",
            },
        },
        "required": ["title"],
    },
    risk_level=RiskLevel.LOW,
    category="window",
)
async def maximize_window(title: str) -> ToolResult:
    matches = _find_window(title)
    if not matches:
        return ToolResult(success=False, message=f"No window found matching '{title}'", error="not_found")

    w = matches[0]
    user32.ShowWindow(w["hwnd"], SW_MAXIMIZE)
    return ToolResult(success=True, message=f"Maximized '{w['title']}'")


@tool(
    name="window.close_window",
    description="Close a window by title (sends WM_CLOSE).",
    parameters={
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Window title to match (partial, case-insensitive).",
            },
        },
        "required": ["title"],
    },
    risk_level=RiskLevel.HIGH,
    category="window",
    confirm_template="Close window: {title}",
)
async def close_window(title: str) -> ToolResult:
    WM_CLOSE = 0x0010

    matches = _find_window(title)
    if not matches:
        return ToolResult(success=False, message=f"No window found matching '{title}'", error="not_found")

    w = matches[0]
    user32.PostMessageW(w["hwnd"], WM_CLOSE, 0, 0)
    return ToolResult(success=True, message=f"Sent close to '{w['title']}'")
