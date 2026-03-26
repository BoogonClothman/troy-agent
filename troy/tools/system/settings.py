from __future__ import annotations

import asyncio
import base64
import subprocess

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult


async def _run_powershell(script: str, timeout: float = 10) -> tuple[str, str, int]:
    """Run a PowerShell script using -EncodedCommand to avoid quoting issues."""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    proc = await asyncio.create_subprocess_exec(
        "powershell", "-NoProfile", "-EncodedCommand", encoded,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    stdout_bytes, stderr_bytes = await asyncio.wait_for(
        proc.communicate(), timeout=timeout,
    )
    return (
        stdout_bytes.decode("utf-8", errors="replace").strip(),
        stderr_bytes.decode("utf-8", errors="replace").strip(),
        proc.returncode or 0,
    )


# ---------------------------------------------------------------------------
# C# source for Windows Core Audio COM interop
# The vtable slot order MUST match the real COM interfaces exactly.
# InterfaceIsIUnknown means IUnknown's 3 methods are handled automatically,
# so index 0 in our C# interface = vtable slot 3.
#
# IAudioEndpointVolume vtable (after IUnknown):
#   0: RegisterControlChangeNotify   4: SetMasterVolumeLevelScalar
#   1: UnregisterControlChangeNotify  5: GetMasterVolumeLevel
#   2: GetChannelCount                6: GetMasterVolumeLevelScalar
#   3: SetMasterVolumeLevel           ...
#
# IMMDeviceEnumerator vtable (after IUnknown):
#   0: EnumAudioEndpoints             1: GetDefaultAudioEndpoint
# ---------------------------------------------------------------------------
_AUDIO_CSHARP = """\
using System;
using System.Runtime.InteropServices;

[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume
{
    int RegisterControlChangeNotify(IntPtr pNotify);
    int UnregisterControlChangeNotify(IntPtr pNotify);
    int GetChannelCount(out int pnChannelCount);
    int SetMasterVolumeLevel(float fLevelDB, ref Guid pguidEventContext);
    int SetMasterVolumeLevelScalar(float fLevel, ref Guid pguidEventContext);
    int GetMasterVolumeLevel(out float pfLevelDB);
    int GetMasterVolumeLevelScalar(out float pfLevel);
}

[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice
{
    int Activate(ref Guid iid, int dwClsCtx, IntPtr pActivationParams,
                 [MarshalAs(UnmanagedType.IUnknown)] out object ppInterface);
}

[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator
{
    int EnumAudioEndpoints(int dataFlow, int dwStateMask, out IntPtr ppDevices);
    int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice endpoint);
}

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
class MMDeviceEnumeratorComObject { }

public class Audio
{
    static readonly Guid IID_IAudioEndpointVolume =
        new Guid("5CDF2C82-841E-4546-9722-0CF74078229A");

    private static IAudioEndpointVolume GetEndpointVolume()
    {
        var enumerator = new MMDeviceEnumeratorComObject() as IMMDeviceEnumerator;
        IMMDevice dev;
        enumerator.GetDefaultAudioEndpoint(0, 1, out dev);
        object o;
        var iid = IID_IAudioEndpointVolume;
        dev.Activate(ref iid, 1, IntPtr.Zero, out o);
        return o as IAudioEndpointVolume;
    }

    public static float GetVolume()
    {
        var aev = GetEndpointVolume();
        float level;
        aev.GetMasterVolumeLevelScalar(out level);
        return level * 100;
    }

    public static void SetVolume(float level)
    {
        var aev = GetEndpointVolume();
        var guid = Guid.Empty;
        aev.SetMasterVolumeLevelScalar(level, ref guid);
    }
}
"""


def _build_volume_script(action: str) -> str:
    """Build PowerShell script that loads Audio type and runs action."""
    return (
        f"Add-Type -TypeDefinition @'\n{_AUDIO_CSHARP}'@\n"
        f"{action}"
    )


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
        script = _build_volume_script("[Audio]::GetVolume()")
        stdout, stderr, rc = await _run_powershell(script)
        if rc != 0 or not stdout:
            detail = stderr[:300] if stderr else "no output"
            return ToolResult(success=False, message=f"PowerShell error: {detail}", error=detail)
        volume = float(stdout)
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
        script = _build_volume_script(f"[Audio]::SetVolume({scalar})")
        stdout, stderr, rc = await _run_powershell(script)
        if rc != 0 and stderr:
            detail = stderr[:300]
            return ToolResult(success=False, message=f"PowerShell error: {detail}", error=detail)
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
        stdout, stderr, rc = await _run_powershell(script)
        if rc != 0 or not stdout:
            detail = stderr[:300] if stderr else "no output"
            return ToolResult(
                success=False,
                message=f"Failed to get brightness (may not be supported on desktop): {detail}",
                error=detail,
            )
        brightness = int(stdout)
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
        stdout, stderr, rc = await _run_powershell(script)
        if rc != 0 and stderr:
            detail = stderr[:300]
            return ToolResult(
                success=False,
                message=f"Failed to set brightness: {detail}",
                error=detail,
            )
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
