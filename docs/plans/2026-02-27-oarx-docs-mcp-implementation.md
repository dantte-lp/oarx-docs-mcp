# ObjectARX Documentation MCP Server — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build an MCP server that provides semantic search over the full ObjectARX 2026 SDK documentation (CHM files) using ChromaDB + sentence-transformers, containerized with podman-compose.

**Architecture:** One-time indexer extracts CHM→HTML→chunks→ChromaDB. MCP server exposes 3 tools (search_docs, lookup_class, list_guides) over stdio transport. Everything runs in containers via podman-compose (python:3.13-trixie base).

**Tech Stack:** Python 3.13, uv, FastMCP (mcp SDK), ChromaDB, sentence-transformers (all-MiniLM-L6-v2), BeautifulSoup4, p7zip-full, ruff, mypy, podman-compose

---

### Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.python-version`
- Create: `.gitignore`
- Create: `src/oarx_docs_mcp/__init__.py`
- Create: `src/oarx_docs_mcp/__main__.py`
- Create: `tests/__init__.py`

**Step 1: Create pyproject.toml**

```toml
[project]
name = "oarx-docs-mcp"
version = "0.1.0"
description = "MCP server for ObjectARX 2026 documentation semantic search"
readme = "README.md"
license = "MIT"
requires-python = ">=3.13"
dependencies = [
    "mcp[cli]>=1.2.1,<2.0",
    "chromadb>=1.5,<2.0",
    "sentence-transformers>=5.0,<6.0",
    "beautifulsoup4>=4.12",
    "lxml>=5.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "ruff>=0.9",
    "mypy>=1.14",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/oarx_docs_mcp"]

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"

[tool.ruff]
target-version = "py313"
line-length = 120
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "W", "I", "UP", "B", "SIM", "TCH", "RUF"]

[tool.ruff.lint.isort]
known-first-party = ["oarx_docs_mcp"]

[tool.mypy]
python_version = "3.13"
strict = true
packages = ["oarx_docs_mcp"]
mypy_path = "src"
```

**Step 2: Create .python-version**

```
3.13
```

**Step 3: Create .gitignore**

```gitignore
__pycache__/
*.pyc
.venv/
data/
*.egg-info/
dist/
.mypy_cache/
.ruff_cache/
.pytest_cache/
extracted/
```

**Step 4: Create src/oarx_docs_mcp/__init__.py**

```python
"""ObjectARX 2026 documentation MCP server."""
```

**Step 5: Create src/oarx_docs_mcp/__main__.py**

```python
"""Entry point: python -m oarx_docs_mcp"""

from oarx_docs_mcp.server import mcp

mcp.run()
```

**Step 6: Create tests/__init__.py**

Empty file.

**Step 7: Run uv sync**

Run: `uv sync`
Expected: lockfile created, dependencies installed.

**Step 8: Verify ruff and mypy work**

Run: `uv run ruff check src/ tests/`
Expected: no errors

Run: `uv run mypy src/`
Expected: no errors (may have minor warnings on empty modules, that's fine)

**Step 9: Commit**

```bash
git init
git add pyproject.toml .python-version .gitignore src/ tests/
git commit -m "feat: project scaffolding with uv, ruff, mypy"
```

---

### Task 2: Config Module

**Files:**
- Create: `src/oarx_docs_mcp/config.py`
- Create: `tests/test_config.py`

**Step 1: Write the failing test**

```python
"""Tests for config module."""

from pathlib import Path

from oarx_docs_mcp.config import Settings


def test_default_settings() -> None:
    settings = Settings()
    assert settings.chm_dir == Path("/docs")
    assert settings.data_dir == Path("/app/data")
    assert settings.chromadb_dir == Path("/app/data/chromadb")
    assert settings.extract_dir == Path("/app/data/extracted")
    assert settings.embedding_model == "all-MiniLM-L6-v2"
    assert settings.chunk_size == 800
    assert settings.chunk_overlap == 200


def test_settings_from_env(monkeypatch: object) -> None:
    import pytest

    mp = pytest.MonkeyPatch()
    mp.setenv("OARX_CHM_DIR", "/custom/docs")
    mp.setenv("OARX_DATA_DIR", "/custom/data")
    mp.setenv("OARX_CHUNK_SIZE", "500")
    s = Settings()
    assert s.chm_dir == Path("/custom/docs")
    assert s.data_dir == Path("/custom/data")
    assert s.chunk_size == 500
    mp.undo()
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL — `ImportError: cannot import name 'Settings'`

**Step 3: Write minimal implementation**

```python
"""Configuration for oarx-docs-mcp."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Settings:
    """Application settings, configurable via environment variables."""

    chm_dir: Path = field(default_factory=lambda: Path(os.environ.get("OARX_CHM_DIR", "/docs")))
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("OARX_DATA_DIR", "/app/data")))
    embedding_model: str = field(default_factory=lambda: os.environ.get("OARX_EMBEDDING_MODEL", "all-MiniLM-L6-v2"))
    chunk_size: int = field(default_factory=lambda: int(os.environ.get("OARX_CHUNK_SIZE", "800")))
    chunk_overlap: int = field(default_factory=lambda: int(os.environ.get("OARX_CHUNK_OVERLAP", "200")))

    @property
    def chromadb_dir(self) -> Path:
        return self.data_dir / "chromadb"

    @property
    def extract_dir(self) -> Path:
        return self.data_dir / "extracted"


GUIDES: dict[str, str] = {
    "arxref": "ObjectARX C++ Reference",
    "arxmgd": "Managed .NET Reference",
    "arxdev": "ObjectARX Developer's Guide",
    "arxmgd_dev": "Managed .NET Developer's Guide",
    "arxiop": "Interoperability Guide",
    "arxmgr": "Migration Guide",
    "arxdoc": "Documentation Index",
    "readarx": "Readme",
}
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_config.py -v`
Expected: 2 passed

**Step 5: Lint + type check**

Run: `uv run ruff check src/oarx_docs_mcp/config.py tests/test_config.py`
Run: `uv run mypy src/oarx_docs_mcp/config.py`
Expected: no errors

**Step 6: Commit**

```bash
git add src/oarx_docs_mcp/config.py tests/test_config.py
git commit -m "feat: add config module with env-based settings"
```

---

### Task 3: CHM Extraction (indexer — phase 1)

**Files:**
- Create: `src/oarx_docs_mcp/indexer.py`
- Create: `tests/test_indexer.py`

**Step 1: Write the failing test for CHM extraction**

```python
"""Tests for indexer module."""

from pathlib import Path
from unittest.mock import patch

import pytest

from oarx_docs_mcp.indexer import extract_chm


def test_extract_chm_calls_7z(tmp_path: Path) -> None:
    chm_file = tmp_path / "test.chm"
    chm_file.write_bytes(b"fake chm")
    output_dir = tmp_path / "output"

    with patch("subprocess.run") as mock_run:
        mock_run.return_value.returncode = 0
        extract_chm(chm_file, output_dir)

    mock_run.assert_called_once()
    args = mock_run.call_args
    assert "7z" in args[0][0][0] or "7z" in str(args[0][0])
    assert str(chm_file) in str(args[0][0])
    assert output_dir.exists()


def test_extract_chm_raises_on_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        extract_chm(tmp_path / "nonexistent.chm", tmp_path / "out")
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_indexer.py::test_extract_chm_calls_7z -v`
Expected: FAIL — `ImportError`

**Step 3: Write minimal implementation**

```python
"""Indexer: CHM → HTML → chunks → ChromaDB."""

from __future__ import annotations

import subprocess
from pathlib import Path


def extract_chm(chm_path: Path, output_dir: Path) -> Path:
    """Extract a CHM file to HTML using 7z.

    Returns the output directory.
    """
    if not chm_path.exists():
        raise FileNotFoundError(f"CHM file not found: {chm_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["7z", "x", "-y", f"-o{output_dir}", str(chm_path)],
        check=True,
        capture_output=True,
    )
    return output_dir
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_indexer.py -v`
Expected: 2 passed

**Step 5: Commit**

```bash
git add src/oarx_docs_mcp/indexer.py tests/test_indexer.py
git commit -m "feat: add CHM extraction via 7z"
```

---

### Task 4: HTML Parsing (indexer — phase 2)

**Files:**
- Modify: `src/oarx_docs_mcp/indexer.py`
- Modify: `tests/test_indexer.py`

**Step 1: Write the failing test for HTML parsing**

Add to `tests/test_indexer.py`:

```python
from oarx_docs_mcp.indexer import parse_html_file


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


def test_parse_html_file_skips_non_content(tmp_path: Path) -> None:
    html = tmp_path / "nav.htm"
    html.write_text("<html><body><ul><li>Link1</li></ul></body></html>", encoding="utf-8")
    result = parse_html_file(html)
    # Very short content pages should still parse but text will be minimal
    assert result is not None
    assert "title" in result
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_indexer.py::test_parse_html_file -v`
Expected: FAIL — `ImportError`

**Step 3: Write implementation**

Add to `src/oarx_docs_mcp/indexer.py`:

```python
from typing import Any

from bs4 import BeautifulSoup


def parse_html_file(path: Path) -> dict[str, Any] | None:
    """Parse an HTML file and extract title, text content, and metadata."""
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    soup = BeautifulSoup(content, "lxml")

    # Extract title
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else path.stem

    # Remove script and style tags
    for tag in soup(["script", "style", "nav"]):
        tag.decompose()

    # Extract text preserving code blocks
    text = soup.get_text(separator="\n", strip=True)

    return {
        "title": title,
        "text": text,
        "path": str(path),
    }
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_indexer.py -v`
Expected: all passed

**Step 5: Lint + type check**

Run: `uv run ruff check src/oarx_docs_mcp/indexer.py`
Run: `uv run mypy src/oarx_docs_mcp/indexer.py`

**Step 6: Commit**

```bash
git add src/oarx_docs_mcp/indexer.py tests/test_indexer.py
git commit -m "feat: add HTML parsing with BeautifulSoup"
```

---

### Task 5: Text Chunking (indexer — phase 3)

**Files:**
- Modify: `src/oarx_docs_mcp/indexer.py`
- Modify: `tests/test_indexer.py`

**Step 1: Write the failing test for chunking**

Add to `tests/test_indexer.py`:

```python
from oarx_docs_mcp.indexer import chunk_text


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
        # The end of chunk[i] and start of chunk[i+1] should share some words
        end_words = set(chunks[i].split()[-5:])
        start_words = set(chunks[i + 1].split()[:5])
        assert end_words & start_words, "Chunks should overlap"


def test_chunk_text_empty() -> None:
    chunks = chunk_text("", chunk_size=100, overlap=20)
    assert chunks == []
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_indexer.py::test_chunk_text_short -v`
Expected: FAIL — `ImportError`

**Step 3: Write implementation**

Add to `src/oarx_docs_mcp/indexer.py`:

```python
def chunk_text(text: str, chunk_size: int = 800, overlap: int = 200) -> list[str]:
    """Split text into overlapping chunks by character count.

    Splits on whitespace boundaries to avoid breaking words.
    """
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size

        # If not at the end, try to break at whitespace
        if end < len(text):
            # Look for last whitespace before end
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        # Move forward by chunk_size - overlap
        start += chunk_size - overlap
        if start <= (end - chunk_size + overlap):
            # Prevent infinite loop
            start = end

    return chunks
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_indexer.py -v`
Expected: all passed

**Step 5: Commit**

```bash
git add src/oarx_docs_mcp/indexer.py tests/test_indexer.py
git commit -m "feat: add text chunking with overlap"
```

---

### Task 6: ChromaDB Indexing Pipeline (indexer — phase 4)

**Files:**
- Modify: `src/oarx_docs_mcp/indexer.py`
- Modify: `tests/test_indexer.py`

**Step 1: Write the failing test for the full pipeline**

Add to `tests/test_indexer.py`:

```python
from unittest.mock import MagicMock

from oarx_docs_mcp.config import Settings
from oarx_docs_mcp.indexer import index_guide


def test_index_guide_stores_chunks(tmp_path: Path) -> None:
    """index_guide should parse HTML files and store chunks in ChromaDB collection."""
    # Create fake extracted HTML directory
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
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_indexer.py::test_index_guide_stores_chunks -v`
Expected: FAIL — `ImportError`

**Step 3: Write implementation**

Add to `src/oarx_docs_mcp/indexer.py`:

```python
import chromadb


def index_guide(
    guide_dir: Path,
    guide_name: str,
    collection: chromadb.Collection,
    chunk_size: int = 800,
    chunk_overlap: int = 200,
) -> int:
    """Index all HTML files from an extracted guide directory into ChromaDB.

    Returns the number of chunks indexed.
    """
    htm_files = sorted(guide_dir.rglob("*.htm")) + sorted(guide_dir.rglob("*.html"))
    total_chunks = 0
    batch_ids: list[str] = []
    batch_docs: list[str] = []
    batch_meta: list[dict[str, str]] = []

    for htm_file in htm_files:
        parsed = parse_html_file(htm_file)
        if parsed is None or len(parsed["text"]) < 50:
            continue

        chunks = chunk_text(parsed["text"], chunk_size=chunk_size, overlap=chunk_overlap)

        for i, chunk in enumerate(chunks):
            doc_id = f"{guide_name}:{htm_file.stem}:{i}"
            batch_ids.append(doc_id)
            batch_docs.append(chunk)
            batch_meta.append({
                "guide": guide_name,
                "title": parsed["title"],
                "source_file": htm_file.name,
            })
            total_chunks += 1

            # Batch insert every 500 chunks
            if len(batch_ids) >= 500:
                collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)
                batch_ids, batch_docs, batch_meta = [], [], []

    # Final batch
    if batch_ids:
        collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)

    return total_chunks


def run_indexer(settings: Settings | None = None) -> None:
    """Run the full indexing pipeline: extract CHMs → parse → store in ChromaDB."""
    if settings is None:
        settings = Settings()

    settings.extract_dir.mkdir(parents=True, exist_ok=True)
    settings.chromadb_dir.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(settings.chromadb_dir))
    # Delete existing collection if re-indexing
    try:
        client.delete_collection("oarx_docs")
    except ValueError:
        pass
    collection = client.create_collection(
        name="oarx_docs",
        metadata={"hnsw:space": "cosine"},
    )

    from oarx_docs_mcp.config import GUIDES

    total = 0
    for chm_name in GUIDES:
        chm_path = settings.chm_dir / f"{chm_name}.chm"
        if not chm_path.exists():
            print(f"Skipping {chm_name}: {chm_path} not found")
            continue

        guide_dir = settings.extract_dir / chm_name
        if not guide_dir.exists():
            print(f"Extracting {chm_name}...")
            extract_chm(chm_path, guide_dir)

        print(f"Indexing {chm_name}...")
        count = index_guide(guide_dir, chm_name, collection, settings.chunk_size, settings.chunk_overlap)
        print(f"  {count} chunks indexed")
        total += count

    print(f"\nDone! Total: {total} chunks in ChromaDB at {settings.chromadb_dir}")


if __name__ == "__main__":
    run_indexer()
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_indexer.py -v`
Expected: all passed

**Step 5: Lint + type check**

Run: `uv run ruff check src/oarx_docs_mcp/indexer.py`
Run: `uv run mypy src/oarx_docs_mcp/indexer.py`
Fix any issues.

**Step 6: Commit**

```bash
git add src/oarx_docs_mcp/indexer.py tests/test_indexer.py
git commit -m "feat: add full indexing pipeline with ChromaDB storage"
```

---

### Task 7: MCP Server — list_guides Tool

**Files:**
- Create: `src/oarx_docs_mcp/server.py`
- Create: `tests/test_server.py`

**Step 1: Write the failing test**

```python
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
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_server.py::test_list_guides -v`
Expected: FAIL — `ImportError`

**Step 3: Write implementation**

```python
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
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_server.py -v`
Expected: 1 passed

**Step 5: Commit**

```bash
git add src/oarx_docs_mcp/server.py tests/test_server.py
git commit -m "feat: add MCP server with list_guides tool"
```

---

### Task 8: MCP Server — search_docs Tool

**Files:**
- Modify: `src/oarx_docs_mcp/server.py`
- Modify: `tests/test_server.py`

**Step 1: Write the failing test**

Add to `tests/test_server.py`:

```python
from unittest.mock import MagicMock, patch


async def test_search_docs_returns_results() -> None:
    mock_results = {
        "ids": [["arxref:AcDbLine:0", "arxref:AcDbCircle:0"]],
        "documents": [["AcDbLine represents a line", "AcDbCircle represents a circle"]],
        "metadatas": [[
            {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
            {"guide": "arxref", "title": "AcDbCircle Class", "source_file": "AcDbCircle.htm"},
        ]],
        "distances": [[0.1, 0.3]],
    }

    with patch("oarx_docs_mcp.server._get_collection") as mock_get:
        mock_collection = MagicMock()
        mock_collection.query.return_value = mock_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import search_docs

        result = await search_docs("line entity")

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

        result = await search_docs("getting started", guide="arxdev")

    mock_collection.query.assert_called_once()
    call_kwargs = mock_collection.query.call_args.kwargs
    assert call_kwargs["where"] == {"guide": "arxdev"}
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_server.py::test_search_docs_returns_results -v`
Expected: FAIL

**Step 3: Write implementation**

Add to `src/oarx_docs_mcp/server.py`:

```python
import chromadb

_collection: chromadb.Collection | None = None


def _get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=str(_settings.chromadb_dir))
        _collection = client.get_collection("oarx_docs")
    return _collection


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
    kwargs: dict = {
        "query_texts": [query],
        "n_results": min(limit, 50),
    }
    if guide:
        kwargs["where"] = {"guide": guide}

    raw = collection.query(**kwargs)

    results = []
    for i in range(len(raw["ids"][0])):
        results.append({
            "title": raw["metadatas"][0][i]["title"],
            "guide": raw["metadatas"][0][i]["guide"],
            "source_file": raw["metadatas"][0][i]["source_file"],
            "text": raw["documents"][0][i],
            "score": round(1 - raw["distances"][0][i], 4),
        })

    return json.dumps({"query": query, "results": results}, indent=2)
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_server.py -v`
Expected: all passed

**Step 5: Commit**

```bash
git add src/oarx_docs_mcp/server.py tests/test_server.py
git commit -m "feat: add search_docs tool with semantic search"
```

---

### Task 9: MCP Server — lookup_class Tool

**Files:**
- Modify: `src/oarx_docs_mcp/server.py`
- Modify: `tests/test_server.py`

**Step 1: Write the failing test**

Add to `tests/test_server.py`:

```python
async def test_lookup_class_exact_match() -> None:
    mock_results = {
        "ids": [["arxref:AcDbLine:0", "arxref:AcDbLine:1"]],
        "documents": [["AcDbLine class reference...", "AcDbLine methods..."]],
        "metadatas": [[
            {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
            {"guide": "arxref", "title": "AcDbLine Class", "source_file": "AcDbLine.htm"},
        ]],
    }

    with patch("oarx_docs_mcp.server._get_collection") as mock_get:
        mock_collection = MagicMock()
        mock_collection.get.return_value = mock_results
        mock_get.return_value = mock_collection

        from oarx_docs_mcp.server import lookup_class

        result = await lookup_class("AcDbLine")

    parsed = json.loads(result)
    assert parsed["class_name"] == "AcDbLine"
    assert len(parsed["chunks"]) == 2

    # Verify it used metadata filter for title
    mock_collection.get.assert_called_once()
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_server.py::test_lookup_class_exact_match -v`
Expected: FAIL

**Step 3: Write implementation**

Add to `src/oarx_docs_mcp/server.py`:

```python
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

    # Try exact title match first
    where_filter: dict = {"title": {"$contains": class_name}}
    if guide:
        where_filter = {"$and": [{"title": {"$contains": class_name}}, {"guide": guide}]}

    raw = collection.get(
        where=where_filter,
        limit=50,
    )

    if not raw["ids"]:
        # Fall back to semantic search
        return await search_docs(class_name, guide=guide, limit=10)

    chunks = []
    for i in range(len(raw["ids"])):
        chunks.append({
            "title": raw["metadatas"][i]["title"],
            "guide": raw["metadatas"][i]["guide"],
            "source_file": raw["metadatas"][i]["source_file"],
            "text": raw["documents"][i],
        })

    return json.dumps({"class_name": class_name, "chunks": chunks}, indent=2)
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_server.py -v`
Expected: all passed

**Step 5: Lint + type check all server code**

Run: `uv run ruff check src/oarx_docs_mcp/server.py`
Run: `uv run mypy src/oarx_docs_mcp/server.py`

**Step 6: Commit**

```bash
git add src/oarx_docs_mcp/server.py tests/test_server.py
git commit -m "feat: add lookup_class tool with exact match + fallback"
```

---

### Task 10: Containerfile + compose.yaml

**Files:**
- Create: `Containerfile`
- Create: `compose.yaml`

**Step 1: Create Containerfile**

```dockerfile
FROM python:3.13-trixie

# 7z for CHM extraction
RUN apt-get update \
    && apt-get install -y --no-install-recommends p7zip-full \
    && rm -rf /var/lib/apt/lists/*

# uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Install dependencies first (cache layer)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy source
COPY src/ src/

CMD ["uv", "run", "python", "-m", "oarx_docs_mcp"]
```

**Step 2: Create compose.yaml**

```yaml
services:
  indexer:
    build:
      context: .
      dockerfile: Containerfile
    command: ["uv", "run", "python", "-m", "oarx_docs_mcp.indexer"]
    volumes:
      - ./data:/app/data
      - type: bind
        source: D:\Downloads\objectarx\CDROM1\docs
        target: /docs
        read_only: true
    environment:
      - OARX_CHM_DIR=/docs
      - OARX_DATA_DIR=/app/data
    profiles:
      - indexer

  server:
    build:
      context: .
      dockerfile: Containerfile
    command: ["uv", "run", "python", "-m", "oarx_docs_mcp"]
    volumes:
      - ./data:/app/data:ro
    environment:
      - OARX_DATA_DIR=/app/data
    stdin_open: true
```

**Step 3: Build and verify**

Run: `podman-compose build`
Expected: successful build

**Step 4: Commit**

```bash
git add Containerfile compose.yaml
git commit -m "feat: add Containerfile and compose.yaml for podman"
```

---

### Task 11: Run Indexer + End-to-End Test

**Step 1: Run the indexer**

Run: `podman-compose --profile indexer run indexer`
Expected: Output showing extraction and indexing of each guide, with total chunk count.

**Step 2: Verify ChromaDB data exists**

Run: `ls -la data/chromadb/`
Expected: ChromaDB files present

**Step 3: Test the MCP server manually**

Run: `podman-compose run --rm server`
Then send a JSON-RPC request via stdin:
```json
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```
Expected: Response listing 3 tools (search_docs, lookup_class, list_guides)

**Step 4: Commit**

```bash
git add -A
git commit -m "feat: verified end-to-end indexing and MCP server"
```

---

### Task 12: Full Lint + Type Check Pass

**Step 1: Run ruff on entire project**

Run: `uv run ruff check src/ tests/`
Run: `uv run ruff format --check src/ tests/`
Fix any issues.

**Step 2: Run mypy on entire project**

Run: `uv run mypy src/`
Fix any type errors.

**Step 3: Run all tests**

Run: `uv run pytest tests/ -v`
Expected: all green

**Step 4: Final commit**

```bash
git add -A
git commit -m "chore: pass ruff lint + mypy strict checks"
```

---

### Task 13: MCP Client Configuration

**Step 1: Document Claude Code config**

Add to Claude Code settings (`.claude/settings.json` or `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "podman-compose",
      "args": ["-f", "C:\\Users\\user\\CAD-2\\mcp\\oarx-docs-mcp\\compose.yaml", "run", "--rm", "-T", "server"],
      "env": {}
    }
  }
}
```

Alternative (without podman, running directly):

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "C:\\Users\\user\\CAD-2\\mcp\\oarx-docs-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "oarx_docs_mcp"],
      "env": {
        "OARX_DATA_DIR": "C:\\Users\\user\\CAD-2\\mcp\\oarx-docs-mcp\\data"
      }
    }
  }
}
```

**Step 2: Test with Claude Code**

Verify that `search_docs("AcDbLine")` returns relevant results.
