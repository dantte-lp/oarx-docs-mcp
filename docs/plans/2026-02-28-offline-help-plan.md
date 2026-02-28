# Offline Help Integration + Reindexing — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add AutoCAD 2026 Offline Help as a documentation source and reindex the entire ChromaDB collection with BGE-M3 embeddings + BM25 sparse index.

**Architecture:** Parse `.htm.js` wrapped topic files from Autodesk offline help, add as new guide source alongside existing CHM and web guides. Refactor HTML parsing into shared `parse_html_content()`. Reindex everything in one `run_indexer()` pass.

**Tech Stack:** Python 3.13, BeautifulSoup/lxml, ChromaDB, BGE-M3, BM25Okapi, pytest

**Design doc:** `docs/plans/2026-02-28-offline-help-design.md`

**Project:** `C:\Users\user\projects\oarx-docs-mcp`

**Run commands from:** `C:\Users\user\projects\oarx-docs-mcp`

**Test command:** `uv run pytest tests/ -v`

**Lint command:** `uv run ruff check src/ tests/ --fix && uv run ruff format src/ tests/`

---

### Task 1: Update config.py with offline help settings

**Files:**
- Modify: `src/oarx_docs_mcp/config.py`
- Modify: `tests/test_config.py`

**Step 1: Add offline help constants to config.py**

Add after line 8 (after `from pathlib import Path`), a new default path constant.
Then add after `ACD_GUIDES` (line 97) the new offline help config and update `ALL_GUIDES`:

```python
# Add after ACD_GUIDES dict:

OFFLINE_HELP_DIR = Path(
    os.environ.get(
        "OARX_OFFLINE_HELP_DIR",
        "C:/Program Files/Autodesk/Offline Help for AutoCAD 2026 - English/Help",
    )
)

OFFLINE_WRAPPED_DIR = "wrapped-filesACD"

OFFLINE_CHM_GUIDES: dict[str, str] = {
    "AdRefMan": "AutoCAD Reference Manual",
    "acetutil": "ACETUTIL Express Tools Reference",
    "ole_err": "OLE Error Reference",
}

# Replace ALL_GUIDES:
ALL_GUIDES: dict[str, str] = {
    **GUIDES,
    **WEB_GUIDES,
    **ACD_GUIDES,
    "ACD-Offline": "AutoCAD 2026 Offline Help",
    **{f"offline-{k}": v for k, v in OFFLINE_CHM_GUIDES.items()},
}
```

**Step 2: Add test for new config constants**

Add to `tests/test_config.py`:

```python
from oarx_docs_mcp.config import ALL_GUIDES, OFFLINE_CHM_GUIDES, OFFLINE_HELP_DIR


def test_offline_help_dir_default() -> None:
    assert "Offline Help" in str(OFFLINE_HELP_DIR)


def test_offline_chm_guides_defined() -> None:
    assert "AdRefMan" in OFFLINE_CHM_GUIDES
    assert "acetutil" in OFFLINE_CHM_GUIDES
    assert "ole_err" in OFFLINE_CHM_GUIDES


def test_all_guides_includes_offline() -> None:
    assert "ACD-Offline" in ALL_GUIDES
    assert "offline-AdRefMan" in ALL_GUIDES
```

**Step 3: Run tests**

Run: `uv run pytest tests/test_config.py -v`
Expected: All pass.

**Step 4: Run lints**

Run: `uv run ruff check src/oarx_docs_mcp/config.py tests/test_config.py --fix && uv run ruff format src/oarx_docs_mcp/config.py tests/test_config.py`

**Step 5: Commit**

```bash
git add src/oarx_docs_mcp/config.py tests/test_config.py
git commit -m "feat: add offline help config constants

OFFLINE_HELP_DIR, OFFLINE_WRAPPED_DIR, OFFLINE_CHM_GUIDES.
ALL_GUIDES now includes ACD-Offline and offline CHM guides."
```

---

### Task 2: Refactor parse_html_file into parse_html_content + add parse_wrapped_js

**Files:**
- Modify: `src/oarx_docs_mcp/indexer.py`
- Modify: `tests/test_indexer.py`

**Step 1: Write failing tests for new parse functions**

Add to `tests/test_indexer.py`:

```python
from oarx_docs_mcp.indexer import parse_html_content, parse_wrapped_js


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
    # Simulate Autodesk wrapped format
    html_content = (
        '<html><head><title>CIRCLE Command</title>'
        '<meta name="topic-type" content="reference">'
        '<meta name="book" content="GeneralUser">'
        '</head><body><h1>CIRCLE</h1>'
        '<p>Creates a circle. You can specify the center and radius.</p>'
        '</body></html>'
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
    html = '<html><head><title>ARC</title></head><body><p>Creates an arc. Specify three points on the arc circumference.</p></body></html>'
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
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_indexer.py::test_parse_html_content_extracts_text tests/test_indexer.py::test_parse_wrapped_js -v`
Expected: FAIL — `parse_html_content` and `parse_wrapped_js` not found.

**Step 3: Implement parse_html_content and parse_wrapped_js**

Modify `src/oarx_docs_mcp/indexer.py`:

1. Add `import re` at top (after existing imports).

2. Replace existing `parse_html_file` function (lines 57-78) with:

```python
def parse_html_content(html: str, source: str) -> dict[str, Any] | None:
    """Parse an HTML string and extract title, text, and metadata."""
    soup = BeautifulSoup(html, "lxml")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    for tag in soup(["script", "style", "nav"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)
    if len(text) < 50:
        return None

    metas: dict[str, str] = {}
    for m in soup.find_all("meta"):
        name = m.get("name", "")
        if name:
            metas[name] = m.get("content", "")

    return {
        "title": title,
        "text": text,
        "path": source,
        "topic_type": metas.get("topic-type", ""),
        "book": metas.get("book", ""),
    }


def parse_html_file(path: Path) -> dict[str, Any] | None:
    """Parse an HTML file and extract title, text content, and metadata."""
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return parse_html_content(content, str(path))


def parse_wrapped_js(path: Path) -> dict[str, Any] | None:
    """Parse a .htm.js wrapped topic file from Autodesk offline help.

    Format: var topic = "...escaped HTML...";
    Optionally followed by a // SIG // signature block.
    """
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    # Strip signature block
    sig_idx = content.find("// SIG //")
    if sig_idx != -1:
        content = content[:sig_idx]

    # Extract HTML from JS wrapper
    match = re.match(r'^var\s+topic\s*=\s*"(.*)";\s*$', content.strip(), re.DOTALL)
    if not match:
        return None

    html = match.group(1)
    html = html.replace('\\"', '"').replace("\\'", "'")
    html = html.replace("\\r\\n", "\n").replace("\\n", "\n")
    html = html.replace("\\t", "\t").replace("\\\\", "\\")

    return parse_html_content(html, str(path))
```

**Step 4: Update import in indexer.py**

Add `import re` to the imports at the top of `indexer.py`.

**Step 5: Run tests**

Run: `uv run pytest tests/test_indexer.py -v`
Expected: All pass (old tests still work, new tests pass).

**Step 6: Run lints**

Run: `uv run ruff check src/oarx_docs_mcp/indexer.py tests/test_indexer.py --fix && uv run ruff format src/oarx_docs_mcp/indexer.py tests/test_indexer.py`

**Step 7: Commit**

```bash
git add src/oarx_docs_mcp/indexer.py tests/test_indexer.py
git commit -m "feat: add parse_html_content and parse_wrapped_js for offline help

Refactored parse_html_file to delegate to parse_html_content.
parse_wrapped_js extracts HTML from Autodesk .htm.js wrapper format.
Both extract topic_type and book metadata from HTML meta tags."
```

---

### Task 3: Add index_offline_help function and update run_indexer

**Files:**
- Modify: `src/oarx_docs_mcp/indexer.py`
- Modify: `tests/test_indexer.py`

**Step 1: Write failing test for index_offline_help**

Add to `tests/test_indexer.py`:

```python
from oarx_docs_mcp.indexer import index_offline_help


def test_index_offline_help(tmp_path: Path) -> None:
    """index_offline_help should parse .htm.js files and store chunks."""
    wrapped_dir = tmp_path / "wrapped-filesACD"
    wrapped_dir.mkdir()

    html = (
        '<html><head><title>MOVE Command</title>'
        '<meta name="topic-type" content="reference">'
        '<meta name="book" content="GeneralUser">'
        '</head><body><h1>MOVE</h1>'
        '<p>Moves objects a specified distance in a specified direction.</p>'
        '</body></html>'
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
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_indexer.py::test_index_offline_help -v`
Expected: FAIL — `index_offline_help` not found.

**Step 3: Implement index_offline_help**

Add to `src/oarx_docs_mcp/indexer.py` after `index_guide()`:

```python
def index_offline_help(
    offline_dir: Path,
    wrapped_subdir: str,
    collection: chromadb.Collection,
    chunk_size: int = 800,
    chunk_overlap: int = 200,
) -> int:
    """Index AutoCAD 2026 Offline Help wrapped .htm.js files.

    Returns the number of chunks indexed.
    """
    wrapped_dir = offline_dir / wrapped_subdir
    if not wrapped_dir.exists():
        print(f"Skipping offline help: {wrapped_dir} not found")
        return 0

    js_files = sorted(wrapped_dir.glob("*.htm.js"))
    total_chunks = 0
    batch_ids: list[str] = []
    batch_docs: list[str] = []
    batch_meta: list[Metadata] = []

    for js_file in js_files:
        parsed = parse_wrapped_js(js_file)
        if parsed is None:
            continue

        chunks = chunk_text(parsed["text"], chunk_size=chunk_size, overlap=chunk_overlap)

        for i, chunk in enumerate(chunks):
            doc_id = f"ACD-Offline:{js_file.stem}:{i}"
            batch_ids.append(doc_id)
            batch_docs.append(chunk)
            batch_meta.append(
                {
                    "guide": "ACD-Offline",
                    "title": parsed["title"],
                    "source_file": js_file.name,
                    "topic_type": parsed.get("topic_type", ""),
                    "book": parsed.get("book", ""),
                }
            )
            total_chunks += 1

            if len(batch_ids) >= 500:
                collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)
                batch_ids, batch_docs, batch_meta = [], [], []

    if batch_ids:
        collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)

    return total_chunks
```

**Step 4: Update run_indexer to include offline help**

Update the import at the top of `indexer.py`:

```python
from oarx_docs_mcp.config import (
    ACD_GUIDES,
    GUIDES,
    OFFLINE_CHM_GUIDES,
    OFFLINE_HELP_DIR,
    OFFLINE_WRAPPED_DIR,
    WEB_GUIDES,
    Settings,
)
```

Add after the ACD guides loop in `run_indexer()` (after line 251 `total += count`):

```python
    # Index AutoCAD 2026 Offline Help (wrapped JS files)
    if OFFLINE_HELP_DIR.exists():
        print(f"Indexing AutoCAD 2026 Offline Help from {OFFLINE_HELP_DIR}...")
        count = index_offline_help(
            OFFLINE_HELP_DIR, OFFLINE_WRAPPED_DIR, collection, settings.chunk_size, settings.chunk_overlap
        )
        print(f"  {count} chunks indexed")
        total += count

        # Index CHM files from offline help
        for chm_name in OFFLINE_CHM_GUIDES:
            chm_path = OFFLINE_HELP_DIR / f"{chm_name}.chm"
            if not chm_path.exists():
                print(f"Skipping offline CHM {chm_name}: not found")
                continue
            guide_dir = settings.extract_dir / f"offline-{chm_name}"
            if not guide_dir.exists():
                print(f"Extracting offline CHM {chm_name}...")
                extract_chm(chm_path, guide_dir, settings.seven_zip_path)
            print(f"Indexing offline-{chm_name}...")
            count = index_guide(guide_dir, f"offline-{chm_name}", collection, settings.chunk_size, settings.chunk_overlap)
            print(f"  {count} chunks indexed")
            total += count
    else:
        print(f"Skipping offline help: {OFFLINE_HELP_DIR} not found")
```

**Step 5: Run all tests**

Run: `uv run pytest tests/ -v`
Expected: All pass.

**Step 6: Run lints**

Run: `uv run ruff check src/ tests/ --fix && uv run ruff format src/ tests/`

**Step 7: Commit**

```bash
git add src/oarx_docs_mcp/indexer.py tests/test_indexer.py
git commit -m "feat: add index_offline_help and wire into run_indexer

Indexes wrapped-filesACD (.htm.js) as ACD-Offline guide.
Also indexes offline CHM files (AdRefMan, acetutil, ole_err)."
```

---

### Task 4: Update index_guide metadata to include topic_type and book

**Files:**
- Modify: `src/oarx_docs_mcp/indexer.py`
- Modify: `tests/test_indexer.py`

**Step 1: Update index_guide metadata**

In `index_guide()` function, update the `batch_meta.append()` call (around line 136):

```python
            batch_meta.append(
                {
                    "guide": guide_name,
                    "title": parsed["title"],
                    "source_file": htm_file.name,
                    "topic_type": parsed.get("topic_type", ""),
                    "book": parsed.get("book", ""),
                }
            )
```

**Step 2: Update test_index_guide_stores_chunks**

Verify the existing test still passes. The metadata now includes extra fields
but the assertion only checks for `guide`, so it remains valid.

**Step 3: Run tests**

Run: `uv run pytest tests/test_indexer.py -v`
Expected: All pass.

**Step 4: Commit**

```bash
git add src/oarx_docs_mcp/indexer.py
git commit -m "feat: add topic_type and book metadata to indexed chunks"
```

---

### Task 5: Run full reindexing with BGE-M3 + BM25

**Files:**
- No code changes — this is an operational task.

**Prerequisites:** Tasks 1-4 committed. GPU or patience (CPU takes hours).

**Step 1: Verify current state**

Run: `cd C:/Users/user/projects/oarx-docs-mcp && uv run python -c "from oarx_docs_mcp.config import OFFLINE_HELP_DIR; print(f'Offline help exists: {OFFLINE_HELP_DIR.exists()}'); print(OFFLINE_HELP_DIR)"`
Expected: `Offline help exists: True`

**Step 2: Run full reindexing**

Run: `cd C:/Users/user/projects/oarx-docs-mcp && uv run python -m oarx_docs_mcp.indexer`

This will:
1. Delete and recreate ChromaDB collection with BGE-M3 (1024-dim)
2. Index CHM guides (arxref, arxmgd, etc.)
3. Index web-scraped guides (OARX + ACD)
4. Index offline help (wrapped-filesACD + offline CHMs)
5. Build BM25 index

Expected output:
```
Indexing arxref...
  ~50K chunks indexed
...
Indexing AutoCAD 2026 Offline Help from C:/Program Files/...
  ~15K chunks indexed
...
Done! Total: ~110K chunks in ChromaDB
Building BM25 index...
  BM25 index saved: ~110K documents
```

**Step 3: Verify ChromaDB**

Run: `cd C:/Users/user/projects/oarx-docs-mcp && uv run python -c "
import chromadb
from oarx_docs_mcp.config import Settings
s = Settings()
s.data_dir = __import__('pathlib').Path('C:/Users/user/projects/oarx-docs-mcp/data')
client = chromadb.PersistentClient(path=str(s.chromadb_dir))
col = client.get_collection('oarx_docs')
print(f'Total chunks: {col.count()}')
"`

Expected: >100K chunks.

**Step 4: Verify BM25 index**

Run: `cd C:/Users/user/projects/oarx-docs-mcp && uv run python -c "
import pickle
from pathlib import Path
bm25_path = Path('C:/Users/user/projects/oarx-docs-mcp/data/bm25_index.pkl')
print(f'BM25 exists: {bm25_path.exists()}, size: {bm25_path.stat().st_size / 1024 / 1024:.1f} MB')
with bm25_path.open('rb') as f:
    data = pickle.load(f)
print(f'Documents in BM25: {len(data[\"doc_ids\"])}')
"`

Expected: BM25 exists, documents count matches ChromaDB.

**Step 5: Smoke test search**

Run: `cd C:/Users/user/projects/oarx-docs-mcp && uv run python -c "
import json
import asyncio
from oarx_docs_mcp.server import search_docs
result = asyncio.run(search_docs('How to create a layer in AutoCAD', limit=3, search_mode='hybrid', rerank=False))
data = json.loads(result)
print(f'Results: {len(data[\"results\"])}')
for r in data['results']:
    print(f'  [{r[\"guide\"]}] {r[\"title\"][:60]} (score: {r[\"score\"]})')
"`

Expected: Returns results from multiple guides including ACD-Offline.

---

## Execution Notes

- Task 5 (reindexing) takes significant time — 30-60 min on GPU, hours on CPU.
  Run it in background after code changes are committed.
- If BGE-M3 model isn't downloaded yet, first run downloads ~2GB.
- BM25 index file will be ~50-100MB for 110K documents.
- After reindexing, restart the MCP server to pick up new ChromaDB data.
