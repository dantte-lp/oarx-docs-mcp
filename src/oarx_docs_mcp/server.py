"""ObjectARX Documentation MCP Server."""

from __future__ import annotations

import json
import logging
from typing import Any

import chromadb
from mcp.server.fastmcp import FastMCP

from oarx_docs_mcp.config import ALL_GUIDES, Settings
from oarx_docs_mcp.indexer import BGEM3EmbeddingFunction
from oarx_docs_mcp.retriever import (
    bm25_search,
    dense_search,
    load_bm25,
    reciprocal_rank_fusion,
    rerank as rerank_docs,
)

logger = logging.getLogger(__name__)

mcp = FastMCP("oarx-docs")

_settings = Settings()

_collection: chromadb.Collection | None = None


def _get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=str(_settings.chromadb_dir))
        embedding_fn = BGEM3EmbeddingFunction(model_name=_settings.embedding_model)
        _collection = client.get_collection("oarx_docs", embedding_function=embedding_fn)  # type: ignore[arg-type]
    return _collection


@mcp.tool()
async def list_guides() -> str:
    """List all available ObjectARX 2026 documentation guides.

    Returns guide names with descriptions.
    """
    guides = [{"name": name, "description": desc} for name, desc in ALL_GUIDES.items()]
    return json.dumps({"guides": guides}, indent=2)


@mcp.tool()
async def search_docs(
    query: str,
    guide: str | None = None,
    limit: int = 10,
    search_mode: str = "hybrid",
    rerank: bool = True,
) -> str:
    """Semantic search across ObjectARX 2026 documentation.

    Args:
        query: Search query (natural language or API name).
        guide: Optional guide filter (e.g. "arxref", "arxdev", "arxmgd").
        limit: Maximum number of results (default 10).
        search_mode: Search mode - "dense", "sparse", or "hybrid" (default).
        rerank: Whether to apply cross-encoder reranking (default true).

    Returns:
        JSON with ranked results including title, text chunk, guide, and relevance score.
    """
    collection = _get_collection()
    effective_limit = min(limit, 50)
    where: dict[str, Any] | None = {"guide": guide} if guide else None

    # Determine candidate pool size (fetch more if reranking)
    fetch_k = max(effective_limit * 5, 50) if rerank else max(effective_limit, 50)

    ranked_ids: list[tuple[str, float]]

    if search_mode == "sparse":
        ranked_ids = _sparse_search(query, fetch_k)
    elif search_mode == "dense":
        ranked_ids = dense_search(query, collection, top_k=fetch_k, where=where)
    else:
        # hybrid: BM25 + dense + RRF
        dense_results = dense_search(query, collection, top_k=fetch_k, where=where)
        try:
            bm25, doc_ids = load_bm25(_settings.bm25_path)
            sparse_results = bm25_search(query, bm25, doc_ids, top_k=fetch_k)
            ranked_ids = reciprocal_rank_fusion(dense_results, sparse_results)
        except FileNotFoundError:
            logger.warning("BM25 index not found at %s, falling back to dense-only search", _settings.bm25_path)
            ranked_ids = dense_results

    # Apply guide filter for sparse/hybrid modes (dense already filters via ChromaDB)
    # Trim to candidates we need
    candidate_ids = [doc_id for doc_id, _score in ranked_ids[:fetch_k]]

    # Fetch documents and metadata from ChromaDB
    if not candidate_ids:
        return json.dumps({"query": query, "results": []}, indent=2)

    fetched = collection.get(ids=candidate_ids, include=["documents", "metadatas"])

    # Build a lookup from fetched data
    doc_lookup: dict[str, dict[str, Any]] = {}
    if fetched["ids"] and fetched["documents"] and fetched["metadatas"]:
        for i, doc_id in enumerate(fetched["ids"]):
            doc_lookup[doc_id] = {
                "text": fetched["documents"][i],
                "metadata": fetched["metadatas"][i],
            }

    # Apply guide filter for non-dense modes (sparse/hybrid don't filter in retrieval)
    if guide and search_mode != "dense":
        doc_lookup = {doc_id: data for doc_id, data in doc_lookup.items() if data["metadata"].get("guide") == guide}

    # Preserve ranking order from fusion
    ordered_ids = [doc_id for doc_id, _ in ranked_ids if doc_id in doc_lookup]

    # Optional reranking
    if rerank and ordered_ids:
        ordered_docs = [doc_lookup[doc_id]["text"] for doc_id in ordered_ids]
        reranked = _rerank_results(query, ordered_ids, ordered_docs, effective_limit)
        results = _build_results(reranked, doc_lookup)
    else:
        results = _build_results(
            [(doc_id, score) for doc_id, score in ranked_ids if doc_id in doc_lookup][:effective_limit],
            doc_lookup,
        )

    return json.dumps({"query": query, "results": results}, indent=2)


def _sparse_search(query: str, top_k: int) -> list[tuple[str, float]]:
    """Run BM25 sparse search, raising FileNotFoundError if index is missing."""
    bm25, doc_ids = load_bm25(_settings.bm25_path)
    return bm25_search(query, bm25, doc_ids, top_k=top_k)


def _rerank_results(
    query: str,
    doc_ids: list[str],
    documents: list[str],
    top_k: int,
) -> list[tuple[str, float]]:
    """Apply cross-encoder reranking."""
    return rerank_docs(
        query,
        doc_ids,
        documents,
        reranker_model=_settings.reranker_model,
        top_k=top_k,
    )


def _build_results(
    ranked: list[tuple[str, float]],
    doc_lookup: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build result list from ranked (doc_id, score) pairs and doc lookup."""
    results = []
    for doc_id, score in ranked:
        if doc_id not in doc_lookup:
            continue
        data = doc_lookup[doc_id]
        meta = data["metadata"]
        results.append(
            {
                "title": meta["title"],
                "guide": meta["guide"],
                "source_file": meta["source_file"],
                "text": data["text"],
                "score": round(score, 4),
            }
        )
    return results


@mcp.tool()
async def lookup_class(class_name: str, guide: str | None = None) -> str:
    """Look up a specific class or function by name in ObjectARX documentation.

    Args:
        class_name: Exact or partial class/function name (e.g. "AcDbLine", "acedCommand").
        guide: Optional guide filter (e.g. "arxref", "arxmgd").

    Returns:
        JSON with all documentation chunks for the matched class/function.
    """
    collection = _get_collection()

    where_filter: dict[str, Any] = {"title": {"$contains": class_name}}
    if guide:
        where_filter = {"$and": [{"title": {"$contains": class_name}}, {"guide": guide}]}

    raw = collection.get(
        where=where_filter,
        limit=50,
    )

    if not raw["ids"]:
        fallback: str = await search_docs(query=class_name, guide=guide, limit=10)
        return fallback

    metadatas = raw["metadatas"]
    documents = raw["documents"]
    chunks = []
    if metadatas and documents:
        for i in range(len(raw["ids"])):
            chunks.append(
                {
                    "title": metadatas[i]["title"],
                    "guide": metadatas[i]["guide"],
                    "source_file": metadatas[i]["source_file"],
                    "text": documents[i],
                }
            )

    return json.dumps({"class_name": class_name, "chunks": chunks}, indent=2)
