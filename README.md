# oarx-docs-mcp

MCP server providing semantic search across the complete
[Autodesk ObjectARX 2026](https://help.autodesk.com/view/OARX/2026/ENU/)
documentation set.

## Overview

**oarx-docs-mcp** indexes **89,715 text chunks** from **22 documentation guides**
into a local [ChromaDB](https://www.trychroma.com/) vector database and exposes
them through the [Model Context Protocol](https://modelcontextprotocol.io/) (MCP)
for use with Claude Code, Claude Desktop, or any MCP-compatible client.

### Data Sources

| Source | Guides | Pages | Description |
|--------|--------|-------|-------------|
| ObjectARX SDK (CHM) | 8 | ~45,800 | C++ Reference, .NET Reference, Developer Guides, Migration, Interop |
| Autodesk CloudHelp (web) | 14 | ~5,000 | AutoLISP, ActiveX/VBA, JavaScript, DXF, Customization |

### MCP Tools

| Tool | Description |
|------|-------------|
| `list_guides` | List all 22 available documentation guides |
| `search_docs` | Semantic search with optional guide filter and result limit |
| `lookup_class` | Look up a class or function by name (title match with semantic fallback) |

## Quick Start

```bash
# Clone and install
cd mcp/oarx-docs-mcp
uv sync

# Download web documentation (~5,000 pages)
OARX_DATA_DIR=./data uv run python -m oarx_docs_mcp.scraper

# Index CHM files from ObjectARX SDK (optional, requires 7-Zip)
OARX_DATA_DIR=./data OARX_CHM_DIR=/path/to/sdk/docs uv run python -m oarx_docs_mcp.indexer

# Or index web docs only (no SDK needed)
OARX_DATA_DIR=./data uv run python -m oarx_docs_mcp.indexer
```

## Claude Code Integration

Add to `~/.claude.json`:

```json
{
  "mcpServers": {
    "oarx-docs": {
      "type": "stdio",
      "command": "/path/to/oarx-docs-mcp/.venv/bin/python",
      "args": ["-m", "oarx_docs_mcp"],
      "env": {
        "OARX_DATA_DIR": "/path/to/oarx-docs-mcp/data"
      }
    }
  }
}
```

## Container Setup

```bash
# Build image
podman-compose build

# Download web docs
podman-compose --profile scraper run --rm scraper

# Index (requires OARX_CHM_DIR env var for CHM files)
OARX_CHM_DIR=/path/to/sdk/docs podman-compose --profile indexer run --rm indexer

# Run server
podman-compose up server
```

## Configuration

All settings are configurable via environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `OARX_CHM_DIR` | `/docs` | Directory containing `.chm` files from ObjectARX SDK |
| `OARX_DATA_DIR` | `/app/data` | Data directory for ChromaDB and extracted HTML |
| `OARX_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-transformers model name |
| `OARX_CHUNK_SIZE` | `800` | Text chunk size in characters |
| `OARX_CHUNK_OVERLAP` | `200` | Overlap between adjacent chunks |
| `OARX_7Z_PATH` | auto-detect | Path to 7z executable |

## Development

```bash
# Install with dev dependencies
uv sync --all-extras

# Run tests
uv run python -m pytest tests/ -v

# Lint
uv run ruff check src/ tests/

# Type check
uv run mypy
```

## Tech Stack

- **Python** 3.13+ with [uv](https://github.com/astral-sh/uv)
- **[MCP SDK](https://github.com/modelcontextprotocol/python-sdk)** (FastMCP, stdio transport)
- **[ChromaDB](https://www.trychroma.com/)** (persistent vector store, HNSW + cosine)
- **[sentence-transformers](https://www.sbert.net/)** (`all-MiniLM-L6-v2`, 384-dim embeddings)
- **[BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/)** + lxml (HTML parsing)
- **[httpx](https://www.python-httpx.org/)** (web documentation scraping)
- **[Podman](https://podman.io/)** / podman-compose (containerization)

## Documentation

- [Architecture](docs/en/architecture.md) | [Архитектура](docs/ru/architecture.md)
- [Installation](docs/en/installation.md) | [Установка](docs/ru/installation.md)
- [Configuration](docs/en/configuration.md) | [Конфигурация](docs/ru/configuration.md)
- [Usage](docs/en/usage.md) | [Использование](docs/ru/usage.md)

## License

MIT
