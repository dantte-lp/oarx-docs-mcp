"""Tests for MCP server tools."""

import json
from unittest.mock import MagicMock, patch

from oarx_docs_mcp.config import ALL_GUIDES
from oarx_docs_mcp.server import list_guides


async def test_list_guides() -> None:
    result = await list_guides()
    parsed = json.loads(result)
    assert isinstance(parsed, dict)
    assert "guides" in parsed
    assert len(parsed["guides"]) == len(ALL_GUIDES)
    assert any(g["name"] == "arxref" for g in parsed["guides"])
    assert any(g["name"] == "AutoCAD-AutoLISP" for g in parsed["guides"])


async def test_search_docs_returns_results() -> None:
    mock_query_results = {
        "ids": [["arxref:AcDbLine:0", "arxref:AcDbCircle:0"]],
        "documents": [["AcDbLine represents a line", "AcDbCircle represents a circle"]],
        "metadatas": [
            [
                {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
                {"guide": "arxref", "title": "AcDbCircle Class", "source_file": "AcDbCircle.htm"},
            ]
        ],
        "distances": [[0.1, 0.3]],
    }

    mock_get_results = {
        "ids": ["arxref:AcDbLine:0", "arxref:AcDbCircle:0"],
        "documents": ["AcDbLine represents a line", "AcDbCircle represents a circle"],
        "metadatas": [
            {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
            {"guide": "arxref", "title": "AcDbCircle Class", "source_file": "AcDbCircle.htm"},
        ],
    }

    with (
        patch("oarx_docs_mcp.server._get_collection") as mock_get,
        patch("oarx_docs_mcp.server.load_bm25", side_effect=FileNotFoundError("no index")),
    ):
        mock_collection = MagicMock()
        mock_collection.query.return_value = mock_query_results
        mock_collection.get.return_value = mock_get_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import search_docs

        result = await search_docs(query="line entity")

    parsed = json.loads(result)
    assert "results" in parsed
    assert len(parsed["results"]) == 2
    assert parsed["results"][0]["title"] == "AcDbLine Class"


async def test_search_docs_with_guide_filter() -> None:
    mock_query_results = {
        "ids": [["arxdev:intro:0"]],
        "documents": [["Getting started with ObjectARX"]],
        "metadatas": [[{"guide": "arxdev", "title": "Introduction", "source_file": "intro.htm"}]],
        "distances": [[0.2]],
    }

    mock_get_results = {
        "ids": ["arxdev:intro:0"],
        "documents": ["Getting started with ObjectARX"],
        "metadatas": [{"guide": "arxdev", "title": "Introduction", "source_file": "intro.htm"}],
    }

    with (
        patch("oarx_docs_mcp.server._get_collection") as mock_get,
        patch("oarx_docs_mcp.server.load_bm25", side_effect=FileNotFoundError("no index")),
    ):
        mock_collection = MagicMock()
        mock_collection.query.return_value = mock_query_results
        mock_collection.get.return_value = mock_get_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import search_docs

        await search_docs(query="getting started", guide="arxdev")

    mock_collection.query.assert_called_once()
    call_kwargs = mock_collection.query.call_args.kwargs
    assert call_kwargs["where"] == {"guide": "arxdev"}


async def test_search_docs_dense_mode() -> None:
    """Dense-only mode uses only ChromaDB vector search."""
    mock_query_results = {
        "ids": [["arxref:AcDbLine:0"]],
        "documents": [["AcDbLine represents a line"]],
        "metadatas": [[{"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"}]],
        "distances": [[0.1]],
    }

    mock_get_results = {
        "ids": ["arxref:AcDbLine:0"],
        "documents": ["AcDbLine represents a line"],
        "metadatas": [{"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"}],
    }

    with patch("oarx_docs_mcp.server._get_collection") as mock_get:
        mock_collection = MagicMock()
        mock_collection.query.return_value = mock_query_results
        mock_collection.get.return_value = mock_get_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import search_docs

        result = await search_docs(query="line entity", search_mode="dense")

    parsed = json.loads(result)
    assert "results" in parsed
    assert len(parsed["results"]) == 1
    assert parsed["results"][0]["title"] == "AcDbLine Class"


async def test_search_docs_sparse_mode() -> None:
    """Sparse-only mode uses only BM25 search."""
    from rank_bm25 import BM25Okapi

    # Need 3+ docs so BM25 IDF produces positive scores for discriminating terms
    corpus = [
        "acdbline represents a line entity in the database",
        "acdbcircle represents a circle entity in the database",
        "color settings and layer management utilities",
    ]
    tokenized = [doc.lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized)
    doc_ids = ["arxref:AcDbLine:0", "arxref:AcDbCircle:0", "arxref:LayerMgr:0"]

    mock_get_results = {
        "ids": ["arxref:AcDbLine:0", "arxref:AcDbCircle:0"],
        "documents": [
            "AcDbLine represents a line entity in the database",
            "AcDbCircle represents a circle entity in the database",
        ],
        "metadatas": [
            {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
            {"guide": "arxref", "title": "AcDbCircle Class", "source_file": "AcDbCircle.htm"},
        ],
    }

    with (
        patch("oarx_docs_mcp.server._get_collection") as mock_get,
        patch("oarx_docs_mcp.server.load_bm25", return_value=(bm25, doc_ids)),
    ):
        mock_collection = MagicMock()
        mock_collection.get.return_value = mock_get_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import search_docs

        result = await search_docs(query="line entity", search_mode="sparse")

    parsed = json.loads(result)
    assert "results" in parsed
    assert len(parsed["results"]) >= 1
    # BM25 should rank "line" doc first
    assert parsed["results"][0]["title"] == "AcDbLine Class"


async def test_search_docs_hybrid_mode() -> None:
    """Hybrid mode fuses BM25 and dense results via RRF."""
    from rank_bm25 import BM25Okapi

    corpus = [
        "acdbline represents a line entity in the database",
        "acdbcircle represents a circle entity in the database",
        "color settings and layer management utilities",
    ]
    tokenized = [doc.lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized)
    bm25_doc_ids = ["arxref:AcDbLine:0", "arxref:AcDbCircle:0", "arxref:LayerMgr:0"]

    mock_query_results = {
        "ids": [["arxref:AcDbLine:0", "arxref:AcDbCircle:0"]],
        "documents": [["AcDbLine represents a line entity", "AcDbCircle represents a circle entity"]],
        "metadatas": [
            [
                {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
                {"guide": "arxref", "title": "AcDbCircle Class", "source_file": "AcDbCircle.htm"},
            ]
        ],
        "distances": [[0.1, 0.3]],
    }

    mock_get_results = {
        "ids": ["arxref:AcDbLine:0", "arxref:AcDbCircle:0"],
        "documents": ["AcDbLine represents a line entity", "AcDbCircle represents a circle entity"],
        "metadatas": [
            {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
            {"guide": "arxref", "title": "AcDbCircle Class", "source_file": "AcDbCircle.htm"},
        ],
    }

    with (
        patch("oarx_docs_mcp.server._get_collection") as mock_get,
        patch("oarx_docs_mcp.server.load_bm25", return_value=(bm25, bm25_doc_ids)),
    ):
        mock_collection = MagicMock()
        mock_collection.query.return_value = mock_query_results
        mock_collection.get.return_value = mock_get_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import search_docs

        result = await search_docs(query="line entity", search_mode="hybrid")

    parsed = json.loads(result)
    assert "results" in parsed
    assert len(parsed["results"]) >= 1


async def test_lookup_class_exact_match() -> None:
    mock_results = {
        "ids": ["arxref:AcDbLine:0", "arxref:AcDbLine:1"],
        "documents": ["AcDbLine class reference...", "AcDbLine methods..."],
        "metadatas": [
            {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
            {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
        ],
    }

    with patch("oarx_docs_mcp.server._get_collection") as mock_get:
        mock_collection = MagicMock()
        mock_collection.get.return_value = mock_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import lookup_class

        result = await lookup_class(class_name="AcDbLine")

    parsed = json.loads(result)
    assert parsed["class_name"] == "AcDbLine"
    assert len(parsed["chunks"]) == 2
    mock_collection.get.assert_called_once()
