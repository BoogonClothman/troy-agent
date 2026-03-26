from __future__ import annotations

import platform
import socket
from datetime import datetime

import psutil

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult


@tool(
    name="system.os_info",
    description="Get operating system information including OS name, version, architecture, hostname, and current user.",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="system",
)
async def os_info() -> ToolResult:
    import os

    info = {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "architecture": platform.machine(),
        "hostname": socket.gethostname(),
        "username": os.getlogin(),
        "boot_time": datetime.fromtimestamp(
            psutil.boot_time()
        ).strftime("%Y-%m-%d %H:%M:%S"),
    }
    return ToolResult(
        success=True,
        message=f"OS: {info['system']} {info['release']}, Host: {info['hostname']}, User: {info['username']}",
        data=info,
    )


@tool(
    name="system.cpu_info",
    description="Get CPU information including core count, usage percentage, and frequency.",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="system",
)
async def cpu_info() -> ToolResult:
    freq = psutil.cpu_freq()
    info = {
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "usage_percent": psutil.cpu_percent(interval=1),
        "frequency_mhz": round(freq.current, 0) if freq else None,
        "max_frequency_mhz": round(freq.max, 0) if freq else None,
    }
    return ToolResult(
        success=True,
        message=f"CPU: {info['logical_cores']} cores, {info['usage_percent']}% usage, {info['frequency_mhz']}MHz",
        data=info,
    )


@tool(
    name="system.memory_info",
    description="Get system memory (RAM) usage information.",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="system",
)
async def memory_info() -> ToolResult:
    mem = psutil.virtual_memory()
    info = {
        "total_gb": round(mem.total / (1024**3), 2),
        "available_gb": round(mem.available / (1024**3), 2),
        "used_gb": round(mem.used / (1024**3), 2),
        "percent": mem.percent,
    }
    return ToolResult(
        success=True,
        message=f"Memory: {info['used_gb']}GB / {info['total_gb']}GB ({info['percent']}% used), {info['available_gb']}GB available",
        data=info,
    )


@tool(
    name="system.disk_info",
    description="Get disk usage information for a specific drive or all drives.",
    parameters={
        "type": "object",
        "properties": {
            "drive": {
                "type": "string",
                "description": "Drive letter (e.g., 'C:', 'D:'). If not provided, returns info for all drives.",
            }
        },
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="system",
)
async def disk_info(drive: str | None = None) -> ToolResult:
    if drive:
        drive = drive.rstrip("\\") + "\\"
        try:
            usage = psutil.disk_usage(drive)
            info = {
                "drive": drive,
                "total_gb": round(usage.total / (1024**3), 2),
                "used_gb": round(usage.used / (1024**3), 2),
                "free_gb": round(usage.free / (1024**3), 2),
                "percent": usage.percent,
            }
            return ToolResult(
                success=True,
                message=f"{drive} Total: {info['total_gb']}GB, Free: {info['free_gb']}GB ({info['percent']}% used)",
                data=info,
            )
        except Exception as e:
            return ToolResult(success=False, message=f"Failed to get info for {drive}: {e}", error=str(e))

    # All drives
    partitions = psutil.disk_partitions()
    drives = []
    for p in partitions:
        try:
            usage = psutil.disk_usage(p.mountpoint)
            drives.append({
                "drive": p.mountpoint,
                "fstype": p.fstype,
                "total_gb": round(usage.total / (1024**3), 2),
                "free_gb": round(usage.free / (1024**3), 2),
                "percent": usage.percent,
            })
        except (PermissionError, OSError):
            continue

    summary = ", ".join(
        f"{d['drive']} {d['free_gb']}GB free ({d['percent']}%)"
        for d in drives
    )
    return ToolResult(
        success=True,
        message=f"Drives: {summary}",
        data=drives,
    )


@tool(
    name="system.battery_info",
    description="Get battery status including charge level, power plugged status, and time remaining.",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="system",
)
async def battery_info() -> ToolResult:
    battery = psutil.sensors_battery()
    if battery is None:
        return ToolResult(
            success=True,
            message="No battery detected (desktop PC).",
            data={"has_battery": False},
        )

    secs_left = battery.secsleft
    time_left = "unknown"
    if secs_left != psutil.POWER_TIME_UNLIMITED and secs_left > 0:
        hours = secs_left // 3600
        minutes = (secs_left % 3600) // 60
        time_left = f"{hours}h {minutes}m"
    elif secs_left == psutil.POWER_TIME_UNLIMITED:
        time_left = "charging"

    info = {
        "has_battery": True,
        "percent": battery.percent,
        "power_plugged": battery.power_plugged,
        "time_remaining": time_left,
    }
    return ToolResult(
        success=True,
        message=f"Battery: {info['percent']}%, {'plugged in' if info['power_plugged'] else 'on battery'}, {time_left} remaining",
        data=info,
    )


@tool(
    name="system.network_info",
    description="Get network interface information including IP addresses and connection status.",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="system",
)
async def network_info() -> ToolResult:
    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    interfaces = []

    for name, addr_list in addrs.items():
        stat = stats.get(name)
        ipv4 = None
        for addr in addr_list:
            if addr.family == socket.AF_INET:
                ipv4 = addr.address
                break
        if ipv4 and stat and stat.isup:
            interfaces.append({
                "name": name,
                "ipv4": ipv4,
                "is_up": stat.isup,
                "speed_mbps": stat.speed,
            })

    summary = ", ".join(f"{i['name']}: {i['ipv4']}" for i in interfaces)
    return ToolResult(
        success=True,
        message=f"Active interfaces: {summary}" if interfaces else "No active network interfaces.",
        data=interfaces,
    )
