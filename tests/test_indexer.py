"""Tests for indexer module."""

import pickle
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from oarx_docs_mcp.indexer import (
    BGEM3EmbeddingFunction,
    build_bm25_index,
    chunk_sections,
    chunk_text,
    extract_chm,
    index_guide,
    index_offline_help,
    parse_html_content,
    parse_html_file,
    parse_html_sections,
    parse_wrapped_js,
)


def test_extract_chm_calls_7z(tmp_path: Path) -> None:
    chm_file = tmp_path / "test.chm"
    chm_file.write_bytes(b"fake chm")
    output_dir = tmp_path / "output"

    with patch("subprocess.run") as mock_run:
        mock_run.return_value.returncode = 0
        extract_chm(chm_file, output_dir, seven_zip_path="7z")

    mock_run.assert_called_once()
    cmd = mock_run.call_args[0][0]
    assert cmd[0] == "7z"
    assert str(chm_file) in cmd
    assert output_dir.exists()


def test_extract_chm_raises_on_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        extract_chm(tmp_path / "nonexistent.chm", tmp_path / "out")


def test_parse_html_file(tmp_path: Path) -> None:
    html = tmp_path / "test.htm"
    html.write_text(
        """<html><head><title>AcDbLine Class</title></head>
        <body>
        <h1>AcDbLine Class</h1>
        <p>Represents a line entity in the database.</p>
        <pre><code>AcDbLine* pLine = new AcDbLine(startPt, endPt);</code></pre>
        </body></html>""",
        encoding="utf-8",
    )
    result = parse_html_file(html)
    assert result is not None
    assert result["title"] == "AcDbLine Class"
    assert "Represents a line entity" in result["text"]
    assert "AcDbLine* pLine" in result["text"]


def test_parse_html_file_skips_short_content(tmp_path: Path) -> None:
    """parse_html_file now returns None for content shorter than 50 chars."""
    html = tmp_path / "nav.htm"
    html.write_text("<html><body><ul><li>Link1</li></ul></body></html>", encoding="utf-8")
    result = parse_html_file(html)
    assert result is None


def test_chunk_text_short() -> None:
    """Short text returns a single chunk."""
    chunks = chunk_text("Hello world", chunk_size=100, overlap=20)
    assert len(chunks) == 1
    assert chunks[0] == "Hello world"


def test_chunk_text_splits_long() -> None:
    """Long text is split into overlapping chunks."""
    text = " ".join(f"word{i}" for i in range(200))
    chunks = chunk_text(text, chunk_size=100, overlap=20)
    assert len(chunks) > 1
    # Chunks should overlap
    for i in range(len(chunks) - 1):
        end_words = set(chunks[i].split()[-5:])
        start_words = set(chunks[i + 1].split()[:5])
        assert end_words & start_words, "Chunks should overlap"


def test_chunk_text_empty() -> None:
    chunks = chunk_text("", chunk_size=100, overlap=20)
    assert chunks == []


def test_index_guide_stores_chunks(tmp_path: Path) -> None:
    """index_guide should parse HTML files and store chunks in ChromaDB collection."""
    guide_dir = tmp_path / "extracted" / "arxdev"
    guide_dir.mkdir(parents=True)
    (guide_dir / "page1.htm").write_text(
        "<html><head><title>Getting Started</title></head>"
        "<body><h1>Getting Started</h1><p>This is the ObjectARX getting started guide. "
        "It covers installation and basic usage of the SDK.</p></body></html>",
        encoding="utf-8",
    )

    collection = MagicMock()
    count = index_guide(guide_dir, "arxdev", collection, chunk_size=500, chunk_overlap=100)

    assert count > 0
    collection.add.assert_called()
    call_kwargs = collection.add.call_args
    assert len(call_kwargs.kwargs["documents"]) > 0
    assert all("arxdev" in m["guide"] for m in call_kwargs.kwargs["metadatas"])


def test_index_guide_includes_topic_type_and_book(tmp_path: Path) -> None:
    """index_guide should include topic_type and book in metadata."""
    guide_dir = tmp_path / "extracted" / "test_guide"
    guide_dir.mkdir(parents=True)
    (guide_dir / "page1.htm").write_text(
        "<html><head><title>Test Page</title>"
        '<meta name="topic-type" content="concept">'
        '<meta name="book" content="DevGuide">'
        "</head><body><h1>Test</h1>"
        "<p>This is a test page with enough content for indexing purposes.</p>"
        "</body></html>",
        encoding="utf-8",
    )

    collection = MagicMock()
    count = index_guide(guide_dir, "test_guide", collection, chunk_size=500, chunk_overlap=100)

    assert count > 0
    call_kwargs = collection.add.call_args
    meta = call_kwargs.kwargs["metadatas"][0]
    assert meta["topic_type"] == "concept"
    assert meta["book"] == "DevGuide"


def test_build_bm25_index(tmp_path: Path) -> None:
    """build_bm25_index creates a pickle file with BM25 index and doc_ids."""
    mock_collection = MagicMock()
    mock_collection.get.return_value = {
        "ids": ["doc1", "doc2"],
        "documents": ["hello world foo", "bar baz qux"],
    }

    bm25_path = tmp_path / "bm25_index.pkl"
    build_bm25_index(mock_collection, bm25_path)

    assert bm25_path.exists()
    with bm25_path.open("rb") as f:
        data = pickle.load(f)
    assert "bm25" in data
    assert data["doc_ids"] == ["doc1", "doc2"]


def test_build_bm25_index_no_documents(tmp_path: Path) -> None:
    """build_bm25_index skips when no documents exist."""
    mock_collection = MagicMock()
    mock_collection.get.return_value = {
        "ids": [],
        "documents": [],
    }

    bm25_path = tmp_path / "bm25_index.pkl"
    build_bm25_index(mock_collection, bm25_path)

    assert not bm25_path.exists()


def test_bgem3_embedding_function_lazy_load() -> None:
    """BGEM3EmbeddingFunction should not load model on init."""
    ef = BGEM3EmbeddingFunction(model_name="BAAI/bge-m3")
    assert ef._model is None
    assert ef._model_name == "BAAI/bge-m3"


def test_parse_html_content_extracts_text() -> None:
    html = """<html><head><title>LINE Command</title>
    <meta name="topic-type" content="reference">
    <meta name="book" content="GeneralUser">
    </head><body><h1>LINE</h1>
    <p>Creates a series of contiguous line segments. Each segment is a line object.</p>
    </body></html>"""
    result = parse_html_content(html, "test.htm")
    assert result is not None
    assert result["title"] == "LINE Command"
    assert "contiguous line segments" in result["text"]
    assert result["topic_type"] == "reference"
    assert result["book"] == "GeneralUser"


def test_parse_html_content_returns_none_for_short_text() -> None:
    html = "<html><body><p>Hi</p></body></html>"
    result = parse_html_content(html, "short.htm")
    assert result is None


def test_parse_wrapped_js(tmp_path: Path) -> None:
    js_file = tmp_path / "GUID-ABC.htm.js"
    html_content = (
        "<html><head><title>CIRCLE Command</title>"
        '<meta name="topic-type" content="reference">'
        '<meta name="book" content="GeneralUser">'
        "</head><body><h1>CIRCLE</h1>"
        "<p>Creates a circle. You can specify the center and radius.</p>"
        "</body></html>"
    )
    escaped = html_content.replace('"', '\\"')
    js_file.write_text(f'var topic = "{escaped}";', encoding="utf-8")

    result = parse_wrapped_js(js_file)
    assert result is not None
    assert result["title"] == "CIRCLE Command"
    assert "center and radius" in result["text"]
    assert result["topic_type"] == "reference"


def test_parse_wrapped_js_with_signature(tmp_path: Path) -> None:
    js_file = tmp_path / "GUID-XYZ.htm.js"
    html = (
        "<html><head><title>ARC</title></head><body>"
        "<p>Creates an arc. Specify three points on the arc circumference.</p>"
        "</body></html>"
    )
    escaped = html.replace('"', '\\"')
    content = f'var topic = "{escaped}";\n// SIG // Begin signature block\n// SIG // more sig data'
    js_file.write_text(content, encoding="utf-8")

    result = parse_wrapped_js(js_file)
    assert result is not None
    assert result["title"] == "ARC"
    assert "circumference" in result["text"]


def test_parse_wrapped_js_returns_none_for_invalid(tmp_path: Path) -> None:
    js_file = tmp_path / "bad.htm.js"
    js_file.write_text("not a valid wrapped file", encoding="utf-8")
    result = parse_wrapped_js(js_file)
    assert result is None


def test_index_offline_help(tmp_path: Path) -> None:
    """index_offline_help should parse .htm.js files and store chunks."""
    wrapped_dir = tmp_path / "wrapped-filesACD"
    wrapped_dir.mkdir()

    html = (
        "<html><head><title>MOVE Command</title>"
        '<meta name="topic-type" content="reference">'
        '<meta name="book" content="GeneralUser">'
        "</head><body><h1>MOVE</h1>"
        "<p>Moves objects a specified distance in a specified direction.</p>"
        "</body></html>"
    )
    escaped = html.replace('"', '\\"')
    (wrapped_dir / "GUID-MOVE.htm.js").write_text(
        f'var topic = "{escaped}";',
        encoding="utf-8",
    )

    collection = MagicMock()
    count = index_offline_help(
        tmp_path,
        "wrapped-filesACD",
        collection,
        chunk_size=500,
        chunk_overlap=100,
    )

    assert count > 0
    collection.add.assert_called()
    call_kwargs = collection.add.call_args
    meta = call_kwargs.kwargs["metadatas"][0]
    assert meta["guide"] == "ACD-Offline"
    assert meta["topic_type"] == "reference"
    assert meta["book"] == "GeneralUser"


def test_index_offline_help_skips_missing_dir(tmp_path: Path) -> None:
    collection = MagicMock()
    count = index_offline_help(tmp_path, "nonexistent", collection)
    assert count == 0
    collection.add.assert_not_called()


# --- Section-aware chunking tests ---


def test_parse_html_sections_extracts_headings() -> None:
    """parse_html_sections extracts structured sections from HTML headings."""
    html = """<html><head><title>AcDbCircle</title></head><body>
    <h1>AcDbCircle</h1>
    <h2>Description</h2>
    <p>Represents a circle entity in the drawing database.</p>
    <h2>Members</h2>
    <p>center(), radius(), setCenter(), setRadius()</p>
    </body></html>"""
    result = parse_html_sections(html, "AcDbCircle.html")
    assert result is not None
    assert result["title"] == "AcDbCircle"
    assert len(result["sections"]) >= 2
    headings = [h for h, _ in result["sections"]]
    assert "Description" in headings
    assert "Members" in headings


def test_parse_html_sections_doc_o_matic() -> None:
    """parse_html_sections handles Doc-O-Matic Element14 section headers."""
    html = """<html><head><title>AcDbLine</title></head><body>
    <div class="Element14">Class Hierarchy</div>
    <p>AcRxObject &gt; AcDbObject &gt; AcDbEntity &gt; AcDbLine</p>
    <div class="Element14">Description</div>
    <p>The AcDbLine class represents the line entity.</p>
    </body></html>"""
    result = parse_html_sections(html, "AcDbLine.html")
    assert result is not None
    headings = [h for h, _ in result["sections"]]
    assert "Class Hierarchy" in headings
    assert "Description" in headings


def test_chunk_sections_title_prefix() -> None:
    """chunk_sections prepends page title to each chunk."""
    sections = [("Description", "The AcDbLine class represents a line.")]
    chunks = chunk_sections("AcDbLine", sections)
    assert len(chunks) == 1
    assert chunks[0].startswith("# AcDbLine\n")
    assert "## Description" in chunks[0]


def test_chunk_sections_merges_small_sections() -> None:
    """Small consecutive sections are merged into one chunk."""
    sections = [
        ("Heading1", "Short text one."),
        ("Heading2", "Short text two."),
        ("Heading3", "Short text three."),
    ]
    chunks = chunk_sections("Title", sections, chunk_size=800)
    # All three short sections should be merged into one chunk
    assert len(chunks) == 1
    assert "## Heading1" in chunks[0]
    assert "## Heading2" in chunks[0]
    assert "## Heading3" in chunks[0]


def test_chunk_sections_splits_large_sections() -> None:
    """A section exceeding chunk_size is split into multiple chunks."""
    long_text = " ".join(f"word{i}" for i in range(500))
    sections = [("LargeSection", long_text)]
    chunks = chunk_sections("Title", sections, chunk_size=200, overlap=50)
    assert len(chunks) > 1
    # Each chunk should have the title prefix
    for c in chunks:
        assert c.startswith("# Title\n")
        assert "## LargeSection" in c


def test_chunk_sections_empty() -> None:
    """Empty sections produce no chunks."""
    chunks = chunk_sections("Title", [])
    assert chunks == []


def test_index_guide_section_aware(tmp_path: Path) -> None:
    """index_guide with section_aware=True includes title prefix in chunks."""
    guide_dir = tmp_path / "guide"
    guide_dir.mkdir()
    (guide_dir / "page.htm").write_text(
        "<html><head><title>AcDbTest</title></head><body>"
        "<h1>AcDbTest</h1>"
        "<h2>Description</h2>"
        "<p>This is a test class for verifying section-aware chunking works properly.</p>"
        "</body></html>",
        encoding="utf-8",
    )

    collection = MagicMock()
    count = index_guide(guide_dir, "test", collection, section_aware=True)
    assert count > 0
    call_kwargs = collection.add.call_args
    doc = call_kwargs.kwargs["documents"][0]
    assert "# AcDbTest" in doc
