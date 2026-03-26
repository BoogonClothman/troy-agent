from __future__ import annotations

import fnmatch
import tomllib
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import Any

from troy.utils.logging import get_logger

log = get_logger(__name__)


class RiskLevel(IntEnum):
    """Risk level for tool operations."""

    LOW = 0
    MEDIUM = 1
    HIGH = 2
    CRITICAL = 3


@dataclass
class RiskAssessment:
    """Result of a risk assessment for a tool operation."""

    level: RiskLevel
    requires_confirmation: bool
    explanation: str


class RiskAssessor:
    """Evaluates the risk level of tool operations.

    Combines tool default risk, user overrides from risk_profiles.toml,
    and dynamic context-based assessment (e.g., dangerous file paths).
    """

    def __init__(
        self,
        auto_approve_level: RiskLevel = RiskLevel.LOW,
        risk_profiles_path: str | Path | None = None,
    ):
        self._auto_approve_level = auto_approve_level
        self._overrides: dict[str, RiskLevel] = {}
        self._dangerous_patterns: list[str] = []

        if risk_profiles_path:
            self._load_profiles(Path(risk_profiles_path))

    def _load_profiles(self, path: Path) -> None:
        """Load risk overrides and dangerous path patterns from TOML."""
        if not path.exists():
            return

        try:
            with open(path, "rb") as f:
                data = tomllib.load(f)

            # Load tool-level overrides
            for tool_name, level_str in data.get("overrides", {}).items():
                try:
                    self._overrides[tool_name] = RiskLevel[level_str.upper()]
                    log.debug(
                        "risk_override_loaded",
                        tool=tool_name,
                        level=level_str,
                    )
                except KeyError:
                    log.warning(
                        "invalid_risk_level",
                        tool=tool_name,
                        level=level_str,
                    )

            # Load dangerous path patterns
            dangerous = data.get("dangerous_paths", {})
            self._dangerous_patterns = dangerous.get("patterns", [])

        except Exception as e:
            log.warning("risk_profiles_load_failed", error=str(e))

    def _check_dangerous_paths(self, arguments: dict[str, Any]) -> bool:
        """Check if any path arguments match dangerous patterns."""
        for value in arguments.values():
            if not isinstance(value, str):
                continue
            normalized = value.replace("/", "\\").lower()
            for pattern in self._dangerous_patterns:
                # Convert glob pattern to prefix check: "C:\Windows\**" -> "c:\windows\"
                prefix = pattern.replace("/", "\\").rstrip("*").lower()
                if normalized.startswith(prefix):
                    return True
        return False

    def assess(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        default_level: RiskLevel | None = None,
    ) -> RiskAssessment:
        """Assess the risk of a tool operation.

        Args:
            tool_name: The name of the tool being called.
            arguments: The arguments passed to the tool.
            default_level: The tool's default risk level from its definition.
                          If None, assumes LOW.

        Returns:
            RiskAssessment with the effective level and confirmation requirement.
        """
        # Start with tool's default or LOW
        level = default_level if default_level is not None else RiskLevel.LOW

        # Apply user overrides (can promote or demote)
        if tool_name in self._overrides:
            level = self._overrides[tool_name]

        # Dynamic escalation: dangerous file paths
        if self._check_dangerous_paths(arguments):
            level = max(level, RiskLevel.CRITICAL)

        requires_confirmation = level > self._auto_approve_level

        explanation = self._build_explanation(tool_name, level, arguments)

        return RiskAssessment(
            level=level,
            requires_confirmation=requires_confirmation,
            explanation=explanation,
        )

    def _build_explanation(
        self,
        tool_name: str,
        level: RiskLevel,
        arguments: dict[str, Any],
    ) -> str:
        """Build a human-readable explanation of the risk assessment."""
        if level == RiskLevel.LOW:
            return f"Low risk operation: {tool_name}"
        if level == RiskLevel.MEDIUM:
            return f"Medium risk: {tool_name} may modify system state."
        if level == RiskLevel.HIGH:
            return f"High risk: {tool_name} may cause irreversible changes."
        return f"CRITICAL: {tool_name} targets sensitive system resources."
