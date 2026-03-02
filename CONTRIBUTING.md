# Contributing to oarx-docs-mcp

Thank you for your interest in contributing! This guide covers setup,
conventions, and the pull-request workflow.

---

## Development Setup

```bash
# Clone and install (including dev dependencies)
cd oarx-docs-mcp
uv sync --all-extras

# Run the test suite
uv run pytest
```

All commands below assume you are inside the project root with the
virtual environment activated by `uv`.

---

## Branch Naming

| Prefix | Purpose |
|--------|---------|
| `feat/` | New feature |
| `fix/` | Bug fix |
| `docs/` | Documentation only |
| `chore/` | Build, CI, dependency updates |
| `refactor/` | Code restructuring without behaviour change |
| `test/` | Adding or updating tests |

Examples: `feat/hybrid-search`, `fix/empty-html-crash`, `docs/troubleshooting`.

---

## Commit Convention

This project follows [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/).

### Scopes

| Scope | Area |
|-------|------|
| `server` | MCP server (`server.py`) |
| `indexer` | CHM/HTML indexing pipeline |
| `scraper` | CloudHelp web scraper |
| `config` | Settings, guide registries |
| `retriever` | Search, BM25, reranking |
| `docs` | Documentation |
| `plugin` | Claude Code plugin |
| `data_manager` | Database auto-download manager |

### Examples

```
feat(server): add hybrid search
fix(indexer): handle empty HTML
docs: add troubleshooting guide
chore: bump chromadb to 1.6
refactor(retriever): extract RRF into helper
test(server): cover lookup_class edge cases
```

---

## Pull Request Process

Before opening a PR, verify that every item passes:

- [ ] `uv run ruff check src/ tests/` — no lint errors
- [ ] `uv run ruff format --check src/ tests/` — formatting is correct
- [ ] `uv run mypy` — no type errors
- [ ] `uv run pytest` — all tests pass
- [ ] PR title follows Conventional Commits (e.g. `feat(server): ...`)
- [ ] Documentation updated if the PR adds or changes a feature

---

## Code Style

- **Line length:** 120 characters (set in `pyproject.toml` and `.editorconfig`).
- **Formatting:** `uv run ruff format src/ tests/` — run before every commit.
- **Linting:** `uv run ruff check src/ tests/` — rules are configured in `pyproject.toml`.
- **Type hints required:** mypy is configured in strict mode.
  - Use lowercase generics: `dict[str, str]`, `list[int]`, not `Dict`, `List`.
  - Add `from __future__ import annotations` at the top of every module for
    consistency and forward-compatible annotations.
- **Indentation:** 4 spaces for Python, 2 spaces for YAML/JSON/TOML.
- **Trailing whitespace:** not allowed.
- **Final newline:** all files must end with a single newline.

These rules are enforced by `.editorconfig`, `ruff`, and `mypy`.

---

## Architecture Rules

1. **MCP tools live in `server.py`** — define them with `@mcp.tool()`.
2. **Configuration** goes through the `Settings` dataclass in `config.py`,
   which reads from environment variables.
3. **ChromaDB is lazy-loaded** — the collection is created/opened on first
   access, not at import time.
4. **Tests mock all external dependencies** — ChromaDB, httpx, subprocess,
   and the file system must not be accessed in unit tests.

---

## Adding a New MCP Tool

1. **Define the tool** in `src/oarx_docs_mcp/server.py` using the `@mcp.tool()`
   decorator. Add a clear docstring — it becomes the tool description in MCP.
2. **Add configuration** (if needed) to the `Settings` dataclass in
   `src/oarx_docs_mcp/config.py`. Use environment variables with the `OARX_`
   prefix.
3. **Write tests** in `tests/test_server.py`. Mock ChromaDB and any I/O.
   Cover the happy path and at least one error case.
4. **Update usage documentation** — add the tool to `docs/en/usage.md` and
   `docs/ru/usage.md` with examples.
5. **Update architecture documentation** — if the tool introduces a new
   component or data flow, update `docs/en/architecture.md` and
   `docs/ru/architecture.md`.

---

## Testing

- **Framework:** pytest + pytest-asyncio.
- **Async mode:** `asyncio_mode = "auto"` (set in `pyproject.toml`).
- **Mocking:** mock ChromaDB, httpx, subprocess, and file I/O.
  Never hit real services in unit tests.
- **Naming convention:** `test_<function>_<scenario>`, e.g.
  `test_search_docs_returns_top_k`, `test_lookup_class_not_found`.
- **Running tests:**

```bash
# All tests
uv run pytest

# Verbose with output
uv run pytest -v -s

# Single file
uv run pytest tests/test_server.py
```

---

## Documentation

- **English first:** write documentation in `docs/en/`.
- **Russian translation:** add the corresponding file in `docs/ru/`.
  Code blocks stay in English; surrounding text is translated.
- **Changelog:** update `CHANGELOG.md` for every release using
  [Keep a Changelog](https://keepachangelog.com/) format.
