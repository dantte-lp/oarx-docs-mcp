# AutoCAD 2026 Offline Help Integration + Reindexing

**Date:** 2026-02-28

**Goal:** Add AutoCAD 2026 Offline Help as a new documentation source in oarx-docs-mcp,
then reindex the entire collection with BGE-M3 embeddings and BM25 sparse index.

**Scope:** oarx-docs-mcp (`C:\Users\user\projects\oarx-docs-mcp`)

---

## Problem

1. AutoCAD 2026 Offline Help is installed at
   `C:\Program Files\Autodesk\Offline Help for AutoCAD 2026 - English\Help\`
   with ~10,401 content files — but it's not indexed.

2. The ChromaDB collection still contains old 384-dim embeddings from
   `all-MiniLM-L6-v2`. Code was updated to BGE-M3 (1024-dim) but the indexer
   was never re-run. Hybrid search (BM25+dense+RRF) requires a BM25 pickle
   that doesn't exist yet.

## Offline Help File Structure

```
Offline Help for AutoCAD 2026 - English/Help/
├── filesACD/           # 10,401 .htm — redirect stubs (empty <body>)
├── wrapped-filesACD/   # 10,401 .htm.js — REAL content as JS variable
├── contexthelp/        #  5,536 .htm — redirect stubs
├── wrapped-files/      #      4 .htm.js — index pages only
├── AdRefMan.chm        # AutoCAD Reference Manual
├── acetutil.chm        # ACETUTIL Reference
├── adrefmanctxt.chm    # Context help for RefMan
├── ole_err.chm         # OLE Error Reference
├── webbrw.chm          # Web Browser Reference
└── images/, scripts/, style/, fonts/
```

### `.htm.js` Format

Content is wrapped in a JavaScript variable:

```javascript
var topic = "<!DOCTYPE html>\r\n<html>...<body>...REAL CONTENT...</body></html>";
// SIG // Begin signature block
// SIG // ...
```

Parsing requires:
1. Strip `var topic = "` prefix and `";` suffix
2. Unescape `\"`, `\'`, `\r\n`, `\n`
3. Parse resulting HTML with BeautifulSoup (same as existing `parse_html_file`)

### Metadata in HTML

Each file contains rich `<meta>` tags:

```html
<meta name="product" content="ACD">
<meta name="book" content="GeneralUser">
<meta name="topic-type" content="reference|concept|task">
<meta name="audience" content="programmer|user">
<meta name="topic-subtype" content="activex,property">
<meta name="contextid" content="IDH_CSP_BADOBJECTID">
```

Useful for filtering and categorization. Store `topic-type` and `book` in
ChromaDB metadata.

### Deduplication

Web-scraped ACD_GUIDES (~500 files) partially overlap with offline help
(10,401 files). Deduplicate by GUID in filename — if a GUID was already
indexed from a web guide, skip it during offline indexing.

**Decision:** Index offline help AFTER web guides. Use `collection.get(ids=[doc_id])`
check or maintain a set of indexed IDs during `run_indexer()`.

Simpler approach: since `run_indexer()` recreates the collection from scratch,
just index offline help first (it has more content), then let web guides add
any remaining files. ChromaDB `add()` with duplicate IDs raises an error, so
use `collection.upsert()` or skip duplicates.

**Chosen approach:** Index all offline help files. For web guides that have
corresponding offline content, skip them (offline is more complete). Track
which guides are "covered" by offline help.

### ObjectARX CAB Files

Skipped — `arxref` and `arxmgd` CHM guides already contain the same content.

### CHM Files in Offline Help

5 CHM files provide additional references:
- `AdRefMan.chm` — AutoCAD Reference Manual (commands, system variables)
- `acetutil.chm` — ACETUTIL (AutoCAD Express Tools Utility) reference
- `adrefmanctxt.chm` — Context-sensitive help for Reference Manual
- `ole_err.chm` — OLE error codes
- `webbrw.chm` — Web browser component help

These can be extracted with existing `extract_chm()` and indexed as separate
guides.

---

## Design

### 1. New Config: `OFFLINE_GUIDES`

Add to `config.py`:

```python
OFFLINE_HELP_DIR = Path(os.environ.get(
    "OARX_OFFLINE_HELP_DIR",
    "C:/Program Files/Autodesk/Offline Help for AutoCAD 2026 - English/Help",
))

OFFLINE_WRAPPED_DIR = "wrapped-filesACD"

OFFLINE_CHM_GUIDES: dict[str, str] = {
    "AdRefMan": "AutoCAD Reference Manual",
    "acetutil": "ACETUTIL Express Tools Reference",
    "ole_err": "OLE Error Reference",
}
```

Skip `adrefmanctxt.chm` (context stubs) and `webbrw.chm` (browser component).

Update `ALL_GUIDES` to include offline guide name:

```python
ALL_GUIDES = {**GUIDES, **WEB_GUIDES, **ACD_GUIDES, "ACD-Offline": "AutoCAD 2026 Offline Help", **OFFLINE_CHM_GUIDES}
```

### 2. New Parser: `parse_wrapped_js()`

Add to `indexer.py`:

```python
import re

def parse_wrapped_js(path: Path) -> dict[str, Any] | None:
    """Parse a .htm.js wrapped topic file.

    Format: var topic = "...HTML content...";
    followed by optional signature block.
    """
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    # Extract HTML from JS wrapper
    match = re.match(r'^var topic = "(.*?)";?\s*$', content, re.DOTALL)
    if not match:
        return None

    html = match.group(1)
    # Unescape JS string
    html = html.replace('\\"', '"').replace("\\'", "'")
    html = html.replace("\\r\\n", "\n").replace("\\n", "\n")
    html = html.replace("\\t", "\t").replace("\\\\", "\\")

    return parse_html_content(html, str(path))
```

Refactor existing `parse_html_file()` to split out `parse_html_content()`:

```python
def parse_html_content(html: str, source: str) -> dict[str, Any] | None:
    """Parse HTML string and extract title, text, and metadata."""
    soup = BeautifulSoup(html, "lxml")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    for tag in soup(["script", "style", "nav"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)
    if len(text) < 50:
        return None

    # Extract metadata
    metas = {m.get("name", ""): m.get("content", "") for m in soup.find_all("meta") if m.get("name")}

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
```

### 3. Update `index_guide()` Metadata

Extend metadata to include `topic_type` and `book` when available:

```python
batch_meta.append({
    "guide": guide_name,
    "title": parsed["title"],
    "source_file": Path(parsed["path"]).name,
    "topic_type": parsed.get("topic_type", ""),
    "book": parsed.get("book", ""),
})
```

### 4. New Indexer Function: `index_offline_help()`

```python
def index_offline_help(
    offline_dir: Path,
    collection: chromadb.Collection,
    chunk_size: int = 800,
    chunk_overlap: int = 200,
) -> int:
    """Index AutoCAD 2026 Offline Help wrapped-filesACD."""
    wrapped_dir = offline_dir / OFFLINE_WRAPPED_DIR
    if not wrapped_dir.exists():
        print(f"Skipping offline help: {wrapped_dir} not found")
        return 0

    js_files = sorted(wrapped_dir.glob("*.htm.js"))
    total = 0
    batch_ids, batch_docs, batch_meta = [], [], []

    for js_file in js_files:
        parsed = parse_wrapped_js(js_file)
        if parsed is None:
            continue

        chunks = chunk_text(parsed["text"], chunk_size, chunk_overlap)
        for i, chunk in enumerate(chunks):
            doc_id = f"ACD-Offline:{js_file.stem}:{i}"
            batch_ids.append(doc_id)
            batch_docs.append(chunk)
            batch_meta.append({
                "guide": "ACD-Offline",
                "title": parsed["title"],
                "source_file": js_file.name,
                "topic_type": parsed.get("topic_type", ""),
                "book": parsed.get("book", ""),
            })
            total += 1

            if len(batch_ids) >= 500:
                collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)
                batch_ids, batch_docs, batch_meta = [], [], []

    if batch_ids:
        collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)

    return total
```

### 5. Update `run_indexer()`

Add offline help indexing after existing guides:

```python
# After CHM, WEB, and ACD guide indexing...

# Index AutoCAD 2026 Offline Help (wrapped JS files)
from oarx_docs_mcp.config import OFFLINE_HELP_DIR, OFFLINE_CHM_GUIDES

if OFFLINE_HELP_DIR.exists():
    print(f"Indexing AutoCAD 2026 Offline Help from {OFFLINE_HELP_DIR}...")
    count = index_offline_help(OFFLINE_HELP_DIR, collection, settings.chunk_size, settings.chunk_overlap)
    print(f"  {count} chunks indexed")
    total += count

    # Index CHM files from offline help
    for chm_name, desc in OFFLINE_CHM_GUIDES.items():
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

### 6. Reindexing Plan

The `run_indexer()` already deletes and recreates the collection on each run.
Running it will:

1. Create fresh ChromaDB collection with BGE-M3 (1024-dim)
2. Index CHM guides (arxref, arxmgd, etc.) — ~50K chunks
3. Index web-scraped guides (OARX + ACD) — ~40K chunks
4. Index offline help wrapped JS files — ~15-20K new chunks
5. Index offline CHM files — ~5K chunks
6. Build BM25 index from all documents

**Expected total: ~110-120K chunks** (up from 89K).

### 7. Estimated Timing

- BGE-M3 embedding is ~5-10x slower than MiniLM-L6-v2
- ~110K chunks × ~800 chars = ~88M chars
- On GPU: ~30-60 min; on CPU: several hours
- ChromaDB write: ~5 min
- BM25 build: ~1 min

---

## Files Affected

| File | Change |
|------|--------|
| `src/oarx_docs_mcp/config.py` | Add `OFFLINE_HELP_DIR`, `OFFLINE_WRAPPED_DIR`, `OFFLINE_CHM_GUIDES`, update `ALL_GUIDES` |
| `src/oarx_docs_mcp/indexer.py` | Add `parse_wrapped_js()`, refactor `parse_html_content()`, add `index_offline_help()`, update `run_indexer()` |
| `tests/test_indexer.py` | Add tests for `parse_wrapped_js()`, `parse_html_content()`, `index_offline_help()` |

No changes to `server.py` or `retriever.py` — they work with any guide in ChromaDB.

---

## Risk: Web Guide Overlap

Some web ACD guides may duplicate offline content. Since both use different
`doc_id` prefixes (`AutoCAD-Core:GUID:0` vs `ACD-Offline:GUID:0`), they
won't collide in ChromaDB. The RRF fusion + reranking will naturally
deduplicate at retrieval time (same text = same relevance = collapsed in
results). This is acceptable — minor storage overhead, no retrieval degradation.
