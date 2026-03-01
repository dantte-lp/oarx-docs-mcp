# oarx-docs-mcp Release Preparation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Prepare oarx-docs-mcp for public release on GitHub — add missing project files, update README, implement database auto-download from 3 sources, set up CI/CD.

**Architecture:** The database (2.8 GB) cannot be committed to GitHub. A new `data_manager.py` module will auto-download pre-built databases from GitHub Releases (default), HuggingFace Hub, or build from source. All missing project metadata files (LICENSE, CHANGELOG, CONTRIBUTING, etc.) will be created to match autocad-bridge-mcp conventions.

**Tech Stack:** Python 3.13, uv, ChromaDB, platformdirs, httpx, zstandard, rich, huggingface-hub

---

## Batch 1: Project Metadata Files (parallel)

### Task 1: Create LICENSE

**Files:**
- Create: `LICENSE`

**Step 1: Create the file**

```
MIT License

Copyright (c) 2026 dantte-lp

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

**Step 2: Commit**

```bash
git add LICENSE
git commit -m "chore: add MIT license file"
```

---

### Task 2: Create .editorconfig

**Files:**
- Create: `.editorconfig`

**Step 1: Create the file**

```ini
root = true

[*]
indent_style = space
indent_size = 4
end_of_line = lf
charset = utf-8
trim_trailing_whitespace = true
insert_final_newline = true

[*.py]
indent_size = 4

[*.{json,yml,yaml,toml}]
indent_size = 2

[*.md]
trim_trailing_whitespace = false

[Containerfile]
indent_size = 4
```

**Step 2: Commit**

```bash
git add .editorconfig
git commit -m "chore: add .editorconfig"
```

---

### Task 3: Create CLAUDE.md

**Files:**
- Create: `CLAUDE.md`

**Step 1: Create the file**

Content should cover:
- One-line project description
- Tech stack (Python 3.13+, uv, MCP SDK, ChromaDB, sentence-transformers, httpx, BS4)
- Commands: `uv sync`, `uv run pytest`, `uv run ruff check src/ tests/`, `uv run ruff format src/ tests/`, `uv run mypy`, `uv run python -m oarx_docs_mcp`
- Architecture: brief module map (config.py, scraper.py, indexer.py, retriever.py, server.py, data_manager.py)
- Rules: oarx-docs-mcp tools for ObjectARX code, Context7 for other libs, no secrets, ruff+mypy before commit, type hints required, tests mock externals, EN docs first then RU, Mermaid diagrams

**Step 2: Commit**

```bash
git add CLAUDE.md
git commit -m "chore: add CLAUDE.md with project conventions"
```

---

### Task 4: Create CHANGELOG.md

**Files:**
- Create: `CHANGELOG.md`

**Step 1: Create the file**

Follow [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) format:

```markdown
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
```

**Step 2: Commit**

```bash
git add CHANGELOG.md
git commit -m "docs: add CHANGELOG.md"
```

---

## Batch 2: Documentation Files (parallel)

### Task 5: Create CONTRIBUTING.md and CONTRIBUTING.RU.md

**Files:**
- Create: `CONTRIBUTING.md`
- Create: `CONTRIBUTING.RU.md`

**Step 1: Create CONTRIBUTING.md**

Sections:
1. **Development Setup** — clone, `uv sync --all-extras`, `uv run pytest`
2. **Branch Naming** — table: feat/, fix/, docs/, chore/, refactor/, test/
3. **Commit Convention** — Conventional Commits 1.0.0 with scopes: server, indexer, scraper, config, retriever, docs, plugin
4. **Pull Request Process** — 7-step checklist (ruff check, ruff format --check, mypy, pytest, PR title, update docs)
5. **Code Style** — .editorconfig rules, `uv run ruff format`, type hints required, `dict[str, str]` not `Dict`, no `from __future__ import annotations` needed for 3.13+ but keep for consistency
6. **Architecture Rules** — MCP tools in server.py, config via Settings dataclass, ChromaDB lazy-loaded, tests mock externals
7. **Adding a New MCP Tool** — 5-step (define @mcp.tool in server.py, config in config.py, tests in test_server.py, update usage.md EN/RU, update architecture.md if needed)
8. **Testing** — pytest + pytest-asyncio, mock ChromaDB/httpx/subprocess, naming: `test_<function>_<scenario>`
9. **Documentation** — EN first in docs/en/, then RU in docs/ru/, update CHANGELOG.md

**Step 2: Create CONTRIBUTING.RU.md**

Full Russian translation of the above, same structure.

**Step 3: Commit**

```bash
git add CONTRIBUTING.md CONTRIBUTING.RU.md
git commit -m "docs: add CONTRIBUTING.md (EN + RU)"
```

---

### Task 6: Extract troubleshooting into standalone files

**Files:**
- Create: `docs/en/troubleshooting.md` (from lines 274-362 of `docs/en/installation.md`)
- Create: `docs/ru/troubleshooting.md` (from lines 266-346 of `docs/ru/installation.md`)
- Modify: `docs/en/installation.md:274-362` — replace inline troubleshooting with link
- Modify: `docs/ru/installation.md:266-346` — replace inline troubleshooting with link

**Step 1: Create docs/en/troubleshooting.md**

Extract full troubleshooting section from `docs/en/installation.md` (lines 274-362) into standalone file. Keep all content, add a header:

```markdown
# Troubleshooting

Common issues and solutions for oarx-docs-mcp.

---
```

Then all existing subsections: ChromaDB collection not found, 7z not found, CHM files not found, Scraper timeout, Embedding model download fails, Server starts but Claude cannot connect, Permission denied.

**Step 2: Create docs/ru/troubleshooting.md**

Extract from `docs/ru/installation.md` (lines 266-346). Same approach, Russian content.

**Step 3: Update installation.md files**

Replace the inline troubleshooting sections with:

EN (`docs/en/installation.md`):
```markdown
## Troubleshooting

See [troubleshooting.md](troubleshooting.md) for common issues and solutions.
```

RU (`docs/ru/installation.md`):
```markdown
## Решение типичных проблем

См. [troubleshooting.md](troubleshooting.md) для решения типичных проблем.
```

**Step 4: Commit**

```bash
git add docs/en/troubleshooting.md docs/ru/troubleshooting.md docs/en/installation.md docs/ru/installation.md
git commit -m "docs: extract troubleshooting into standalone files"
```

---

### Task 7: Update README.md

**Files:**
- Modify: `README.md`

**Step 1: Add shields.io badges**

Add before heading:

```markdown
[![Python 3.13+](https://img.shields.io/badge/Python-3.13+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![MCP 1.0](https://img.shields.io/badge/MCP-1.0-00A67E?style=flat)](https://modelcontextprotocol.io/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-1.5-FF6F00?style=flat)](https://www.trychroma.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat)](LICENSE)
```

**Step 2: Add block quote tagline**

After `# oarx-docs-mcp`:

```markdown
> MCP server for semantic search across the complete ObjectARX 2026 documentation set.
> 89,715 text chunks from 22 guides indexed in ChromaDB with hybrid BM25 + dense retrieval.
```

**Step 3: Add Highlights section**

After Overview, before Data Sources:

```markdown
## Highlights

- **3 MCP tools** — `search_docs`, `lookup_class`, `list_guides`
- **89,715 indexed chunks** from 22 documentation guides (ObjectARX SDK + Autodesk CloudHelp)
- **Hybrid retrieval** — BM25 sparse + dense vectors + Reciprocal Rank Fusion
- **Cross-encoder reranking** with BAAI/bge-reranker-v2-m3
- **Query optimization** — AutoLISP detection, C++ API expansion, guide-specific boosting
- **Container-ready** — Containerfile + compose.yaml (Podman/Docker)
- **Claude Code plugin** — 4 skills + 2 slash commands for ObjectARX development
```

**Step 4: Add collapsible client sections**

Replace the single "Claude Code Integration" section with collapsible sections for Claude Code, Claude Desktop, and OpenAI Codex CLI (TOML format).

**Step 5: Convert documentation links to a table**

```markdown
## Documentation

| Document | EN | RU |
|----------|----|----|
| Architecture | [architecture.md](docs/en/architecture.md) | [architecture.md](docs/ru/architecture.md) |
| Installation | [installation.md](docs/en/installation.md) | [installation.md](docs/ru/installation.md) |
| Configuration | [configuration.md](docs/en/configuration.md) | [configuration.md](docs/ru/configuration.md) |
| Usage | [usage.md](docs/en/usage.md) | [usage.md](docs/ru/usage.md) |
| Troubleshooting | [troubleshooting.md](docs/en/troubleshooting.md) | [troubleshooting.md](docs/ru/troubleshooting.md) |
| Changelog | [CHANGELOG.md](CHANGELOG.md) | — |
| Contributing | [CONTRIBUTING.md](CONTRIBUTING.md) | [CONTRIBUTING.RU.md](CONTRIBUTING.RU.md) |
```

**Step 6: Add project structure tree**

```markdown
## Project Structure

```
oarx-docs-mcp/
├── src/oarx_docs_mcp/
│   ├── __main__.py          # Entry point
│   ├── config.py            # Settings + guide registries
│   ├── data_manager.py      # Database auto-download
│   ├── indexer.py           # CHM/HTML → ChromaDB
│   ├── retriever.py         # BM25 + dense + RRF + reranking
│   ├── scraper.py           # CloudHelp downloader
│   └── server.py            # MCP tools (3 tools)
├── tests/                   # pytest + pytest-asyncio
├── plugin/                  # Claude Code plugin
├── docs/
│   ├── en/                  # English documentation
│   └── ru/                  # Russian documentation
├── Containerfile            # OCI container image
└── compose.yaml             # Podman/Docker services
```
```

**Step 7: Add Contributing section at end**

```markdown
## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) ([RU](CONTRIBUTING.RU.md)).
```

**Step 8: Commit**

```bash
git add README.md
git commit -m "docs: update README with badges, highlights, and project structure"
```

---

## Batch 3: Database Manager (sequential, TDD)

### Task 8: Add dependencies to pyproject.toml

**Files:**
- Modify: `pyproject.toml`

**Step 1: Add new dependencies**

Add to `[project] dependencies`:

```toml
"platformdirs>=4.0",
"rich>=13.0",
"zstandard>=0.23",
```

Add new optional dependency group:

```toml
[project.optional-dependencies]
huggingface = [
    "huggingface-hub>=0.25",
]
```

**Step 2: Run uv sync**

```bash
cd C:/Users/user/projects/oarx-docs-mcp && uv sync
```

**Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "build: add platformdirs, rich, zstandard dependencies"
```

---

### Task 9: Write data_manager.py with tests

**Files:**
- Create: `src/oarx_docs_mcp/data_manager.py`
- Create: `tests/test_data_manager.py`
- Modify: `src/oarx_docs_mcp/config.py` — add DB_VERSION, OARX_DB_SOURCE, OARX_GITHUB_REPO settings

**Step 1: Update config.py**

Add new fields to `Settings` dataclass:

```python
db_source: str = field(default_factory=lambda: os.environ.get("OARX_DB_SOURCE", "github"))
db_version: str = field(default_factory=lambda: os.environ.get("OARX_DB_VERSION", "0.1.0"))
github_repo: str = field(default_factory=lambda: os.environ.get("OARX_GITHUB_REPO", "dantte-lp/oarx-docs-mcp"))
```

**Step 2: Write test_data_manager.py**

Tests to write:
- `test_cache_dir_uses_platformdirs` — verify cache path is under user cache dir
- `test_database_exists_returns_path` — when DB already cached, returns immediately
- `test_github_download_url_format` — verify correct release asset URL construction
- `test_download_and_extract` — mock httpx, verify tar.zst extraction
- `test_sha256_verification` — verify checksum validation
- `test_local_source_uses_data_dir` — when source=local, use OARX_DATA_DIR
- `test_build_source_raises_not_implemented` — placeholder for build-from-source

```python
"""Tests for data_manager module."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from oarx_docs_mcp.config import Settings
from oarx_docs_mcp.data_manager import DataManager


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data", db_source="github", db_version="0.1.0")


@pytest.fixture
def manager(settings: Settings) -> DataManager:
    return DataManager(settings)


def test_cache_dir_uses_platformdirs(manager: DataManager) -> None:
    cache_dir = manager.cache_dir
    assert "oarx-docs-mcp" in str(cache_dir)


def test_database_exists_returns_path(manager: DataManager, tmp_path: Path) -> None:
    # Pre-create the cached database
    db_dir = manager.cache_dir / f"v{manager.settings.db_version}"
    chromadb_dir = db_dir / "chromadb"
    chromadb_dir.mkdir(parents=True)
    (chromadb_dir / "chroma.sqlite3").touch()
    (db_dir / "bm25_index.pkl").touch()

    result = manager.ensure_database()
    assert result == db_dir
    assert result.exists()


def test_github_download_url(manager: DataManager) -> None:
    url = manager._github_asset_url("chroma-db-v0.1.0.tar.zst")
    assert url == "https://github.com/dantte-lp/oarx-docs-mcp/releases/download/v0.1.0/chroma-db-v0.1.0.tar.zst"


def test_local_source_uses_data_dir(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    chromadb_dir = data_dir / "chromadb"
    chromadb_dir.mkdir(parents=True)
    (chromadb_dir / "chroma.sqlite3").touch()
    (data_dir / "bm25_index.pkl").touch()

    settings = Settings(data_dir=data_dir, db_source="local")
    mgr = DataManager(settings)
    result = mgr.ensure_database()
    assert result == data_dir
```

**Step 3: Run tests to verify they fail**

```bash
uv run pytest tests/test_data_manager.py -v
```

Expected: FAIL — `ImportError: cannot import name 'DataManager'`

**Step 4: Write data_manager.py**

```python
"""Database auto-download manager.

Supports three sources:
- github (default): Download pre-built DB from GitHub Release assets
- huggingface: Download from HuggingFace Hub dataset
- local: Use existing database at OARX_DATA_DIR
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING

import platformdirs
import zstandard

if TYPE_CHECKING:
    from oarx_docs_mcp.config import Settings

logger = logging.getLogger(__name__)


class DataManager:
    """Manages database download, caching, and verification."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def cache_dir(self) -> Path:
        """Platform-appropriate cache directory."""
        return Path(platformdirs.user_cache_dir("oarx-docs-mcp"))

    def ensure_database(self) -> Path:
        """Ensure database is available. Download if needed. Returns data directory."""
        source = self.settings.db_source

        if source == "local":
            return self._ensure_local()
        elif source == "huggingface":
            return self._ensure_huggingface()
        else:  # github (default)
            return self._ensure_github()

    def _ensure_local(self) -> Path:
        """Use database at OARX_DATA_DIR."""
        data_dir = self.settings.data_dir
        if not (data_dir / "chromadb").exists():
            msg = f"Local database not found at {data_dir}. Run the indexer first or set OARX_DB_SOURCE=github."
            raise FileNotFoundError(msg)
        return data_dir

    def _ensure_github(self) -> Path:
        """Download database from GitHub Release if not cached."""
        version = self.settings.db_version
        db_dir = self.cache_dir / f"v{version}"

        if self._is_valid_cache(db_dir):
            logger.info("Using cached database at %s", db_dir)
            return db_dir

        db_dir.mkdir(parents=True, exist_ok=True)

        # Download ChromaDB
        chroma_asset = f"chroma-db-v{version}.tar.zst"
        chroma_url = self._github_asset_url(chroma_asset)
        self._download_and_extract(chroma_url, db_dir)

        # Download BM25 index
        bm25_asset = f"bm25-index-v{version}.pkl.zst"
        bm25_url = self._github_asset_url(bm25_asset)
        self._download_file(bm25_url, db_dir / "bm25_index.pkl")

        logger.info("Database downloaded and extracted to %s", db_dir)
        return db_dir

    def _ensure_huggingface(self) -> Path:
        """Download database from HuggingFace Hub."""
        try:
            from huggingface_hub import hf_hub_download
        except ImportError:
            msg = "huggingface-hub not installed. Install with: uv pip install oarx-docs-mcp[huggingface]"
            raise ImportError(msg) from None

        version = self.settings.db_version
        db_dir = self.cache_dir / f"v{version}"

        if self._is_valid_cache(db_dir):
            logger.info("Using cached database at %s", db_dir)
            return db_dir

        db_dir.mkdir(parents=True, exist_ok=True)

        repo_id = f"{self.settings.github_repo.split('/')[0]}/oarx-docs-db"
        chroma_path = hf_hub_download(
            repo_id=repo_id,
            filename=f"chroma-db-v{version}.tar.zst",
            repo_type="dataset",
        )
        self._extract_tar_zst(Path(chroma_path), db_dir)

        bm25_path = hf_hub_download(
            repo_id=repo_id,
            filename=f"bm25-index-v{version}.pkl.zst",
            repo_type="dataset",
        )
        self._decompress_zst(Path(bm25_path), db_dir / "bm25_index.pkl")

        logger.info("Database downloaded from HuggingFace to %s", db_dir)
        return db_dir

    def _is_valid_cache(self, db_dir: Path) -> bool:
        """Check if cached database is complete."""
        return (
            (db_dir / "chromadb").exists()
            and (db_dir / "chromadb" / "chroma.sqlite3").exists()
            and (db_dir / "bm25_index.pkl").exists()
        )

    def _github_asset_url(self, asset_name: str) -> str:
        """Build GitHub release asset download URL."""
        repo = self.settings.github_repo
        version = self.settings.db_version
        return f"https://github.com/{repo}/releases/download/v{version}/{asset_name}"

    def _download_and_extract(self, url: str, target_dir: Path) -> None:
        """Download a .tar.zst file and extract to target_dir."""
        import httpx
        from rich.progress import Progress

        logger.info("Downloading %s ...", url)
        with Progress() as progress:
            task = progress.add_task("Downloading database...", total=None)
            with httpx.stream("GET", url, follow_redirects=True, timeout=300) as resp:
                resp.raise_for_status()
                total = int(resp.headers.get("content-length", 0))
                if total:
                    progress.update(task, total=total)
                buffer = io.BytesIO()
                for chunk in resp.iter_bytes(chunk_size=65536):
                    buffer.write(chunk)
                    progress.advance(task, len(chunk))

        buffer.seek(0)
        self._extract_tar_zst_from_bytes(buffer, target_dir)

    def _download_file(self, url: str, target_path: Path) -> None:
        """Download and decompress a .zst file."""
        import httpx
        from rich.progress import Progress

        logger.info("Downloading %s ...", url)
        with Progress() as progress:
            task = progress.add_task("Downloading index...", total=None)
            with httpx.stream("GET", url, follow_redirects=True, timeout=300) as resp:
                resp.raise_for_status()
                total = int(resp.headers.get("content-length", 0))
                if total:
                    progress.update(task, total=total)
                buffer = io.BytesIO()
                for chunk in resp.iter_bytes(chunk_size=65536):
                    buffer.write(chunk)
                    progress.advance(task, len(chunk))

        buffer.seek(0)
        dctx = zstandard.ZstdDecompressor()
        with target_path.open("wb") as f:
            dctx.copy_stream(buffer, f)

    def _extract_tar_zst(self, archive_path: Path, target_dir: Path) -> None:
        """Extract a .tar.zst file to target directory."""
        with archive_path.open("rb") as fh:
            self._extract_tar_zst_from_bytes(fh, target_dir)

    def _extract_tar_zst_from_bytes(self, fh: io.IOBase, target_dir: Path) -> None:
        """Extract tar.zst from a file-like object."""
        dctx = zstandard.ZstdDecompressor()
        with dctx.stream_reader(fh) as reader:
            with tarfile.open(fileobj=reader, mode="r|") as tar:  # type: ignore[arg-type]
                tar.extractall(path=target_dir, filter="data")

    def _decompress_zst(self, src: Path, dst: Path) -> None:
        """Decompress a .zst file."""
        dctx = zstandard.ZstdDecompressor()
        with src.open("rb") as fh, dst.open("wb") as out:
            dctx.copy_stream(fh, out)
```

**Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/test_data_manager.py -v
```

Expected: PASS (4 tests — the ones that don't require network)

**Step 6: Commit**

```bash
git add src/oarx_docs_mcp/config.py src/oarx_docs_mcp/data_manager.py tests/test_data_manager.py
git commit -m "feat(data_manager): add database auto-download from GitHub/HuggingFace"
```

---

### Task 10: Integrate DataManager into server startup

**Files:**
- Modify: `src/oarx_docs_mcp/__main__.py`
- Modify: `src/oarx_docs_mcp/server.py` — update `_settings` usage to accept data_dir from DataManager

**Step 1: Update __main__.py**

```python
"""Entry point: python -m oarx_docs_mcp"""

import logging

from oarx_docs_mcp.config import Settings
from oarx_docs_mcp.data_manager import DataManager
from oarx_docs_mcp.server import mcp, preload

logging.basicConfig(level=logging.INFO)

settings = Settings()
manager = DataManager(settings)

# Ensure database is available (download if needed)
data_dir = manager.ensure_database()

# Override settings to point to cached database
settings.data_dir = data_dir

preload()
mcp.run()
```

**Step 2: Update server.py**

The server uses module-level `_settings = Settings()`. We need to allow `__main__.py` to set the data_dir before `preload()` is called. Current code already does this because `_settings` is a mutable object and `preload()` calls `_get_collection()` which reads `_settings.chromadb_dir` lazily.

The key change: make `_settings` importable and mutable from `__main__`.

In `server.py`, change `_settings` to be a public module-level reference:

```python
settings = Settings()
```

And update all references from `_settings` to `settings` within server.py.

In `__main__.py`, import and mutate:

```python
from oarx_docs_mcp.server import mcp, preload, settings as server_settings
...
server_settings.data_dir = data_dir
```

**Step 3: Run all tests**

```bash
uv run pytest tests/ -v
```

Expected: All tests pass.

**Step 4: Commit**

```bash
git add src/oarx_docs_mcp/__main__.py src/oarx_docs_mcp/server.py
git commit -m "feat: integrate DataManager into server startup"
```

---

## Batch 4: CI/CD and Release (parallel)

### Task 11: Create CI workflow

**Files:**
- Create: `.github/workflows/ci.yml`

**Step 1: Create workflow**

```yaml
name: CI

on:
  push:
    branches: [master, main]
  pull_request:
    branches: [master, main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v5
        with:
          version: "latest"

      - name: Set up Python
        run: uv python install 3.13

      - name: Install dependencies
        run: uv sync --all-extras

      - name: Lint
        run: uv run ruff check src/ tests/

      - name: Format check
        run: uv run ruff format --check src/ tests/

      - name: Type check
        run: uv run mypy

      - name: Test
        run: uv run pytest tests/ -v --tb=short
```

**Step 2: Commit**

```bash
mkdir -p .github/workflows
git add .github/workflows/ci.yml
git commit -m "ci: add CI workflow (lint, format, type check, test)"
```

---

### Task 12: Create release workflow

**Files:**
- Create: `.github/workflows/release.yml`

**Step 1: Create workflow**

The release workflow should:
1. Trigger on `v*` tags
2. Extract release notes from CHANGELOG.md
3. Build wheel
4. Create GitHub Release with wheel + release notes
5. (Database assets are uploaded manually or via separate workflow, since building the DB requires the ObjectARX SDK)

```yaml
name: Release

on:
  push:
    tags: ["v*"]

permissions:
  contents: write

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v5
        with:
          version: "latest"

      - name: Set up Python
        run: uv python install 3.13

      - name: Install dependencies
        run: uv sync --all-extras

      - name: Run tests
        run: uv run pytest tests/ -v --tb=short

      - name: Build wheel
        run: uv build

      - name: Extract version
        id: version
        run: echo "version=${GITHUB_REF_NAME#v}" >> "$GITHUB_OUTPUT"

      - name: Extract release notes
        id: notes
        run: |
          VERSION="${{ steps.version.outputs.version }}"
          NOTES=$(sed -n "/^## \[$VERSION\]/,/^## \[/{/^## \[/!p}" CHANGELOG.md)
          echo "notes<<EOF" >> "$GITHUB_OUTPUT"
          echo "$NOTES" >> "$GITHUB_OUTPUT"
          echo "EOF" >> "$GITHUB_OUTPUT"

      - name: Create GitHub Release
        uses: softprops/action-gh-release@v2
        with:
          body: ${{ steps.notes.outputs.notes }}
          files: dist/*
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

**Step 2: Commit**

```bash
git add .github/workflows/release.yml
git commit -m "ci: add release workflow (tag-triggered)"
```

---

### Task 13: Update .gitignore

**Files:**
- Modify: `.gitignore`

**Step 1: Add missing entries**

Add:

```
# IDE
.vscode/
.idea/
*.swp

# OS
.DS_Store
Thumbs.db

# Environment
.env
*.local

# Temporary docs
docs/tmp/
```

**Step 2: Commit**

```bash
git add .gitignore
git commit -m "chore: update .gitignore with IDE, OS, and env patterns"
```

---

### Task 14: GitHub remote setup and initial push

**Files:** none (git operations only)

**Step 1: Create GitHub repository**

```bash
gh repo create dantte-lp/oarx-docs-mcp --public --source=. --push
```

If repo already exists:

```bash
git remote add origin https://github.com/dantte-lp/oarx-docs-mcp.git
git push -u origin master
```

**Step 2: Verify**

```bash
gh repo view dantte-lp/oarx-docs-mcp --web
```

---

## Summary

| Batch | Tasks | Dependencies | Parallelizable |
|-------|-------|-------------|----------------|
| 1 | 1-4 (LICENSE, .editorconfig, CLAUDE.md, CHANGELOG) | None | Yes |
| 2 | 5-7 (CONTRIBUTING, troubleshooting, README) | None | Yes |
| 3 | 8-10 (pyproject, data_manager, integration) | Sequential | No |
| 4 | 11-14 (CI, release, .gitignore, push) | After batch 3 | Yes (11-13) |

**Total: 14 tasks, 14 commits**
