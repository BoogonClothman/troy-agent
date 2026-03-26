from __future__ import annotations

import psutil

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult


@tool(
    name="process.list_processes",
    description="List running processes sorted by CPU or memory usage.",
    parameters={
        "type": "object",
        "properties": {
            "sort_by": {
                "type": "string",
                "description": "Sort by 'cpu' or 'memory'. Default 'memory'.",
                "enum": ["cpu", "memory"],
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of processes to return. Default 20.",
            },
        },
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="process",
)
async def list_processes(sort_by: str = "memory", limit: int = 20) -> ToolResult:
    procs = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info", "status"]):
        try:
            info = proc.info
            mem = info["memory_info"]
            procs.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu_percent": info["cpu_percent"] or 0,
                "memory_mb": round(mem.rss / (1024 * 1024), 1) if mem else 0,
                "status": info["status"],
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    key = "memory_mb" if sort_by == "memory" else "cpu_percent"
    procs.sort(key=lambda x: x[key], reverse=True)
    top = procs[:limit]

    return ToolResult(
        success=True,
        message=f"Top {len(top)} processes by {sort_by}",
        data=top,
    )


@tool(
    name="process.kill_process",
    description="Terminate a process by PID.",
    parameters={
        "type": "object",
        "properties": {
            "pid": {
                "type": "integer",
                "description": "The process ID to terminate.",
            },
            "force": {
                "type": "boolean",
                "description": "If true, forcefully kill instead of graceful terminate. Default false.",
            },
        },
        "required": ["pid"],
    },
    risk_level=RiskLevel.HIGH,
    category="process",
    confirm_template="Kill process PID {pid}",
)
async def kill_process(pid: int, force: bool = False) -> ToolResult:
    try:
        proc = psutil.Process(pid)
        name = proc.name()
        if force:
            proc.kill()
        else:
            proc.terminate()
        return ToolResult(
            success=True,
            message=f"{'Killed' if force else 'Terminated'} process {name} (PID {pid})",
            data={"pid": pid, "name": name},
        )
    except psutil.NoSuchProcess:
        return ToolResult(success=False, message=f"Process PID {pid} not found.", error="not_found")
    except psutil.AccessDenied:
        return ToolResult(success=False, message=f"Access denied to PID {pid}. May require admin rights.", error="access_denied")
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to kill process: {e}", error=str(e))


@tool(
    name="process.process_info",
    description="Get detailed information about a specific process by PID.",
    parameters={
        "type": "object",
        "properties": {
            "pid": {
                "type": "integer",
                "description": "The process ID to inspect.",
            },
        },
        "required": ["pid"],
    },
    risk_level=RiskLevel.LOW,
    category="process",
)
async def process_info(pid: int) -> ToolResult:
    try:
        proc = psutil.Process(pid)
        with proc.oneshot():
            info = {
                "pid": proc.pid,
                "name": proc.name(),
                "exe": proc.exe(),
                "status": proc.status(),
                "cpu_percent": proc.cpu_percent(),
                "memory_mb": round(proc.memory_info().rss / (1024 * 1024), 1),
                "create_time": proc.create_time(),
                "num_threads": proc.num_threads(),
                "username": proc.username(),
            }
        return ToolResult(
            success=True,
            message=f"Process {info['name']} (PID {pid}): {info['memory_mb']}MB, {info['num_threads']} threads, status: {info['status']}",
            data=info,
        )
    except psutil.NoSuchProcess:
        return ToolResult(success=False, message=f"Process PID {pid} not found.", error="not_found")
    except psutil.AccessDenied:
        return ToolResult(success=False, message=f"Access denied to PID {pid}.", error="access_denied")
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to get process info: {e}", error=str(e))
