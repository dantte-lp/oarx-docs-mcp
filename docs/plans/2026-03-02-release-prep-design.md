# Design: oarx-docs-mcp Release Preparation

**Date:** 2026-03-02
**Status:** Approved

## Problem

oarx-docs-mcp needs to be prepared for public release on GitHub. Two main issues:

1. **Database too large** — 2.8 GB ChromaDB + BM25 + extracted HTML cannot be committed to GitHub (100 MB file limit, 1 GB repo recommendation)
2. **Missing project files** — LICENSE, CHANGELOG, CONTRIBUTING, CLAUDE.md, .editorconfig not present; README lacks badges/diagrams

## Solution

### Database Distribution (3 sources, default: GitHub Release)

Users choose via `OARX_DB_SOURCE` env var:

| Source | Env Value | Description |
|--------|-----------|-------------|
| GitHub Release | `github` (default) | Download pre-built `chroma_db.tar.zst` from release assets |
| HuggingFace Hub | `huggingface` | Download from HF datasets repo |
| Build from source | `build` | Run scraper + indexer locally (30-60 min on CPU) |
| Local path | N/A | `OARX_DATA_DIR=/path` — use existing database |

New module `data_manager.py`:
- `DataManager.ensure_database() -> Path` — checks cache, downloads if needed
- Cache dir: `platformdirs.user_cache_dir("oarx-docs-mcp")/data/v{VERSION}/`
- SHA256 verification via `manifest.json`
- Progress bar via `rich`

Release assets per version:
- `chroma-db-v{VER}.tar.zst` (~300-500 MB compressed)
- `bm25-index-v{VER}.pkl.zst` (~30 MB compressed)

### Documentation Audit Results

**Create 8 files:**
1. `LICENSE` — MIT
2. `CHANGELOG.md` — Keep a Changelog format
3. `CLAUDE.md` — AI agent instructions
4. `.editorconfig` — formatting rules
5. `CONTRIBUTING.md` — dev guide EN
6. `CONTRIBUTING.RU.md` — dev guide RU
7. `docs/en/troubleshooting.md` — extracted from installation.md
8. `docs/ru/troubleshooting.md` — extracted from installation.md

**Update 3 files:**
1. `README.md` — badges, Mermaid, highlights, doc table, contributing section
2. `docs/en/installation.md` — link to troubleshooting.md
3. `docs/ru/installation.md` — link to troubleshooting.md

**No changes needed:**
- docs/en/architecture.md, configuration.md, usage.md (excellent)
- docs/ru/ translations (complete)
- pyproject.toml, Containerfile, compose.yaml (good)
