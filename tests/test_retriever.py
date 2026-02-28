"""Tests for retriever module."""

import pickle
from pathlib import Path
from unittest.mock import MagicMock, patch

from rank_bm25 import BM25Okapi

from oarx_docs_mcp.retriever import (
    bm25_search,
    load_bm25,
    reciprocal_rank_fusion,
    rerank,
)


def test_reciprocal_rank_fusion_single_list() -> None:
    """RRF with a single list preserves ranking order."""
    results = [("doc1", 0.9), ("doc2", 0.7), ("doc3", 0.5)]
    fused = reciprocal_rank_fusion(results, k=60)
    assert len(fused) == 3
    # Order should be preserved
    assert fused[0][0] == "doc1"
    assert fused[1][0] == "doc2"
    assert fused[2][0] == "doc3"


def test_reciprocal_rank_fusion_multiple_lists() -> None:
    """RRF with multiple lists boosts docs appearing in both."""
    list1 = [("doc1", 0.9), ("doc2", 0.7), ("doc3", 0.5)]
    list2 = [("doc2", 0.8), ("doc3", 0.6), ("doc1", 0.4)]
    fused = reciprocal_rank_fusion(list1, list2, k=60)
    assert len(fused) == 3
    # All docs should appear
    doc_ids = [doc_id for doc_id, _ in fused]
    assert set(doc_ids) == {"doc1", "doc2", "doc3"}


def test_reciprocal_rank_fusion_disjoint_lists() -> None:
    """RRF with disjoint lists includes all documents."""
    list1 = [("doc1", 0.9), ("doc2", 0.7)]
    list2 = [("doc3", 0.8), ("doc4", 0.6)]
    fused = reciprocal_rank_fusion(list1, list2, k=60)
    assert len(fused) == 4


def test_reciprocal_rank_fusion_empty() -> None:
    """RRF with empty lists returns empty."""
    fused = reciprocal_rank_fusion([], [])
    assert fused == []


def test_bm25_search() -> None:
    """BM25 search returns relevant documents."""
    corpus = [
        "acdbline class represents a line entity in the database",
        "acdbcircle class represents a circle entity in the database",
        "acdbpolyline class represents a polyline entity",
    ]
    tokenized = [doc.lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized)
    doc_ids = ["doc1", "doc2", "doc3"]

    results = bm25_search("line entity", bm25, doc_ids, top_k=3)
    assert len(results) >= 1
    # "line" should match doc1 and doc3
    result_ids = [doc_id for doc_id, _ in results]
    assert "doc1" in result_ids


def test_bm25_search_no_matches() -> None:
    """BM25 search with no matching terms returns empty."""
    corpus = ["alpha beta gamma", "delta epsilon zeta"]
    tokenized = [doc.lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized)
    doc_ids = ["doc1", "doc2"]

    results = bm25_search("xxxxxxxxx", bm25, doc_ids, top_k=3)
    assert results == []


def test_load_bm25(tmp_path: Path) -> None:
    """load_bm25 loads a pickled BM25 index."""
    import oarx_docs_mcp.retriever as retriever_mod

    # Reset singleton state
    retriever_mod._bm25 = None
    retriever_mod._bm25_doc_ids = []

    corpus = ["hello world", "foo bar"]
    tokenized = [doc.split() for doc in corpus]
    bm25 = BM25Okapi(tokenized)
    doc_ids = ["doc1", "doc2"]

    index_path = tmp_path / "bm25_index.pkl"
    with index_path.open("wb") as f:
        pickle.dump({"bm25": bm25, "doc_ids": doc_ids}, f)

    loaded_bm25, loaded_ids = load_bm25(index_path)
    assert loaded_ids == ["doc1", "doc2"]
    assert loaded_bm25 is not None

    # Clean up singleton
    retriever_mod._bm25 = None
    retriever_mod._bm25_doc_ids = []


def test_load_bm25_missing_file(tmp_path: Path) -> None:
    """load_bm25 raises FileNotFoundError for missing file."""
    import oarx_docs_mcp.retriever as retriever_mod

    retriever_mod._bm25 = None
    retriever_mod._bm25_doc_ids = []

    import pytest

    with pytest.raises(FileNotFoundError):
        load_bm25(tmp_path / "nonexistent.pkl")


def test_rerank_with_mock() -> None:
    """Rerank reorders documents by cross-encoder scores."""
    mock_reranker = MagicMock()
    mock_reranker.compute_score.return_value = [0.3, 0.9, 0.1]

    with patch("oarx_docs_mcp.retriever._reranker", mock_reranker):
        results = rerank(
            query="line entity",
            doc_ids=["doc1", "doc2", "doc3"],
            documents=["text1", "text2", "text3"],
            top_k=3,
        )

    assert len(results) == 3
    # doc2 should be first (score 0.9)
    assert results[0][0] == "doc2"
    assert results[0][1] == 0.9
    # doc1 should be second (score 0.3)
    assert results[1][0] == "doc1"
    # doc3 should be last (score 0.1)
    assert results[2][0] == "doc3"


def test_rerank_single_document() -> None:
    """Rerank handles single document (compute_score returns float)."""
    mock_reranker = MagicMock()
    mock_reranker.compute_score.return_value = 0.85

    with patch("oarx_docs_mcp.retriever._reranker", mock_reranker):
        results = rerank(
            query="line",
            doc_ids=["doc1"],
            documents=["AcDbLine class"],
            top_k=1,
        )

    assert len(results) == 1
    assert results[0] == ("doc1", 0.85)


def test_rerank_top_k_limits() -> None:
    """Rerank respects top_k parameter."""
    mock_reranker = MagicMock()
    mock_reranker.compute_score.return_value = [0.9, 0.7, 0.5, 0.3, 0.1]

    with patch("oarx_docs_mcp.retriever._reranker", mock_reranker):
        results = rerank(
            query="test",
            doc_ids=["d1", "d2", "d3", "d4", "d5"],
            documents=["t1", "t2", "t3", "t4", "t5"],
            top_k=2,
        )

    assert len(results) == 2
