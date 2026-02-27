# ObjectARX Documentation MCP Server — Design

## Goal

MCP server that provides semantic search over the full ObjectARX 2026 SDK documentation (CHM files) for use with Claude Code and Claude Desktop. Enables API reference lookup and code generation assistance based on current Autodesk documentation.

## Data Source

Local ObjectARX 2026 SDK at `D:\Downloads\objectarx\CDROM1\docs\`:

| File | Size | Content |
|------|------|---------|
| arxref.chm | 16MB | ObjectARX C++ Reference |
| arxmgd.chm | 10MB | Managed .NET Reference |
| arxdev.chm | 2MB | ObjectARX Developer's Guide |
| arxmgd_dev.chm | 1MB | Managed .NET Developer's Guide |
| arxiop.chm | <1MB | Interoperability Guide |
| arxmgr.chm | <1MB | Migration Guide |
| arxdoc.chm | <1MB | Documentation index |
| readarx.chm | <1MB | Readme |

## Stack

- **Python 3.13** (image: `python:3.13-trixie`)
- **uv** — package manager
- **podman-compose** — containerization
- **ChromaDB** — vector database (embedded, persistent)
- **sentence-transformers** (`all-MiniLM-L6-v2`) — local embeddings
- **BeautifulSoup4 + lxml** — HTML parsing
- **7z** (p7zip-full) — CHM extraction
- **ruff** — linting + formatting
- **mypy** — static type checking

## Architecture

```
CHM files (mounted /docs)
    │  (one-time indexing)
    ▼
[Indexer] ── 7z extract ──► HTML files
    │                          │
    │     BeautifulSoup parse ◄┘
    │          │
    │   sentence-transformers (all-MiniLM-L6-v2)
    │          │
    └──────► ChromaDB (persistent at /app/data)
               │
               │  (runtime)
               ▼
[MCP Server] ◄── stdio ── Claude Code / Claude Desktop
```

## Project Structure

```
mcp/oarx-docs-mcp/
├── pyproject.toml            # uv, dependencies, ruff/mypy config
├── Containerfile             # python:3.13-trixie + uv + 7z
├── compose.yaml              # podman-compose: indexer + server
├── .python-version           # 3.13
├── src/
│   └── oarx_docs_mcp/
│       ├── __init__.py
│       ├── __main__.py       # entry point
│       ├── server.py         # MCP server (3 tools)
│       ├── indexer.py        # CHM → ChromaDB pipeline
│       └── config.py         # paths, settings
├── data/                     # ChromaDB persistent dir (volume mount)
├── tests/
│   └── test_server.py
└── .gitignore
```

## Container Setup

### Containerfile

- Base: `python:3.13-trixie`
- Install: `p7zip-full` for CHM extraction
- Install: `uv` from official image
- Copy project, run `uv sync --frozen`

### compose.yaml

Two services:
- **indexer** (profile: `indexer`) — one-time CHM→ChromaDB pipeline, mounts `/docs` (read-only) and `./data` (read-write)
- **server** — MCP server, mounts `./data` (read-only), stdin_open for stdio transport

## MCP Tools

### `search_docs(query, guide?, limit?)`
Semantic search across all documentation. Returns ranked chunks with source info.

### `lookup_class(class_name, guide?)`
Exact lookup by class/function name. Returns full documentation for the entity.

### `list_guides()`
Lists available guides with descriptions and stats.

## Indexing Pipeline

1. Extract CHM → HTML via `7z x`
2. Parse HTML with BeautifulSoup → extract text, headings, code blocks
3. Chunk text (~500-1000 tokens, with overlap)
4. Generate embeddings via `all-MiniLM-L6-v2`
5. Store in ChromaDB with metadata (guide, section, class/function name)

## Linting & Type Checking

```toml
[tool.ruff]
target-version = "py313"
line-length = 120

[tool.ruff.lint]
select = ["E", "F", "W", "I", "UP", "B", "SIM", "TCH", "RUF"]

[tool.mypy]
python_version = "3.13"
strict = true
```

## Estimated Volumes

- ~30MB CHM → ~100-200MB extracted HTML → ~50-100K chunks
- ChromaDB index with embeddings: ~200-500MB
- First indexing: ~10-30 min (CPU-dependent)
