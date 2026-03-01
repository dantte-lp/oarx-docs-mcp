"""ObjectARX Documentation MCP Server."""

from __future__ import annotations

import json
import logging
import re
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
    title_boost,
)

logger = logging.getLogger(__name__)

mcp = FastMCP("oarx-docs")

_settings = Settings()

_collection: chromadb.Collection | None = None

# AutoLISP function names that are common English words — need guide boosting
_AUTOLISP_FUNCTIONS = frozenset({
    "car", "cdr", "cons", "list", "append", "apply", "eval", "read", "type",
    "open", "close", "load", "print", "set", "not", "and", "or", "if",
    "while", "repeat", "foreach", "lambda", "defun", "setq", "getvar",
    "setvar", "command", "prompt", "alert", "strlen", "strcat", "substr",
    "ssget", "ssname", "sslength", "ssadd", "ssdel", "ssmemb",
    "entget", "entmod", "entmake", "entmakex", "entdel", "entnext", "entlast",
    "getpoint", "getint", "getreal", "getstring", "getdist", "getangle",
    "getcorner", "getkword", "initget",
    "mapcar", "vl-load-com", "vl-catch-all-apply", "vlax-get-acad-object",
    "ssgetfirst", "car", "cadr", "caddr",
})

# Patterns that suggest the query is about AutoLISP
_AUTOLISP_PATTERNS = re.compile(
    r"\b(autolisp|lisp|defun|setq|ssget|entget|entmake|vl-|vlax-|vlr-|dcl)\b",
    re.IGNORECASE,
)

# Pattern for ObjectARX C++ API names (CamelCase starting with Ac)
_ARXREF_PATTERN = re.compile(r"^Ac[A-Z][a-zA-Z0-9]+$")

# Conceptual term → API class name expansion
_QUERY_SYNONYMS: dict[str, list[str]] = {
    "hatch": ["AcDbHatch"],
    "line": ["AcDbLine"],
    "circle": ["AcDbCircle"],
    "arc": ["AcDbArc"],
    "spline": ["AcDbSpline"],
    "ellipse": ["AcDbEllipse"],
    "polyline": ["AcDbPolyline"],
    "text": ["AcDbText", "AcDbMText"],
    "mtext": ["AcDbMText"],
    "dimension": ["AcDbDimension"],
    "block": ["AcDbBlockReference", "AcDbBlockTableRecord"],
    "layer": ["AcDbLayerTableRecord"],
    "viewport": ["AcDbViewport"],
    "table": ["AcDbTable"],
    "region": ["AcDbRegion"],
    "solid": ["AcDb3dSolid", "AcDbSolid"],
    "entity": ["AcDbEntity"],
    "object": ["AcDbObject"],
    "database": ["AcDbDatabase"],
    "reactor": ["AcEditorReactor", "AcDbObjectReactor"],
    "transaction": ["AcTransaction"],
    "jig": ["AcEdJig"],
    "command": ["AcEdCommand"],
    "point": ["AcGePoint3d"],
    "vector": ["AcGeVector3d"],
    "matrix": ["AcGeMatrix3d"],
    "curve": ["AcDbCurve"],
}


def _detect_guide_hint(query: str) -> str | None:
    """Detect likely guide from query content for better search targeting."""
    q_lower = query.lower().strip()

    # Explicit .NET/C# mention → boost managed guides
    if ".net" in q_lower or "c#" in q_lower or "managed" in q_lower:
        return "dotnet"

    # Explicit ObjectARX / C++ mention → boost native C++ guides
    if "objectarx" in q_lower or "arx" in q_lower.split():
        return "objectarx"

    # AutoLISP function name as standalone query
    if q_lower in _AUTOLISP_FUNCTIONS or q_lower.replace("-", "") in _AUTOLISP_FUNCTIONS:
        return "autolisp"

    # AutoLISP pattern in query
    if _AUTOLISP_PATTERNS.search(query):
        return "autolisp"

    return None


def _expand_query(query: str) -> list[str]:
    """Expand query with API class name synonyms."""
    tokens = query.lower().split()
    expansions: list[str] = []
    for token in tokens:
        clean = token.rstrip("s.,;:!?")
        if clean in _QUERY_SYNONYMS:
            expansions.extend(_QUERY_SYNONYMS[clean])
    return expansions


def _get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=str(_settings.chromadb_dir))
        embedding_fn = BGEM3EmbeddingFunction(model_name=_settings.embedding_model)
        _collection = client.get_collection("oarx_docs", embedding_function=embedding_fn)  # type: ignore[arg-type]
    return _collection


def preload() -> None:
    """Eagerly load ChromaDB collection and embedding model at startup."""
    logger.info("Preloading ChromaDB collection and embedding model...")
    collection = _get_collection()
    # Trigger embedding model load by encoding a dummy query
    if collection._embedding_function is not None:
        collection._embedding_function(["warmup"])
    logger.info("Preload complete — ready to serve queries.")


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
    rerank: bool = False,
) -> str:
    """Semantic search across ObjectARX 2026 documentation.

    Args:
        query: Search query (natural language or API name).
        guide: Optional guide filter (e.g. "arxref", "arxdev", "arxmgd").
        limit: Maximum number of results (default 10).
        search_mode: Search mode - "dense", "sparse", or "hybrid" (default).
        rerank: Whether to apply cross-encoder reranking (default false).

    Returns:
        JSON with ranked results including title, text chunk, guide, and relevance score.
    """
    collection = _get_collection()
    effective_limit = min(limit, 50)
    where: dict[str, Any] | None = {"guide": guide} if guide else None

    # API name fast-path: if query looks like a CamelCase API name, pin exact match first
    api_pin: list[tuple[str, float]] = []
    if _ARXREF_PATTERN.match(query.strip()):
        pin_id = f"arxref:{query.strip()}:0"
        try:
            pin_result = collection.get(ids=[pin_id])
            if pin_result["ids"]:
                api_pin = [(pin_id, 999.0)]  # high score to stay on top
        except Exception:
            pass

    # Auto-detect guide hint for better targeting (only when no explicit guide filter)
    guide_hint = _detect_guide_hint(query) if not guide else None
    autolisp_guides = {"AutoCAD-AutoLISP", "AutoCAD-AutoLISP-Reference", "AutoCAD-AutoLISP-Tutorials"}
    dotnet_guides = {"arxmgd", "arxmgd_dev"}
    objectarx_guides = {"arxref", "arxdev"}

    # Query expansion: add API class names for conceptual terms
    expanded_terms = _expand_query(query)

    # Determine candidate pool size (fetch more if reranking)
    fetch_k = max(effective_limit * 5, 50) if rerank else max(effective_limit, 50)

    ranked_ids: list[tuple[str, float]]

    if search_mode == "sparse":
        ranked_ids = _sparse_search(query, fetch_k)
    elif search_mode == "dense":
        # If guide hint detected, also run guide-filtered dense search
        boost_guides_dense: set[str] | None = None
        if guide_hint == "autolisp" and not where:
            boost_guides_dense = autolisp_guides
        elif guide_hint == "dotnet" and not where:
            boost_guides_dense = dotnet_guides
        elif guide_hint == "objectarx" and not where:
            boost_guides_dense = objectarx_guides

        if boost_guides_dense:
            unfiltered = dense_search(query, collection, top_k=fetch_k)
            filtered_results: list[tuple[str, float]] = []
            for ag in boost_guides_dense:
                filtered_results.extend(
                    dense_search(query, collection, top_k=fetch_k, where={"guide": ag})
                )
            ranked_ids = reciprocal_rank_fusion(unfiltered, filtered_results)
        else:
            ranked_ids = dense_search(query, collection, top_k=fetch_k, where=where)
    else:
        # hybrid: BM25 + dense + RRF
        dense_results = dense_search(query, collection, top_k=fetch_k, where=where)
        try:
            bm25, doc_ids = load_bm25(_settings.bm25_path)
            sparse_results = bm25_search(query, bm25, doc_ids, top_k=fetch_k)

            rrf_lists: list[list[tuple[str, float]]] = [dense_results, sparse_results]

            # Guide-specific boost: add filtered results as extra RRF input
            if not where:
                boost_guides: set[str] | None = None
                if guide_hint == "autolisp":
                    boost_guides = autolisp_guides
                elif guide_hint == "dotnet":
                    boost_guides = dotnet_guides
                elif guide_hint == "objectarx":
                    boost_guides = objectarx_guides

                if boost_guides:
                    guide_filtered = [(did, s) for did, s in sparse_results
                                      if any(did.startswith(g + ":") for g in boost_guides)]
                    if guide_filtered:
                        rrf_lists.append(guide_filtered)
                    # Also run guide-filtered dense search for stronger boost
                    for bg in boost_guides:
                        filtered_dense = dense_search(
                            query, collection, top_k=fetch_k, where={"guide": bg}
                        )
                        if filtered_dense:
                            rrf_lists.append(filtered_dense)

                # AutoLISP Reference priority: boost Reference over Tutorials
                if guide_hint == "autolisp":
                    ref_only = [(did, s) for did, s in sparse_results
                                if did.startswith("AutoCAD-AutoLISP-Reference:")]
                    if ref_only:
                        rrf_lists.append(ref_only)

            # Query expansion: add expanded query BM25 results
            if expanded_terms and not where:
                expanded_query = " ".join(expanded_terms)
                expansion_results = bm25_search(expanded_query, bm25, doc_ids, top_k=fetch_k)
                if expansion_results:
                    rrf_lists.append(expansion_results)

            ranked_ids = reciprocal_rank_fusion(*rrf_lists)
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

    # Title boosting: re-rank using title-match as additional signal
    if doc_lookup:
        boost_ids = list(doc_lookup.keys())
        boost_metas = [doc_lookup[did]["metadata"] for did in boost_ids]
        title_scores = title_boost(query, boost_ids, boost_metas)
        if title_scores:
            # Re-fuse original ranking with title scores
            ranked_ids = reciprocal_rank_fusion(ranked_ids, title_scores)

    # API name fast-path: prepend pinned result, deduplicate
    if api_pin:
        pin_id = api_pin[0][0]
        if pin_id not in doc_lookup:
            # Fetch pinned doc data
            pin_data = collection.get(ids=[pin_id], include=["documents", "metadatas"])
            if pin_data["ids"] and pin_data["documents"] and pin_data["metadatas"]:
                doc_lookup[pin_id] = {
                    "text": pin_data["documents"][0],
                    "metadata": pin_data["metadatas"][0],
                }
        ranked_ids = api_pin + [(did, s) for did, s in ranked_ids if did != pin_id]

    # Preserve ranking order from fusion
    ordered_ids = [doc_id for doc_id, _ in ranked_ids if doc_id in doc_lookup]

    # Optional reranking (skip for pinned API results to preserve fast-path)
    if rerank and ordered_ids and not api_pin:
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

    # Try multiple title variants (exact match — $contains broken in ChromaDB 1.x)
    title_variants = [class_name, f"{class_name} Class"]
    raw: dict[str, Any] = {"ids": [], "metadatas": [], "documents": []}

    for variant in title_variants:
        where_filter: dict[str, Any] = {"title": variant}
        if guide:
            where_filter = {"$and": [{"title": variant}, {"guide": guide}]}
        result = collection.get(where=where_filter, limit=50)
        if result["ids"]:
            raw = result
            break

    # If exact match failed, try ID-prefix lookup (e.g. "arxref:AcDbLine:*")
    if not raw["ids"]:
        prefix = f"{guide}:{class_name}:" if guide else f"arxref:{class_name}:"
        all_ids = collection.get(limit=0)["ids"]  # empty fetch to avoid loading docs
        # Build candidate IDs from known prefix patterns
        candidate_ids = [did for did in _get_doc_ids(collection) if did.startswith(prefix)]
        if not candidate_ids and not guide:
            # Try without guide prefix
            candidate_ids = [did for did in _get_doc_ids(collection)
                             if f":{class_name}:" in did]
        if candidate_ids:
            raw = collection.get(ids=candidate_ids[:50])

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


_doc_ids_cache: list[str] | None = None


def _get_doc_ids(collection: chromadb.Collection) -> list[str]:
    """Get all document IDs from collection (cached)."""
    global _doc_ids_cache
    if _doc_ids_cache is None:
        # Fetch all IDs without loading documents/embeddings
        _doc_ids_cache = collection.get(include=[])["ids"]
    return _doc_ids_cache
