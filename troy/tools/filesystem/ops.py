from __future__ import annotations

import os
import shutil
from fnmatch import fnmatch
from pathlib import Path

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult


@tool(
    name="filesystem.list_dir",
    description="List files and directories in a given path. Returns names, sizes, and types.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The directory path to list. Defaults to user's home directory.",
            },
            "show_hidden": {
                "type": "boolean",
                "description": "Whether to show hidden files. Default false.",
            },
        },
        "required": [],
    },
    risk_level=RiskLevel.LOW,
    category="filesystem",
)
async def list_dir(path: str | None = None, show_hidden: bool = False) -> ToolResult:
    target = Path(path) if path else Path.home()
    if not target.exists():
        return ToolResult(success=False, message=f"Path does not exist: {target}", error="path_not_found")
    if not target.is_dir():
        return ToolResult(success=False, message=f"Not a directory: {target}", error="not_a_directory")

    entries = []
    try:
        for item in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
            if not show_hidden and item.name.startswith("."):
                continue
            try:
                stat = item.stat()
                entries.append({
                    "name": item.name,
                    "type": "dir" if item.is_dir() else "file",
                    "size_bytes": stat.st_size if item.is_file() else None,
                })
            except (PermissionError, OSError):
                entries.append({"name": item.name, "type": "unknown", "size_bytes": None})
    except PermissionError:
        return ToolResult(success=False, message=f"Permission denied: {target}", error="permission_denied")

    summary = f"{len(entries)} items in {target}"
    return ToolResult(success=True, message=summary, data=entries)


@tool(
    name="filesystem.read_file",
    description="Read the text content of a file. Returns the first 5000 characters for large files.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The absolute path to the file to read.",
            }
        },
        "required": ["path"],
    },
    risk_level=RiskLevel.LOW,
    category="filesystem",
)
async def read_file(path: str) -> ToolResult:
    target = Path(path)
    if not target.exists():
        return ToolResult(success=False, message=f"File not found: {path}", error="file_not_found")
    if not target.is_file():
        return ToolResult(success=False, message=f"Not a file: {path}", error="not_a_file")

    try:
        content = target.read_text(encoding="utf-8", errors="replace")
        truncated = len(content) > 5000
        if truncated:
            content = content[:5000] + "\n... (truncated)"
        return ToolResult(
            success=True,
            message=f"Read {len(content)} characters from {target.name}" + (" (truncated)" if truncated else ""),
            data=content,
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to read file: {e}", error=str(e))


@tool(
    name="filesystem.create_file",
    description="Create a new file with optional content.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The absolute path for the new file.",
            },
            "content": {
                "type": "string",
                "description": "Content to write to the file. Default is empty.",
            },
        },
        "required": ["path"],
    },
    risk_level=RiskLevel.LOW,
    category="filesystem",
)
async def create_file(path: str, content: str = "") -> ToolResult:
    target = Path(path)
    if target.exists():
        return ToolResult(success=False, message=f"File already exists: {path}", error="file_exists")

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return ToolResult(
            success=True,
            message=f"Created file: {path}",
            data={"path": str(target), "size": len(content)},
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to create file: {e}", error=str(e))


@tool(
    name="filesystem.create_dir",
    description="Create a new directory (including parent directories).",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The absolute path for the new directory.",
            }
        },
        "required": ["path"],
    },
    risk_level=RiskLevel.LOW,
    category="filesystem",
)
async def create_dir(path: str) -> ToolResult:
    target = Path(path)
    if target.exists():
        return ToolResult(success=False, message=f"Path already exists: {path}", error="path_exists")

    try:
        target.mkdir(parents=True, exist_ok=True)
        return ToolResult(success=True, message=f"Created directory: {path}", data={"path": str(target)})
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to create directory: {e}", error=str(e))


@tool(
    name="filesystem.delete_file",
    description="Delete a file or empty directory.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The absolute path to delete.",
            }
        },
        "required": ["path"],
    },
    risk_level=RiskLevel.HIGH,
    category="filesystem",
    confirm_template="Delete: {path}",
)
async def delete_file(path: str) -> ToolResult:
    target = Path(path)
    if not target.exists():
        return ToolResult(success=False, message=f"Path not found: {path}", error="not_found")

    try:
        if target.is_file():
            target.unlink()
            return ToolResult(success=True, message=f"Deleted file: {path}")
        elif target.is_dir():
            shutil.rmtree(str(target))
            return ToolResult(success=True, message=f"Deleted directory: {path}")
        else:
            return ToolResult(success=False, message=f"Unknown path type: {path}", error="unknown_type")
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to delete: {e}", error=str(e))


@tool(
    name="filesystem.move",
    description="Move or rename a file or directory.",
    parameters={
        "type": "object",
        "properties": {
            "source": {
                "type": "string",
                "description": "The source path.",
            },
            "destination": {
                "type": "string",
                "description": "The destination path.",
            },
        },
        "required": ["source", "destination"],
    },
    risk_level=RiskLevel.MEDIUM,
    category="filesystem",
    confirm_template="Move {source} to {destination}",
)
async def move(source: str, destination: str) -> ToolResult:
    src = Path(source)
    if not src.exists():
        return ToolResult(success=False, message=f"Source not found: {source}", error="not_found")

    try:
        shutil.move(source, destination)
        return ToolResult(
            success=True,
            message=f"Moved {source} -> {destination}",
            data={"source": source, "destination": destination},
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to move: {e}", error=str(e))


@tool(
    name="filesystem.copy",
    description="Copy a file or directory.",
    parameters={
        "type": "object",
        "properties": {
            "source": {
                "type": "string",
                "description": "The source path.",
            },
            "destination": {
                "type": "string",
                "description": "The destination path.",
            },
        },
        "required": ["source", "destination"],
    },
    risk_level=RiskLevel.LOW,
    category="filesystem",
)
async def copy(source: str, destination: str) -> ToolResult:
    src = Path(source)
    if not src.exists():
        return ToolResult(success=False, message=f"Source not found: {source}", error="not_found")

    try:
        if src.is_file():
            Path(destination).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        else:
            shutil.copytree(source, destination)
        return ToolResult(
            success=True,
            message=f"Copied {source} -> {destination}",
            data={"source": source, "destination": destination},
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to copy: {e}", error=str(e))


@tool(
    name="filesystem.search",
    description="Search for files matching a pattern in a directory.",
    parameters={
        "type": "object",
        "properties": {
            "directory": {
                "type": "string",
                "description": "The directory to search in.",
            },
            "pattern": {
                "type": "string",
                "description": "Filename pattern to match (e.g., '*.txt', 'report*').",
            },
            "max_results": {
                "type": "integer",
                "description": "Maximum number of results to return. Default 50.",
            },
        },
        "required": ["directory", "pattern"],
    },
    risk_level=RiskLevel.LOW,
    category="filesystem",
)
async def search(directory: str, pattern: str, max_results: int = 50) -> ToolResult:
    target = Path(directory)
    if not target.exists() or not target.is_dir():
        return ToolResult(success=False, message=f"Directory not found: {directory}", error="not_found")

    results = []
    try:
        for root, dirs, files in os.walk(target):
            for name in files + dirs:
                if fnmatch(name, pattern):
                    full_path = os.path.join(root, name)
                    results.append(full_path)
                    if len(results) >= max_results:
                        break
            if len(results) >= max_results:
                break
    except PermissionError:
        pass

    return ToolResult(
        success=True,
        message=f"Found {len(results)} matches for '{pattern}' in {directory}",
        data=results,
    )


@tool(
    name="filesystem.get_file_info",
    description="Get detailed information about a file or directory (size, dates, permissions).",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The path to inspect.",
            }
        },
        "required": ["path"],
    },
    risk_level=RiskLevel.LOW,
    category="filesystem",
)
async def get_file_info(path: str) -> ToolResult:
    from datetime import datetime

    target = Path(path)
    if not target.exists():
        return ToolResult(success=False, message=f"Path not found: {path}", error="not_found")

    try:
        stat = target.stat()
        info = {
            "path": str(target.resolve()),
            "name": target.name,
            "type": "directory" if target.is_dir() else "file",
            "size_bytes": stat.st_size,
            "created": datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S"),
            "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "accessed": datetime.fromtimestamp(stat.st_atime).strftime("%Y-%m-%d %H:%M:%S"),
        }
        size_str = f"{stat.st_size:,} bytes"
        if stat.st_size > 1024 * 1024:
            size_str = f"{stat.st_size / (1024*1024):.1f} MB"
        elif stat.st_size > 1024:
            size_str = f"{stat.st_size / 1024:.1f} KB"

        return ToolResult(
            success=True,
            message=f"{info['name']}: {info['type']}, {size_str}, modified {info['modified']}",
            data=info,
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to get info: {e}", error=str(e))
