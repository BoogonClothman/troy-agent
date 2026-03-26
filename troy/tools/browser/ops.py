from __future__ import annotations

import webbrowser
from urllib.parse import quote_plus

from troy.tools.registry import tool
from troy.tools.schema import RiskLevel, ToolResult


@tool(
    name="browser.open_url",
    description="Open a URL in the default web browser.",
    parameters={
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "The URL to open.",
            },
        },
        "required": ["url"],
    },
    risk_level=RiskLevel.LOW,
    category="browser",
)
async def open_url(url: str) -> ToolResult:
    try:
        # Ensure URL has a scheme
        if not url.startswith(("http://", "https://", "file://")):
            url = "https://" + url
        webbrowser.open(url)
        return ToolResult(
            success=True,
            message=f"Opened {url} in default browser.",
            data={"url": url},
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to open URL: {e}", error=str(e))


@tool(
    name="browser.search_web",
    description="Search the web using the default browser. Opens a search results page.",
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search query.",
            },
            "engine": {
                "type": "string",
                "description": "Search engine to use: 'google', 'bing', 'baidu'. Default 'bing'.",
                "enum": ["google", "bing", "baidu"],
            },
        },
        "required": ["query"],
    },
    risk_level=RiskLevel.LOW,
    category="browser",
)
async def search_web(query: str, engine: str = "bing") -> ToolResult:
    engines = {
        "google": "https://www.google.com/search?q=",
        "bing": "https://www.bing.com/search?q=",
        "baidu": "https://www.baidu.com/s?wd=",
    }
    base = engines.get(engine, engines["bing"])
    url = base + quote_plus(query)

    try:
        webbrowser.open(url)
        return ToolResult(
            success=True,
            message=f"Searching '{query}' on {engine}.",
            data={"query": query, "engine": engine, "url": url},
        )
    except Exception as e:
        return ToolResult(success=False, message=f"Failed to search: {e}", error=str(e))
