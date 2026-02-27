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
    mock_results = {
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

    with patch("oarx_docs_mcp.server._get_collection") as mock_get:
        mock_collection = MagicMock()
        mock_collection.query.return_value = mock_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import search_docs

        result = await search_docs(query="line entity")

    parsed = json.loads(result)
    assert "results" in parsed
    assert len(parsed["results"]) == 2
    assert parsed["results"][0]["title"] == "AcDbLine Class"


async def test_search_docs_with_guide_filter() -> None:
    mock_results = {
        "ids": [["arxdev:intro:0"]],
        "documents": [["Getting started with ObjectARX"]],
        "metadatas": [[{"guide": "arxdev", "title": "Introduction", "source_file": "intro.htm"}]],
        "distances": [[0.2]],
    }

    with patch("oarx_docs_mcp.server._get_collection") as mock_get:
        mock_collection = MagicMock()
        mock_collection.query.return_value = mock_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import search_docs

        await search_docs(query="getting started", guide="arxdev")

    mock_collection.query.assert_called_once()
    call_kwargs = mock_collection.query.call_args.kwargs
    assert call_kwargs["where"] == {"guide": "arxdev"}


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
