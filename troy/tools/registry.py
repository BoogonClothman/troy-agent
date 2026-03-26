from __future__ import annotations

import importlib
import pkgutil
from pathlib import Path
from typing import Any, Callable

from troy.tools.schema import (
    RegisteredTool,
    RiskLevel,
    ToolDefinition,
    ToolHandler,
)
from troy.utils.logging import get_logger

log = get_logger(__name__)


class ToolRegistry:
    """Central registry for all available tools.

    Supports decorator-based registration and automatic discovery
    of tool modules under troy/tools/ subpackages.
    """

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        risk_level: RiskLevel = RiskLevel.LOW,
        category: str = "",
        confirm_template: str = "",
    ) -> Callable[[ToolHandler], ToolHandler]:
        """Decorator to register a tool handler.

        Usage:
            @registry.register(
                name="filesystem.list_dir",
                description="List files in a directory",
                parameters={...},
                risk_level=RiskLevel.LOW,
            )
            async def list_dir(path: str) -> ToolResult:
                ...
        """

        def decorator(func: ToolHandler) -> ToolHandler:
            definition = ToolDefinition(
                name=name,
                description=description,
                parameters=parameters,
                risk_level=risk_level,
                category=category or name.split(".")[0],
                confirm_template=confirm_template,
            )
            self._tools[name] = RegisteredTool(
                definition=definition,
                handler=func,
            )
            log.debug("tool_registered", name=name, risk_level=risk_level.name)
            return func

        return decorator

    def get_tool(self, name: str) -> RegisteredTool | None:
        """Look up a registered tool by name."""
        return self._tools.get(name)

    def get_all_definitions(self) -> list[ToolDefinition]:
        """Return all registered tool definitions."""
        return [rt.definition for rt in self._tools.values()]

    def get_openai_tools(self) -> list[dict[str, Any]]:
        """Convert all tool definitions to OpenAI function-calling format."""
        return [rt.definition.to_openai_tool() for rt in self._tools.values()]

    def get_by_category(self, category: str) -> list[ToolDefinition]:
        """Return tool definitions filtered by category."""
        return [
            rt.definition
            for rt in self._tools.values()
            if rt.definition.category == category
        ]

    @property
    def tool_count(self) -> int:
        return len(self._tools)

    def discover_tools(self) -> None:
        """Auto-discover and import all tool modules under troy/tools/ subpackages.

        This triggers decorator registration for all tools.
        """
        tools_dir = Path(__file__).parent
        for item in tools_dir.iterdir():
            if not item.is_dir() or item.name.startswith("_"):
                continue
            # Import all .py modules in the subpackage
            package_name = f"troy.tools.{item.name}"
            try:
                package = importlib.import_module(package_name)
                package_path = getattr(package, "__path__", None)
                if package_path:
                    for _importer, modname, _ispkg in pkgutil.iter_modules(
                        package_path
                    ):
                        if modname.startswith("_"):
                            continue
                        full_name = f"{package_name}.{modname}"
                        try:
                            importlib.import_module(full_name)
                            log.debug("tool_module_loaded", module=full_name)
                        except Exception as e:
                            log.warning(
                                "tool_module_load_failed",
                                module=full_name,
                                error=str(e),
                            )
            except Exception as e:
                log.warning(
                    "tool_package_load_failed",
                    package=package_name,
                    error=str(e),
                )

        log.info("tools_discovered", count=self.tool_count)


# Global registry instance
registry = ToolRegistry()


def tool(
    name: str,
    description: str,
    parameters: dict[str, Any],
    risk_level: RiskLevel = RiskLevel.LOW,
    category: str = "",
    confirm_template: str = "",
) -> Callable[[ToolHandler], ToolHandler]:
    """Module-level convenience decorator using the global registry."""
    return registry.register(
        name=name,
        description=description,
        parameters=parameters,
        risk_level=risk_level,
        category=category,
        confirm_template=confirm_template,
    )
