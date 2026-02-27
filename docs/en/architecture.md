# Architecture

This document describes the internal architecture of **oarx-docs-mcp**, an MCP server
that provides semantic search over the complete Autodesk ObjectARX 2026 documentation set.

---

## System Overview

```
 CHM files (ObjectARX SDK)          Autodesk CloudHelp (HTTPS)
 ┌──────────────────────┐           ┌──────────────────────┐
 │  arxref.chm  16 MB   │           │  toctree.json (TOC)  │
 │  arxmgd.chm  10 MB   │           │  14 web guide sets   │
 │  arxdev.chm    2 MB   │           │  ~2 900 HTML pages   │
 │  + 5 more CHM files   │           └──────────┬───────────┘
 └──────────┬───────────┘                       │
            │ 7z extract                        │ httpx GET
            ▼                                   ▼
 ┌──────────────────────────────────────────────────────────┐
 │                       Indexer                            │
 │  HTML files ──► BeautifulSoup parse ──► text chunks      │
 │                       │                                  │
 │          sentence-transformers (all-MiniLM-L6-v2)        │
 │                       │                                  │
 │                  384-dim vectors                         │
 └───────────────────────┬──────────────────────────────────┘
                         │ upsert
                         ▼
              ┌─────────────────────┐
              │      ChromaDB       │
              │  cosine / HNSW      │
              │  89 715 chunks      │
              │  persistent storage │
              └──────────┬──────────┘
                         │ query
                         ▼
              ┌─────────────────────┐
              │     MCP Server      │
              │  stdio transport    │
              │  3 tools exposed    │
              └──────────┬──────────┘
                         │ MCP (JSON-RPC over stdio)
                         ▼
              ┌─────────────────────┐
              │  Claude Code /      │
              │  Claude Desktop     │
              └─────────────────────┘
```

---

## Module Descriptions

The source code lives in `src/oarx_docs_mcp/` and consists of four modules plus two
entry-point files.

### `config.py` -- Settings and Guide Registry

| Responsibility | Details |
|---|---|
| Central configuration | `Settings` dataclass with all tuneable parameters |
| Environment variable mapping | Every field reads from an `OARX_*` env var at construction time |
| Guide registries | `GUIDES` (8 CHM guides), `WEB_GUIDES` (14 web guides), `ALL_GUIDES` (combined) |
| Derived paths | `chromadb_dir` and `extract_dir` computed from `data_dir` |
| 7-Zip discovery | Auto-detects `7z` on PATH, then falls back to the standard Windows install path |

### `indexer.py` -- CHM/Web HTML to ChromaDB Pipeline

| Responsibility | Details |
|---|---|
| CHM extraction | Shells out to `7z x` to decompress `.chm` files into raw HTML |
| HTML parsing | Uses BeautifulSoup with the `lxml` parser; strips `<script>`, `<style>`, `<nav>` tags |
| Text chunking | Character-based sliding window with configurable size and overlap |
| Embedding + storage | Instantiates a `SentenceTransformerEmbeddingFunction`, creates a ChromaDB collection with cosine distance, and batch-inserts chunks (500 per batch) |
| Orchestration | `run_indexer()` iterates over CHM guides and web guides, skipping missing sources |

### `scraper.py` -- Autodesk CloudHelp Downloader

| Responsibility | Details |
|---|---|
| TOC fetching | Downloads `toctree.json` from Autodesk help servers |
| URL extraction | Recursively walks the TOC tree, grouping page URLs by web guide section name |
| File download | Sequential HTTP GET with `httpx.Client`; skips files that already exist on disk |
| Orchestration | `run_scraper()` fetches the TOC, then downloads each of the 14 web guide sections |

### `server.py` -- MCP Server

| Responsibility | Details |
|---|---|
| MCP framework | Built on `FastMCP` from the `mcp` library |
| Lazy collection | `_get_collection()` opens ChromaDB and loads the embedding function on first call |
| `list_guides` tool | Returns all 22 guides with names and descriptions |
| `search_docs` tool | Semantic vector search; optional guide filter; returns ranked results with relevance scores |
| `lookup_class` tool | Metadata title-match (`$contains`); falls back to `search_docs` when no exact match is found |

### `__main__.py` -- Entry Point

Imports the `mcp` server instance and calls `mcp.run()`, enabling execution via:

```bash
python -m oarx_docs_mcp
```

### `__init__.py` -- Package Marker

Contains the package docstring. No exports.

---

## Data Flow

The system has two independent data-ingestion paths that converge at the indexer.

```mermaid
flowchart LR
    subgraph Sources
        CHM["CHM files<br/>(ObjectARX SDK)"]
        WEB["Autodesk CloudHelp<br/>(HTTPS scraping)"]
    end

    subgraph Ingestion
        EXT["7z extract"]
        DL["httpx download"]
        HTML["Raw HTML files"]
        PARSE["BeautifulSoup<br/>lxml parser"]
        CHUNK["Text chunking<br/>800 chars / 200 overlap"]
        EMBED["all-MiniLM-L6-v2<br/>384-dim embeddings"]
    end

    subgraph Storage
        CHROMA["ChromaDB<br/>cosine similarity<br/>HNSW index"]
    end

    subgraph Serving
        MCP["MCP Server<br/>stdio transport"]
        CLIENT["Claude Code /<br/>Claude Desktop"]
    end

    CHM --> EXT --> HTML
    WEB --> DL --> HTML
    HTML --> PARSE --> CHUNK --> EMBED --> CHROMA
    CHROMA --> MCP --> CLIENT
```

### Source 1: CHM Files (ObjectARX SDK)

The ObjectARX 2026 SDK ships eight `.chm` (Compiled HTML Help) files. These are
extracted with `7z x` into directories of raw `.htm` files.

| CHM File | Guide Key | Content |
|---|---|---|
| `arxref.chm` | `arxref` | ObjectARX C++ Reference |
| `arxmgd.chm` | `arxmgd` | Managed .NET Reference |
| `arxdev.chm` | `arxdev` | ObjectARX Developer's Guide |
| `arxmgd_dev.chm` | `arxmgd_dev` | Managed .NET Developer's Guide |
| `arxiop.chm` | `arxiop` | Interoperability Guide |
| `arxmgr.chm` | `arxmgr` | Migration Guide |
| `arxdoc.chm` | `arxdoc` | Documentation Index |
| `readarx.chm` | `readarx` | Readme |

### Source 2: Autodesk CloudHelp (Web)

The scraper downloads the table-of-contents JSON from Autodesk's help CDN, extracts
page URLs grouped by guide section, and downloads each HTML page. This covers 14
additional guide sets:

| Guide Key | Content |
|---|---|
| `AutoCAD-Customization` | Customization Guide |
| `AutoCAD-DXF` | DXF Reference |
| `AutoCAD-AutoLISP` | AutoLISP Developer's Guide |
| `AutoCAD-AutoLISP-Reference` | AutoLISP Functions Reference |
| `AutoCAD-AutoLISP-Tutorials` | AutoLISP Tutorials |
| `AutoCAD-ActiveX` | ActiveX Developer's Guide |
| `AutoCAD-ActiveX-Reference` | ActiveX/VBA Reference |
| `AutoCAD-ActiveX-SSO` | ActiveX/VBA Shared Reference |
| `AutoCAD-ActiveX-ATO` | ActiveX Automation Objects |
| `AutoCAD-ActiveX-CAO` | ActiveX Common Automation Objects |
| `AutoCAD-ActiveX-CSP` | CAD Standards Plug-ins Guide |
| `AutoCAD-JavaScript` | JavaScript Developer's Guide |
| `AutoCAD-JavaScript-Reference` | JavaScript API Reference |
| `AutoCAD-Core-Console` | AutoCAD Core Console |

### Processing Pipeline

Both data sources converge on the same processing pipeline:

1. **HTML Parsing** -- BeautifulSoup with the `lxml` parser strips `<script>`,
   `<style>`, and `<nav>` elements, then extracts the visible text content with
   newline-separated output. Files with fewer than 50 characters of text are discarded.

2. **Text Chunking** -- A character-based sliding window splits long documents into
   chunks of up to 800 characters with 200-character overlap. The chunker respects word
   boundaries by seeking the last space character within the window.

3. **Embedding** -- Each chunk is passed through the `all-MiniLM-L6-v2` sentence
   transformer to produce a 384-dimensional dense vector.

4. **Storage** -- Chunks are batch-inserted (500 per batch) into a single ChromaDB
   collection named `oarx_docs` with metadata fields `guide`, `title`, and
   `source_file`.

---

## Vector Database

| Property | Value |
|---|---|
| Engine | ChromaDB (embedded, persistent mode) |
| Client class | `chromadb.PersistentClient` |
| Collection name | `oarx_docs` |
| Distance metric | Cosine similarity (`hnsw:space = "cosine"`) |
| Index algorithm | HNSW (Hierarchical Navigable Small World) |
| Total chunks | ~89,715 |
| Storage location | `{data_dir}/chromadb/` |
| Persistence | Automatic; data survives process restarts |

ChromaDB is used in embedded mode -- no separate server process is required. The
`PersistentClient` writes its SQLite database and HNSW index files directly to the
configured `chromadb_dir`.

The collection is **recreated** on each indexing run (the old collection is deleted
first), ensuring a clean state.

### Query Mechanics

When `search_docs` receives a query:

1. The query string is embedded using the same `all-MiniLM-L6-v2` model.
2. ChromaDB performs an approximate nearest-neighbour search on the HNSW index.
3. Results are ranked by cosine distance; the server converts distance to a similarity
   score via `score = 1 - distance`.
4. An optional `where` filter narrows results to a specific guide.

When `lookup_class` receives a class name:

1. A metadata filter (`title $contains class_name`) is applied first.
2. If metadata matching finds results, they are returned directly (no vector search).
3. If no metadata match is found, the system falls back to `search_docs` for a semantic
   search.

---

## Embedding Model

| Property | Value |
|---|---|
| Model | `all-MiniLM-L6-v2` |
| Framework | sentence-transformers (via ChromaDB wrapper) |
| Dimension | 384 |
| Max sequence length | 256 tokens |
| Approximate query latency | ~6.9 ms on CPU |
| Model size | ~80 MB |
| Download | Automatic on first use (from Hugging Face Hub) |

The model is loaded once via `SentenceTransformerEmbeddingFunction` and shared between
the indexer and the server. It runs entirely on CPU with no GPU requirement, making it
suitable for container and CI environments.

> **Note:** The model name is configurable via the `OARX_EMBEDDING_MODEL` environment
> variable. If you change the model, you must re-index the entire collection, because
> the stored vectors will no longer be compatible with the new query embeddings.

---

## MCP Transport

| Property | Value |
|---|---|
| Protocol | Model Context Protocol (MCP) |
| Transport | stdio (JSON-RPC over stdin/stdout) |
| Framework | `FastMCP` from the `mcp` Python library |
| Server name | `oarx-docs` |

The server exposes three tools:

| Tool | Parameters | Description |
|---|---|---|
| `list_guides` | *(none)* | Returns all 22 guides with names and descriptions |
| `search_docs` | `query`, `guide?`, `limit?` | Semantic search; returns ranked results with relevance scores |
| `lookup_class` | `class_name`, `guide?` | Title-match lookup with semantic fallback |

The stdio transport means the server process is started and managed by the MCP client
(Claude Code or Claude Desktop). Communication happens over the process's standard
input and output streams.

---

## Documentation Guides

The system indexes **22 documentation guides** in total.

### CHM Guides (8) -- from ObjectARX SDK

These require the ObjectARX 2026 SDK to be installed or the CHM files to be available
on the filesystem.

```
arxref ............. ObjectARX C++ Reference
arxmgd ............. Managed .NET Reference
arxdev ............. ObjectARX Developer's Guide
arxmgd_dev ......... Managed .NET Developer's Guide
arxiop ............. Interoperability Guide
arxmgr ............. Migration Guide
arxdoc ............. Documentation Index
readarx ............ Readme
```

### Web Guides (14) -- from Autodesk CloudHelp

These are downloaded automatically by the scraper from Autodesk's public help servers.

```
AutoCAD-Customization ........... Customization Guide
AutoCAD-DXF ..................... DXF Reference
AutoCAD-AutoLISP ................ AutoLISP Developer's Guide
AutoCAD-AutoLISP-Reference ...... AutoLISP Functions Reference
AutoCAD-AutoLISP-Tutorials ...... AutoLISP Tutorials
AutoCAD-ActiveX ................. ActiveX Developer's Guide
AutoCAD-ActiveX-Reference ....... ActiveX/VBA Reference
AutoCAD-ActiveX-SSO ............. ActiveX/VBA Shared Reference
AutoCAD-ActiveX-ATO ............. ActiveX Automation Objects
AutoCAD-ActiveX-CAO ............. ActiveX Common Automation Objects
AutoCAD-ActiveX-CSP ............. CAD Standards Plug-ins Guide
AutoCAD-JavaScript .............. JavaScript Developer's Guide
AutoCAD-JavaScript-Reference .... JavaScript API Reference
AutoCAD-Core-Console ............ AutoCAD Core Console
```

---

## Container Architecture

The project provides a `Containerfile` and `compose.yaml` for container-based
deployment with Podman (or Docker).

```mermaid
flowchart TB
    subgraph compose["compose.yaml"]
        direction TB
        IDX["indexer service<br/><i>profile: indexer</i>"]
        SRV["server service<br/><i>default profile</i>"]
    end

    subgraph volumes["Volumes"]
        DATA["./data ↔ /app/data"]
        DOCS["SDK docs → /docs<br/>(read-only bind mount)"]
    end

    IDX -->|"read-write"| DATA
    IDX -->|"read-only"| DOCS
    SRV -->|"read-only"| DATA
```

### Container Image

| Layer | Details |
|---|---|
| Base image | `python:3.13-trixie` |
| System packages | `p7zip-full` (for CHM extraction) |
| Package manager | `uv` (copied from `ghcr.io/astral-sh/uv:latest`) |
| Dependencies | Installed via `uv sync --frozen --no-dev` |
| Default command | `uv run python -m oarx_docs_mcp` |

### Two Services

| Service | Profile | Command | Volume Mounts | Purpose |
|---|---|---|---|---|
| `indexer` | `indexer` | `python -m oarx_docs_mcp.indexer` | `./data` (rw), SDK docs (ro) | One-time indexing pipeline |
| `server` | *(default)* | `python -m oarx_docs_mcp` | `./data` (ro) | MCP server with stdin open |

The indexer service is placed behind the `indexer` profile so it only runs when
explicitly requested. The server service runs by default and mounts the data directory
in read-only mode, since it only needs to query the pre-built ChromaDB index.

> **Note:** The server service sets `stdin_open: true` in `compose.yaml` to keep the
> stdio transport channel open for MCP communication.

---

## Directory Layout

```
oarx-docs-mcp/
├── pyproject.toml              # Project metadata, dependencies, tool config
├── uv.lock                     # Locked dependency versions
├── .python-version             # 3.13
├── Containerfile               # Container image definition
├── compose.yaml                # Podman/Docker Compose services
├── src/
│   └── oarx_docs_mcp/
│       ├── __init__.py         # Package docstring
│       ├── __main__.py         # Entry point: mcp.run()
│       ├── config.py           # Settings, guide registries
│       ├── indexer.py          # CHM/web → ChromaDB pipeline
│       ├── scraper.py          # CloudHelp downloader
│       └── server.py           # MCP server (3 tools)
├── tests/
│   ├── test_config.py          # Settings unit tests
│   ├── test_indexer.py         # Indexer unit tests
│   ├── test_scraper.py         # Scraper unit tests
│   └── test_server.py          # MCP tool unit tests
├── data/
│   ├── extracted/              # HTML files (CHM + web)
│   └── chromadb/               # Vector database files
└── docs/
    ├── plans/                  # Design documents
    └── en/                     # English documentation
```
