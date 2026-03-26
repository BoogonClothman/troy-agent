from __future__ import annotations

import asyncio
import subprocess

import psutil

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult


@tool(
    name="application.launch_app",
    description="Launch an application by name or path. Common apps: notepad, calc, mspaint, explorer, cmd, powershell, chrome, firefox, etc.",
    parameters={
        "type": "object",
        "properties": {
            "name_or_path": {
                "type": "string",
                "description": "Application name (e.g., 'notepad', 'calc') or full path to executable.",
            },
            "arguments": {
                "type": "string",
                "description": "Optional command-line arguments to pass to the application.",
            },
        },
        "required": ["name_or_path"],
    },
    risk_level=RiskLevel.MEDIUM,
    category="application",
    confirm_template="Launch application: {name_or_path}",
)
async def launch_app(name_or_path: str, arguments: str = "") -> ToolResult:
    try:
        cmd = name_or_path
        args = arguments.split() if arguments else []
        proc = await asyncio.create_subprocess_exec(
            cmd, *args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        return ToolResult(
            success=True,
            message=f"Launched {name_or_path} (PID: {proc.pid})",
            data={"pid": proc.pid, "name": name_or_path},
        )
    except FileNotFoundError:
        # Try with 'start' command for registered apps
        try:
            proc = await asyncio.create_subprocess_exec(
                "cmd", "/c", "start", "", name_or_path, *arguments.split() if arguments else [],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            await proc.wait()
            return ToolResult(
                success=True,
                message=f"Launched {name_or_path} via shell",
                data={"name": name_or_path},
            )
        except Exception as e:
            return ToolResult(success=False, message=f"Application not found: {name_or_path}", error=str(e))
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to launch {name_or_path}: {e}", error=str(e))


@tool(
    name="application.list_running_apps",
    description="List currently running applications with their PIDs and memory usage.",
    parameters={
        "type": "object",
        "properties": {
            "filter_name": {
                "type": "string",
                "description": "Optional filter to match application names (case-insensitive).",
            },
        },
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="application",
)
async def list_running_apps(filter_name: str | None = None) -> ToolResult:
    apps = []
    seen = set()
    for proc in psutil.process_iter(["pid", "name", "memory_info", "status"]):
        try:
            info = proc.info
            name = info["name"]
            if name in seen:
                continue
            if filter_name and filter_name.lower() not in name.lower():
                continue
            seen.add(name)
            mem = info["memory_info"]
            apps.append({
                "pid": info["pid"],
                "name": name,
                "memory_mb": round(mem.rss / (1024 * 1024), 1) if mem else 0,
                "status": info["status"],
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    apps.sort(key=lambda x: x["memory_mb"], reverse=True)
    top = apps[:30]  # Limit to top 30

    return ToolResult(
        success=True,
        message=f"Found {len(apps)} running applications" + (f" matching '{filter_name}'" if filter_name else ""),
        data=top,
    )


@tool(
    name="application.close_app",
    description="Close an application by name or PID. Tries graceful termination first.",
    parameters={
        "type": "object",
        "properties": {
            "name_or_pid": {
                "type": "string",
                "description": "Application name or PID to close.",
            },
        },
        "required": ["name_or_pid"],
    },
    risk_level=RiskLevel.HIGH,
    category="application",
    confirm_template="Close application: {name_or_pid}",
)
async def close_app(name_or_pid: str) -> ToolResult:
    closed = []
    try:
        # Try as PID first
        try:
            pid = int(name_or_pid)
            proc = psutil.Process(pid)
            proc.terminate()
            closed.append({"pid": pid, "name": proc.name()})
        except ValueError:
            # It's a name, find matching processes
            for proc in psutil.process_iter(["pid", "name"]):
                try:
                    if name_or_pid.lower() in proc.info["name"].lower():
                        proc.terminate()
                        closed.append({"pid": proc.info["pid"], "name": proc.info["name"]})
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

        if not closed:
            return ToolResult(
                success=False,
                message=f"No matching application found: {name_or_pid}",
                error="not_found",
            )

        return ToolResult(
            success=True,
            message=f"Closed {len(closed)} process(es): {', '.join(p['name'] for p in closed)}",
            data=closed,
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to close application: {e}", error=str(e))


@tool(
    name="application.launch_steam_game",
    description="Launch a game on Steam by game name or AppID. Supports Chinese and English names. Examples: '赛博朋克 2077', 'Elden Ring', 'Cyberpunk 2077', or AppID '1091500'. If the game is not installed, Steam will prompt to download it.",
    parameters={
        "type": "object",
        "properties": {
            "game_name_or_id": {
                "type": "string",
                "description": "Game name in Chinese or English (e.g., '赛博朋克 2077', 'Elden Ring'), or Steam AppID (e.g., '1091500').",
            },
        },
        "required": ["game_name_or_id"],
    },
    risk_level=RiskLevel.LOW,
    category="application",
    confirm_template="在 Steam 上启动游戏：{game_name_or_id}",
)
async def launch_steam_game(game_name_or_id: str) -> ToolResult:
    """
    Launch a Steam game using the steam:// protocol.
    
    Supports:
    - Direct AppID: "1091500"
    - Chinese game names: "赛博朋克 2077", "艾尔登法环"
    - English game names: "Cyberpunk 2077", "Elden Ring"
    
    The function uses Steam's URL protocol (steam://run/AppID) which:
    - Opens Steam client automatically
    - Verifies game ownership
    - Handles updates before launching
    - Shows download page if not installed
    """
    import webbrowser
    
    # Common games AppID mapping database (only used by this function)
    COMMON_GAMES_APPID = {
        # AAA 大作
        "cyberpunk": "1091500",
        "赛博朋克": "1091500",
        "赛博朋克 2077": "1091500",
        "elden ring": "1245620",
        "艾尔登法环": "1245620",
        "gta v": "271590",
        "侠盗猎车手 5": "271590",
        "巫师 3": "292030",
        "the witcher 3": "292030",
        "starfield": "1716740",
        "星空": "1716740",
        "baldur's gate 3": "1086940",
        "博德之门 3": "1086940",
        
        # FromSoftware 作品
        "sekiro": "814380",
        "只狼": "814380",
        "dark souls 3": "374320",
        "黑暗之魂 3": "374320",
        "dark souls": "211420",
        "黑暗之魂": "211420",
        
        # 热门独立游戏
        "hades": "1145360",
        "哈迪斯": "1145360",
        "celeste": "504230",
        "蔚蓝": "504230",
        "hollow knight": "367520",
        "空洞骑士": "367520",
        "stardew valley": "413150",
        "星露谷物语": "413150",
        "terraria": "105600",
        "泰拉瑞亚": "105600",
        
        # 其他热门游戏
        "red dead redemption 2": "1174180",
        "荒野大镖客 2": "1174180",
        "god of war": "1593500",
        "战神": "1593500",
        "horizon zero dawn": "1151640",
        "地平线：零之曙光": "1151640",
        "death stranding": "1190460",
        "死亡搁浅": "1190460",
    }
    
    def _find_steam_app_id_by_name(name: str) -> str | None:
        """
        Find Steam AppID by game name using fuzzy matching.
        Only used within this function.
        
        Args:
            name: Game name in Chinese or English
            
        Returns:
            AppID as string if found, None otherwise
        """
        name_lower = name.lower()
        
        # Exact match first
        if name in COMMON_GAMES_APPID:
            return COMMON_GAMES_APPID[name]
        
        # Fuzzy match - check if key contains the game name
        for key, app_id in COMMON_GAMES_APPID.items():
            if name_lower in key or key in name_lower:
                return app_id
        
        return None
    
    try:
        # Determine if input is AppID or game name
        if game_name_or_id.isdigit():
            # Direct AppID
            app_id = game_name_or_id
            steam_url = f"steam://run/{app_id}"
            game_display_name = f"AppID {app_id}"
        else:
            # Game name - try to find AppID
            game_name = game_name_or_id.strip()
            app_id = _find_steam_app_id_by_name(game_name)
            
            if app_id:
                steam_url = f"steam://run/{app_id}"
                game_display_name = game_name
            else:
                # Fallback: use Steam search
                steam_url = f"steam://search/{game_name.replace(' ', '%20')}"
                game_display_name = game_name
        
        # Open Steam URL - this will launch Steam client
        webbrowser.open(steam_url)
        
        return ToolResult(
            success=True,
            message=f"正在启动 Steam 游戏：{game_display_name}\nSteam 客户端将会自动打开，如果游戏未安装会提示下载。",
            data={
                "steam_url": steam_url,
                "game_name": game_display_name,
                "app_id": app_id if app_id else None,
            },
        )
    except Exception as e:
        log.error("steam_game_launch_failed", error=str(e), exc_info=True)
        return ToolResult(
            success=False,
            message=f"无法启动 Steam 游戏：{e}",
            error=str(e),
        )
