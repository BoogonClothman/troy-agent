from __future__ import annotations

import asyncio
import subprocess

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult


@tool(
    name="system.get_volume",
    description="Get the current system audio volume level (0-100).",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="system",
)
async def get_volume() -> ToolResult:
    try:
        # Use PowerShell to get volume via Windows Audio API
        script = """
        Add-Type -TypeDefinition @'
        using System.Runtime.InteropServices;
        [Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IAudioEndpointVolume {
            int _0(); int _1(); int _2(); int _3(); int _4(); int _5(); int _6(); int _7(); int _8(); int _9(); int _10(); int _11();
            int GetMasterVolumeLevelScalar(out float pfLevel);
        }
        [Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDevice { int Activate(ref Guid id, int clsCtx, int activationParams, out IAudioEndpointVolume aev); }
        [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDeviceEnumerator { int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice endpoint); }
        [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumeratorComObject { }
        public class Audio {
            public static float GetVolume() {
                var enumerator = new MMDeviceEnumeratorComObject() as IMMDeviceEnumerator;
                IMMDevice dev; enumerator.GetDefaultAudioEndpoint(0, 1, out dev);
                var aevGuid = typeof(IAudioEndpointVolume).GUID;
                IAudioEndpointVolume aev; dev.Activate(ref aevGuid, 1, 0, out aev);
                float level; aev.GetMasterVolumeLevelScalar(out level);
                return level * 100;
            }
        }
'@
        [Audio]::GetVolume()
        """
        proc = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-Command", script,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
        volume = float(stdout.decode().strip())
        return ToolResult(
            success=True,
            message=f"Current volume: {volume:.0f}%",
            data={"volume": round(volume)},
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to get volume: {e}", error=str(e))


@tool(
    name="system.set_volume",
    description="Set the system audio volume level.",
    parameters={
        "type": "object",
        "properties": {
            "level": {
                "type": "integer",
                "description": "Volume level from 0 to 100.",
                "minimum": 0,
                "maximum": 100,
            }
        },
        "required": ["level"],
    },
    risk_level=RiskLevel.MEDIUM,
    category="system",
    confirm_template="Set system volume to {level}%",
)
async def set_volume(level: int) -> ToolResult:
    try:
        level = max(0, min(100, level))
        scalar = level / 100.0
        script = f"""
        Add-Type -TypeDefinition @'
        using System.Runtime.InteropServices;
        [Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IAudioEndpointVolume {{
            int _0(); int _1(); int _2(); int _3(); int _4(); int _5(); int _6(); int _7(); int _8(); int _9(); int _10(); int _11(); int _12();
            int SetMasterVolumeLevelScalar(float fLevel, System.Guid pguidEventContext);
        }}
        [Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDevice {{ int Activate(ref Guid id, int clsCtx, int activationParams, out IAudioEndpointVolume aev); }}
        [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDeviceEnumerator {{ int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice endpoint); }}
        [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumeratorComObject {{ }}
        public class Audio {{
            public static void SetVolume(float level) {{
                var enumerator = new MMDeviceEnumeratorComObject() as IMMDeviceEnumerator;
                IMMDevice dev; enumerator.GetDefaultAudioEndpoint(0, 1, out dev);
                var aevGuid = typeof(IAudioEndpointVolume).GUID;
                IAudioEndpointVolume aev; dev.Activate(ref aevGuid, 1, 0, out aev);
                aev.SetMasterVolumeLevelScalar(level, System.Guid.Empty);
            }}
        }}
'@
        [Audio]::SetVolume({scalar})
        """
        proc = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-Command", script,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        await asyncio.wait_for(proc.communicate(), timeout=10)
        return ToolResult(
            success=True,
            message=f"Volume set to {level}%.",
            data={"volume": level},
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to set volume: {e}", error=str(e))


@tool(
    name="system.get_brightness",
    description="Get the current screen brightness level (0-100). Only works on laptops with supported displays.",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="system",
)
async def get_brightness() -> ToolResult:
    try:
        script = "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness"
        proc = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-Command", script,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
        brightness = int(stdout.decode().strip())
        return ToolResult(
            success=True,
            message=f"Current brightness: {brightness}%",
            data={"brightness": brightness},
        )
    except Exception as e:
        return ToolResult(
            success=False,
            message=f"Failed to get brightness (may not be supported on desktop): {e}",
            error=str(e),
        )


@tool(
    name="system.set_brightness",
    description="Set the screen brightness level. Only works on laptops with supported displays.",
    parameters={
        "type": "object",
        "properties": {
            "level": {
                "type": "integer",
                "description": "Brightness level from 0 to 100.",
                "minimum": 0,
                "maximum": 100,
            }
        },
        "required": ["level"],
    },
    risk_level=RiskLevel.MEDIUM,
    category="system",
    confirm_template="Set screen brightness to {level}%",
)
async def set_brightness(level: int) -> ToolResult:
    try:
        level = max(0, min(100, level))
        script = f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, {level})"
        proc = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-Command", script,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        await asyncio.wait_for(proc.communicate(), timeout=10)
        return ToolResult(
            success=True,
            message=f"Brightness set to {level}%.",
            data={"brightness": level},
        )
    except Exception as e:
        return ToolResult(
            success=False,
            message=f"Failed to set brightness: {e}",
            error=str(e),
        )
