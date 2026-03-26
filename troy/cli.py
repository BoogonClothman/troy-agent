"""Troy Agent CLI entry point.

This module contains the main() function used by the console_script
entry point, allowing `troy` to be run from any directory after install.
"""

from __future__ import annotations

import sys


def main() -> None:
    """Initialize and run Troy Agent."""
    from troy.core.config import TroyConfig, PROJECT_ROOT

    # Load configuration
    config = TroyConfig.load()

    # Setup logging (resolve log file relative to project root)
    from troy.utils.logging import setup_logging
    log_file = str(config.resolve_path(config.logging.file))
    setup_logging(level=config.logging.level, log_file=log_file)

    from troy.utils.logging import get_logger
    log = get_logger("troy.main")
    log.info("troy_starting", version="0.1.0", project_root=str(PROJECT_ROOT))

    # Validate LLM configuration
    llm_cfg = config.llm
    missing = []
    if not llm_cfg.base_url:
        missing.append("base_url")
    if not llm_cfg.api_key:
        missing.append("api_key")
    if not llm_cfg.model:
        missing.append("model")

    if missing:
        print(f"Error: LLM configuration incomplete, missing: {', '.join(missing)}")
        print(f"Please configure [llm] section in: {PROJECT_ROOT / 'config' / 'default.toml'}")
        print(f"Or set environment variables (e.g. TROY_LLM__API_KEY) in: {PROJECT_ROOT / '.env'}")
        sys.exit(1)

    # Create LLM provider
    from troy.llm.factory import create_provider
    llm = create_provider(llm_cfg)
    log.info("llm_ready", model=llm.model_name)

    # Initialize tool registry and discover tools
    from troy.tools.registry import registry
    registry.discover_tools()
    log.info("tools_ready", count=registry.tool_count)

    # Initialize security
    from troy.security.risk import RiskAssessor, RiskLevel
    risk_profiles_path = PROJECT_ROOT / "config" / "risk_profiles.toml"
    auto_level = RiskLevel[config.security.auto_approve_level.upper()]
    risk_assessor = RiskAssessor(
        auto_approve_level=auto_level,
        risk_profiles_path=risk_profiles_path,
    )

    # Create tool executor
    from troy.tools.executor import ToolExecutor
    executor = ToolExecutor(
        registry=registry,
        risk_assessor=risk_assessor,
    )

    # Create conversation manager
    from troy.core.conversation import ConversationManager
    conversation = ConversationManager()

    # Create agent
    from troy.core.agent import TroyAgent
    agent = TroyAgent(
        llm=llm,
        tool_registry=registry,
        tool_executor=executor,
        conversation=conversation,
        max_tool_rounds=config.llm.max_tool_rounds,
    )
    log.info("agent_ready")

    # Launch TUI
    from troy.ui.tui.app import TroyTUI
    app = TroyTUI(agent)
    log.info("tui_launching")
    app.run()
