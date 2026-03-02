# oarx-docs-mcp

MCP server for semantic search across ObjectARX 2026 documentation. 89,715 text chunks from 22 guides indexed in ChromaDB with sentence-transformers.

## Tech Stack

- Python 3.13+ / uv
- MCP SDK (FastMCP, stdio transport)
- ChromaDB (HNSW + cosine similarity)
- sentence-transformers (BAAI/bge-m3)
- BeautifulSoup4 + lxml
- httpx
- Podman

## Commands

```bash
# Install dependencies
uv sync
uv sync --all-extras

# Run tests
uv run pytest

# Lint and format
uv run ruff check src/ tests/
uv run ruff format src/ tests/

# Type checking
uv run mypy

# Run MCP server
uv run python -m oarx_docs_mcp

# Run scraper
uv run python -m oarx_docs_mcp.scraper

# Run indexer
uv run python -m oarx_docs_mcp.indexer
```

## Architecture

- `config.py` — settings + guide registries
- `data_manager.py` — database auto-download (GitHub/HuggingFace/local)
- `scraper.py` — CloudHelp downloader
- `indexer.py` — CHM/HTML to ChromaDB
- `retriever.py` — BM25 + dense + RRF + reranking
- `server.py` — 3 MCP tools: `list_guides`, `search_docs`, `lookup_class`

## Rules

- Use oarx-docs-mcp tools when writing ObjectARX code
- Use Context7 MCP for all other libraries
- No secrets or `.env` files in commits
- Run `ruff check` and `ruff format` before every commit
- Run `mypy` before every commit
- Type hints required on all functions (mypy strict mode)
- Tests must mock all external dependencies
- Documentation: English first, then Russian translation
- Use Mermaid diagrams for architecture docs
- NEVER mention Claude, Anthropic, or AI assistants in commits, PRs, code, or documentation. No Co-Authored-By headers
