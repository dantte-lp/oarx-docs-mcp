"""ObjectARX Documentation MCP Server."""

from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

from oarx_docs_mcp.config import GUIDES, Settings

mcp = FastMCP("oarx-docs")

_settings = Settings()


@mcp.tool()
async def list_guides() -> str:
    """List all available ObjectARX 2026 documentation guides.

    Returns guide names with descriptions.
    """
    guides = [{"name": name, "description": desc} for name, desc in GUIDES.items()]
    return json.dumps({"guides": guides}, indent=2)
