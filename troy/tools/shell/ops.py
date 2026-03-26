from __future__ import annotations

import asyncio
import subprocess

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult

# Maximum output length to return
MAX_OUTPUT_LENGTH = 8000
# Default command timeout in seconds
DEFAULT_TIMEOUT = 30


@tool(
    name="shell.execute_command",
    description="Execute a shell command (cmd.exe) and return its output. Use with caution.",
    parameters={
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The command to execute.",
            },
            "timeout": {
                "type": "integer",
                "description": "Timeout in seconds. Default 30.",
            },
        },
        "required": ["command"],
    },
    risk_level=RiskLevel.CRITICAL,
    category="shell",
    confirm_template="Execute command: {command}",
)
async def execute_command(command: str, timeout: int = DEFAULT_TIMEOUT) -> ToolResult:
    try:
        proc = await asyncio.create_subprocess_exec(
            "cmd", "/c", command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
        except asyncio.TimeoutError:
            proc.kill()
            return ToolResult(
                success=False,
                message=f"Command timed out after {timeout}s: {command}",
                error="timeout",
            )

        stdout_text = stdout.decode("utf-8", errors="replace").strip()
        stderr_text = stderr.decode("utf-8", errors="replace").strip()

        # Truncate long output
        if len(stdout_text) > MAX_OUTPUT_LENGTH:
            stdout_text = stdout_text[:MAX_OUTPUT_LENGTH] + "\n... (output truncated)"

        output = stdout_text
        if stderr_text:
            output += f"\n\n[stderr]: {stderr_text[:2000]}"

        return ToolResult(
            success=proc.returncode == 0,
            message=f"Command {'succeeded' if proc.returncode == 0 else 'failed'} (exit code {proc.returncode})",
            data={"stdout": stdout_text, "stderr": stderr_text, "exit_code": proc.returncode},
            error=stderr_text if proc.returncode != 0 else None,
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to execute command: {e}", error=str(e))


@tool(
    name="shell.run_powershell",
    description="Execute a PowerShell command or script and return its output. Use with caution.",
    parameters={
        "type": "object",
        "properties": {
            "script": {
                "type": "string",
                "description": "The PowerShell command or script to execute.",
            },
            "timeout": {
                "type": "integer",
                "description": "Timeout in seconds. Default 30.",
            },
        },
        "required": ["script"],
    },
    risk_level=RiskLevel.CRITICAL,
    category="shell",
    confirm_template="Execute PowerShell: {script}",
)
async def run_powershell(script: str, timeout: int = DEFAULT_TIMEOUT) -> ToolResult:
    try:
        proc = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-NonInteractive", "-Command", script,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
        except asyncio.TimeoutError:
            proc.kill()
            return ToolResult(
                success=False,
                message=f"PowerShell timed out after {timeout}s",
                error="timeout",
            )

        stdout_text = stdout.decode("utf-8", errors="replace").strip()
        stderr_text = stderr.decode("utf-8", errors="replace").strip()

        if len(stdout_text) > MAX_OUTPUT_LENGTH:
            stdout_text = stdout_text[:MAX_OUTPUT_LENGTH] + "\n... (output truncated)"

        output = stdout_text
        if stderr_text:
            output += f"\n\n[stderr]: {stderr_text[:2000]}"

        return ToolResult(
            success=proc.returncode == 0,
            message=f"PowerShell {'succeeded' if proc.returncode == 0 else 'failed'} (exit code {proc.returncode})",
            data={"stdout": stdout_text, "stderr": stderr_text, "exit_code": proc.returncode},
            error=stderr_text if proc.returncode != 0 else None,
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to execute PowerShell: {e}", error=str(e))
