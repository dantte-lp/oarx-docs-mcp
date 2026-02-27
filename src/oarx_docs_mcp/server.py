"""ObjectARX Documentation MCP Server."""

from __future__ import annotations

import json
from typing import Any

import chromadb
from mcp.server.fastmcp import FastMCP

from oarx_docs_mcp.config import GUIDES, Settings

mcp = FastMCP("oarx-docs")

_settings = Settings()

_collection: chromadb.Collection | None = None


def _get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=str(_settings.chromadb_dir))
        _collection = client.get_collection("oarx_docs")
    return _collection


@mcp.tool()
async def list_guides() -> str:
    """List all available ObjectARX 2026 documentation guides.

    Returns guide names with descriptions.
    """
    guides = [{"name": name, "description": desc} for name, desc in GUIDES.items()]
    return json.dumps({"guides": guides}, indent=2)


@mcp.tool()
async def search_docs(query: str, guide: str | None = None, limit: int = 10) -> str:
    """Semantic search across ObjectARX 2026 documentation.

    Args:
        query: Search query (natural language or API name).
        guide: Optional guide filter (e.g. "arxref", "arxdev", "arxmgd").
        limit: Maximum number of results (default 10).

    Returns:
        JSON with ranked results including title, text chunk, guide, and relevance score.
    """
    collection = _get_collection()
    kwargs: dict[str, Any] = {
        "query_texts": [query],
        "n_results": min(limit, 50),
    }
    if guide:
        kwargs["where"] = {"guide": guide}

    raw = collection.query(**kwargs)

    results = []
    ids = raw["ids"]
    documents = raw["documents"]
    metadatas = raw["metadatas"]
    distances = raw["distances"]
    if ids and documents and metadatas and distances:
        for i in range(len(ids[0])):
            results.append({
                "title": metadatas[0][i]["title"],
                "guide": metadatas[0][i]["guide"],
                "source_file": metadatas[0][i]["source_file"],
                "text": documents[0][i],
                "score": round(1 - distances[0][i], 4),
            })

    return json.dumps({"query": query, "results": results}, indent=2)
