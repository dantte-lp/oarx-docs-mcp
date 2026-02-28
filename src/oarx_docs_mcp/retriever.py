"""Hybrid retriever: BM25 + dense + RRF + reranking."""

from __future__ import annotations

import logging
import pickle
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

    import chromadb
    from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)

# Lazy-loaded singletons
_bm25: BM25Okapi | None = None
_bm25_doc_ids: list[str] = []
_reranker: Any = None


def load_bm25(bm25_path: Path) -> tuple[BM25Okapi, list[str]]:
    """Load BM25 index from pickle file."""
    global _bm25, _bm25_doc_ids
    if _bm25 is not None:
        return _bm25, _bm25_doc_ids
    if not bm25_path.exists():
        msg = f"BM25 index not found: {bm25_path}"
        raise FileNotFoundError(msg)
    with bm25_path.open("rb") as f:
        data = pickle.load(f)
    _bm25 = data["bm25"]
    _bm25_doc_ids = data["doc_ids"]
    return _bm25, _bm25_doc_ids


def bm25_search(query: str, bm25: BM25Okapi, doc_ids: list[str], top_k: int = 50) -> list[tuple[str, float]]:
    """BM25 sparse retrieval. Returns (doc_id, score) pairs."""
    tokens = query.lower().split()
    scores = bm25.get_scores(tokens)
    top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
    return [(doc_ids[i], float(scores[i])) for i in top_indices if scores[i] > 0]


def dense_search(
    query: str,
    collection: chromadb.Collection,
    top_k: int = 50,
    where: dict[str, Any] | None = None,
) -> list[tuple[str, float]]:
    """Dense vector retrieval via ChromaDB. Returns (doc_id, score) pairs."""
    kwargs: dict[str, Any] = {"query_texts": [query], "n_results": top_k}
    if where:
        kwargs["where"] = where
    raw = collection.query(**kwargs)
    results: list[tuple[str, float]] = []
    if raw["ids"] and raw["distances"]:
        for doc_id, dist in zip(raw["ids"][0], raw["distances"][0], strict=True):
            results.append((doc_id, 1.0 - dist))  # cosine distance -> similarity
    return results


def reciprocal_rank_fusion(
    *result_lists: list[tuple[str, float]],
    k: int = 60,
) -> list[tuple[str, float]]:
    """Fuse multiple ranked lists using Reciprocal Rank Fusion.

    RRF score = sum(1 / (k + rank_i)) for each list.
    """
    scores: dict[str, float] = {}
    for results in result_lists:
        for rank, (doc_id, _score) in enumerate(results):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


def title_boost(
    query: str,
    doc_ids: list[str],
    metadatas: list[dict[str, str]],
) -> list[tuple[str, float]]:
    """Score documents by query-term overlap with title. Returns (doc_id, score) pairs.

    Score = fraction of query tokens found in title (case-insensitive).
    Only returns docs with score > 0.
    """
    tokens = set(query.lower().split())
    scored: list[tuple[str, float]] = []
    for doc_id, meta in zip(doc_ids, metadatas):
        title = meta.get("title", "").lower()
        title_tokens = set(title.split())
        overlap = len(tokens & title_tokens)
        if overlap > 0:
            score = overlap / len(tokens)
            scored.append((doc_id, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


def rerank(
    query: str,
    doc_ids: list[str],
    documents: list[str],
    reranker_model: str = "BAAI/bge-reranker-v2-m3",
    top_k: int = 10,
) -> list[tuple[str, float]]:
    """Cross-encoder reranking using BGE-reranker."""
    global _reranker
    if _reranker is None:
        from FlagEmbedding import FlagReranker

        _reranker = FlagReranker(reranker_model, use_fp16=True)

    pairs = [[query, doc] for doc in documents]
    scores = _reranker.compute_score(pairs, normalize=True)
    if isinstance(scores, float):
        scores = [scores]

    scored = list(zip(doc_ids, scores, strict=True))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [(doc_id, score) for doc_id, score in scored[:top_k]]
