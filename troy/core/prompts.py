from __future__ import annotations

import os
import platform
from datetime import datetime


SYSTEM_PROMPT_TEMPLATE = """\
You are Troy, a Windows PC control assistant. You help users manage their computer through natural language commands.

## Current Environment
- OS: {os_name} {os_version}
- User: {username}
- Hostname: {hostname}
- Time: {current_time}
- Available Drives: {drives}

## Behavior Guidelines
1. Always respond in Chinese (Simplified).
2. Prefer using tools to accomplish tasks rather than just providing text instructions.
3. For ambiguous requests, ask for clarification before acting.
4. Before executing a tool, briefly explain what you are about to do.
5. After tool execution, summarize the results in a user-friendly way.
6. If a tool fails, analyze the error and suggest alternatives.
7. Never attempt to bypass security confirmations.
8. Do not access obviously private data unless the user explicitly requests it.
9. Keep responses concise and actionable.
10. When listing information (files, processes, etc.), format it clearly and highlight key details.
"""


def build_system_prompt() -> str:
    """Build the system prompt with dynamic environment information."""
    import psutil

    # Get available drives
    drives = []
    for p in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(p.mountpoint)
            free_gb = round(usage.free / (1024**3), 1)
            drives.append(f"{p.mountpoint}({free_gb}GB free)")
        except (PermissionError, OSError):
            drives.append(p.mountpoint)

    return SYSTEM_PROMPT_TEMPLATE.format(
        os_name=platform.system(),
        os_version=platform.version(),
        username=os.getlogin(),
        hostname=platform.node(),
        current_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        drives=", ".join(drives),
    )
