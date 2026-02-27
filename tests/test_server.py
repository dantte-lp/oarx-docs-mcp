"""Tests for MCP server tools."""

import json

from oarx_docs_mcp.config import GUIDES
from oarx_docs_mcp.server import list_guides


async def test_list_guides() -> None:
    result = await list_guides()
    parsed = json.loads(result)
    assert isinstance(parsed, dict)
    assert "guides" in parsed
    assert len(parsed["guides"]) == len(GUIDES)
    assert any(g["name"] == "arxref" for g in parsed["guides"])
