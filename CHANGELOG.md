# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-02-27

### Added

- MCP server with 3 tools: `list_guides`, `search_docs`, `lookup_class`
- Hybrid retrieval: BM25 sparse + dense vectors + Reciprocal Rank Fusion
- Cross-encoder reranking with BAAI/bge-reranker-v2-m3
- ChromaDB vector store with HNSW + cosine similarity (89,715 chunks)
- Web scraper for 14 Autodesk CloudHelp guide sets (~5,000 pages)
- CHM indexer for 8 ObjectARX SDK documentation guides
- Section-aware chunking with configurable size and overlap
- Query expansion with ObjectARX API class name synonyms
- Guide-specific boosting (AutoLISP, .NET, ObjectARX C++)
- API name fast-path lookup by document ID prefix
- Title-based result boosting via query-term overlap
- Containerfile and compose.yaml (Podman/Docker support)
- Claude Code and Claude Desktop integration
- Claude Code plugin with 4 skills and 2 slash commands
- Comprehensive test suite (pytest + pytest-asyncio)
- Linting (ruff) and type checking (mypy strict mode)
- English and Russian documentation (architecture, configuration, installation, usage)
- Vector DB benchmark suite (ChromaDB vs LanceDB vs Milvus vs Weaviate)

[Unreleased]: https://github.com/dantte-lp/oarx-docs-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/dantte-lp/oarx-docs-mcp/releases/tag/v0.1.0
