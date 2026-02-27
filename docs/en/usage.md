# Usage Guide

This document covers how to use the **oarx-docs-mcp** MCP tools, common query patterns,
the re-indexing workflow, and development tooling.

---

## MCP Tools Reference

The server exposes three tools via the Model Context Protocol. These tools are available
to any MCP client (Claude Code, Claude Desktop, or custom clients) once the server is
configured and running.

### `list_guides`

Lists all 22 available documentation guides with their names and descriptions.

**Parameters:** None.

**Returns:** JSON object with a `guides` array.

**Example request:**

```
list_guides()
```

**Example response:**

```json
{
  "guides": [
    { "name": "arxref", "description": "ObjectARX C++ Reference" },
    { "name": "arxmgd", "description": "Managed .NET Reference" },
    { "name": "arxdev", "description": "ObjectARX Developer's Guide" },
    { "name": "arxmgd_dev", "description": "Managed .NET Developer's Guide" },
    { "name": "arxiop", "description": "Interoperability Guide" },
    { "name": "arxmgr", "description": "Migration Guide" },
    { "name": "arxdoc", "description": "Documentation Index" },
    { "name": "readarx", "description": "Readme" },
    { "name": "AutoCAD-Customization", "description": "Customization Guide" },
    { "name": "AutoCAD-DXF", "description": "DXF Reference" },
    { "name": "AutoCAD-AutoLISP", "description": "AutoLISP Developer's Guide" },
    { "name": "AutoCAD-AutoLISP-Reference", "description": "AutoLISP Functions Reference" },
    { "name": "AutoCAD-AutoLISP-Tutorials", "description": "AutoLISP Tutorials" },
    { "name": "AutoCAD-ActiveX", "description": "ActiveX Developer's Guide" },
    { "name": "AutoCAD-ActiveX-Reference", "description": "ActiveX/VBA Reference" },
    { "name": "AutoCAD-ActiveX-SSO", "description": "ActiveX/VBA Shared Reference" },
    { "name": "AutoCAD-ActiveX-ATO", "description": "ActiveX Automation Objects" },
    { "name": "AutoCAD-ActiveX-CAO", "description": "ActiveX Common Automation Objects" },
    { "name": "AutoCAD-ActiveX-CSP", "description": "CAD Standards Plug-ins Guide" },
    { "name": "AutoCAD-JavaScript", "description": "JavaScript Developer's Guide" },
    { "name": "AutoCAD-JavaScript-Reference", "description": "JavaScript API Reference" },
    { "name": "AutoCAD-Core-Console", "description": "AutoCAD Core Console" }
  ]
}
```

---

### `search_docs`

Performs semantic search across the entire documentation corpus. Returns ranked results
with relevance scores.

**Parameters:**

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `query` | `str` | Yes | -- | Natural language query or API name |
| `guide` | `str` | No | `None` | Filter results to a specific guide key |
| `limit` | `int` | No | `10` | Maximum number of results (capped at 50) |

**Returns:** JSON object with `query` and `results` array. Each result contains:

| Field | Type | Description |
|---|---|---|
| `title` | `str` | Page title from the source HTML |
| `guide` | `str` | Guide key (e.g., `"arxref"`, `"AutoCAD-AutoLISP"`) |
| `source_file` | `str` | Original HTML filename |
| `text` | `str` | The matching text chunk |
| `score` | `float` | Relevance score from 0.0 to 1.0 (higher is better) |

**Example -- broad search:**

```
search_docs(query="how to create a line entity")
```

```json
{
  "query": "how to create a line entity",
  "results": [
    {
      "title": "AcDbLine Class",
      "guide": "arxref",
      "source_file": "AcDbLine.htm",
      "text": "AcDbLine represents a line entity in the database...",
      "score": 0.8234
    },
    {
      "title": "Creating Entities",
      "guide": "arxdev",
      "source_file": "creating_entities.htm",
      "text": "To create a new line entity, use the AcDbLine constructor...",
      "score": 0.7891
    }
  ]
}
```

**Example -- filtered by guide:**

```
search_docs(query="defun function", guide="AutoCAD-AutoLISP-Reference")
```

**Example -- increased result limit:**

```
search_docs(query="AcDbPolyline methods", limit=20)
```

> **Note:** The `score` field is computed as `1 - cosine_distance`. A score of 1.0 means
> an exact vector match; typical good results fall in the 0.5--0.9 range.

---

### `lookup_class`

Looks up a specific class or function by name. Uses metadata title matching first, then
falls back to semantic search if no exact match is found.

**Parameters:**

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `class_name` | `str` | Yes | -- | Exact or partial class/function name |
| `guide` | `str` | No | `None` | Filter results to a specific guide key |

**Returns:** JSON object with either:

- **Exact match:** `class_name` and `chunks` array (all chunks for the matched entity).
- **Fallback:** Same format as `search_docs` results (when no title match is found).

**Example -- exact class lookup:**

```
lookup_class(class_name="AcDbLine")
```

```json
{
  "class_name": "AcDbLine",
  "chunks": [
    {
      "title": "AcDbLine Class",
      "guide": "arxref",
      "source_file": "AcDbLine.htm",
      "text": "AcDbLine\nRepresents a line entity...\n\nPublic Methods:\n  setStartPoint()..."
    },
    {
      "title": "AcDbLine Class",
      "guide": "arxref",
      "source_file": "AcDbLine.htm",
      "text": "Member Functions:\n  endPoint() - Returns the endpoint...\n  startPoint()..."
    }
  ]
}
```

**Example -- filtered by guide:**

```
lookup_class(class_name="AcDbLine", guide="arxmgd")
```

**Example -- function lookup:**

```
lookup_class(class_name="acedCommand")
```

**Example -- AutoLISP function:**

```
lookup_class(class_name="defun", guide="AutoCAD-AutoLISP-Reference")
```

> **Note:** The title match uses a `$contains` filter, so partial names work.
> `lookup_class(class_name="AcDb")` will match any class whose title contains "AcDb".
> If this returns too many results (capped at 50), use a more specific name.

---

## Example Queries for Common Tasks

Below are example queries organized by common ObjectARX development scenarios.

### C++ ObjectARX Development

<details>
<summary>Entity creation and manipulation</summary>

```
search_docs(query="how to create a new line entity in ObjectARX")
search_docs(query="add entity to model space block table record")
search_docs(query="modify entity properties color layer")
search_docs(query="iterate over all entities in model space")
lookup_class(class_name="AcDbLine")
lookup_class(class_name="AcDbCircle")
lookup_class(class_name="AcDbPolyline")
```

</details>

<details>
<summary>Database operations</summary>

```
search_docs(query="open and close database objects", guide="arxdev")
search_docs(query="transaction manager usage")
search_docs(query="symbol table access block table layer table")
lookup_class(class_name="AcDbDatabase")
lookup_class(class_name="AcDbBlockTableRecord")
lookup_class(class_name="AcDbObjectId")
```

</details>

<details>
<summary>User interaction</summary>

```
search_docs(query="prompt user to select entity")
search_docs(query="get point from user acedGetPoint")
search_docs(query="register custom command ACRX_CMD_MODAL")
lookup_class(class_name="acedGetPoint")
lookup_class(class_name="acedCommand")
lookup_class(class_name="acedSSGet")
```

</details>

### .NET Managed API

<details>
<summary>Common .NET patterns</summary>

```
search_docs(query="create line entity C# .NET managed", guide="arxmgd")
search_docs(query="transaction start commit abort .NET", guide="arxmgd_dev")
search_docs(query="command attribute .NET plugin", guide="arxmgd_dev")
lookup_class(class_name="Transaction", guide="arxmgd")
lookup_class(class_name="Editor", guide="arxmgd")
lookup_class(class_name="Document", guide="arxmgd")
```

</details>

### AutoLISP

<details>
<summary>AutoLISP programming</summary>

```
search_docs(query="define function defun", guide="AutoCAD-AutoLISP")
search_docs(query="select entities ssget", guide="AutoCAD-AutoLISP-Reference")
search_docs(query="create entity with entmake", guide="AutoCAD-AutoLISP-Reference")
lookup_class(class_name="defun", guide="AutoCAD-AutoLISP-Reference")
lookup_class(class_name="ssget", guide="AutoCAD-AutoLISP-Reference")
lookup_class(class_name="entmake", guide="AutoCAD-AutoLISP-Reference")
```

</details>

### DXF Reference

<details>
<summary>DXF format queries</summary>

```
search_docs(query="LINE entity group codes", guide="AutoCAD-DXF")
search_docs(query="HEADER section system variables", guide="AutoCAD-DXF")
search_docs(query="ENTITIES section format", guide="AutoCAD-DXF")
search_docs(query="DXF group code 10 meaning", guide="AutoCAD-DXF")
```

</details>

### Migration and Interop

<details>
<summary>Version migration</summary>

```
search_docs(query="migrate from ObjectARX 2025 to 2026", guide="arxmgr")
search_docs(query="breaking changes API differences", guide="arxmgr")
search_docs(query="mixed managed and native code", guide="arxiop")
```

</details>

---

## Filtering by Guide Name

All search tools accept an optional `guide` parameter that restricts results to a
single documentation guide. Use guide keys exactly as listed by `list_guides`.

### When to Filter

| Scenario | Recommendation |
|---|---|
| Looking up a specific C++ class | `guide="arxref"` |
| Looking up a .NET class | `guide="arxmgd"` |
| Learning a concept (C++) | `guide="arxdev"` |
| Learning a concept (.NET) | `guide="arxmgd_dev"` |
| AutoLISP function reference | `guide="AutoCAD-AutoLISP-Reference"` |
| DXF group codes | `guide="AutoCAD-DXF"` |
| Broad exploratory search | Omit the `guide` parameter |

### Guide Key Quick Reference

**CHM guides (short keys):**

```
arxref, arxmgd, arxdev, arxmgd_dev, arxiop, arxmgr, arxdoc, readarx
```

**Web guides (hyphenated keys):**

```
AutoCAD-Customization, AutoCAD-DXF, AutoCAD-AutoLISP,
AutoCAD-AutoLISP-Reference, AutoCAD-AutoLISP-Tutorials,
AutoCAD-ActiveX, AutoCAD-ActiveX-Reference, AutoCAD-ActiveX-SSO,
AutoCAD-ActiveX-ATO, AutoCAD-ActiveX-CAO, AutoCAD-ActiveX-CSP,
AutoCAD-JavaScript, AutoCAD-JavaScript-Reference, AutoCAD-Core-Console
```

---

## Re-Indexing Workflow

If the documentation source changes, or if you modify chunk/embedding settings, you
need to rebuild the ChromaDB index.

### Full Re-Index

```bash
# Step 1: Download/update web documentation
uv run python -m oarx_docs_mcp.scraper

# Step 2: Rebuild the index (deletes and recreates the collection)
uv run python -m oarx_docs_mcp.indexer
```

The indexer automatically:

1. Deletes the existing `oarx_docs` collection if it exists.
2. Creates a fresh collection with cosine distance.
3. Processes all available CHM and web guides.
4. Prints chunk counts for each guide and the total.

### Partial Re-Index

The system does not support partial re-indexing. The entire collection is rebuilt on each
indexer run. This ensures consistency between the stored embeddings and the current
embedding model and chunk settings.

### Container Re-Index

```bash
# Re-run the scraper on the host
uv run python -m oarx_docs_mcp.scraper

# Re-run the indexer in a container
podman-compose --profile indexer up indexer

# Restart the server to pick up the new index
podman-compose restart server
```

> **Note:** The MCP server lazily loads the ChromaDB collection on first tool call. If
> the server is already running when you re-index, you need to restart it to pick up
> the new collection.

---

## Development

### Project Setup

```bash
cd mcp/oarx-docs-mcp
uv sync --all-extras
```

This installs both runtime and development dependencies (`pytest`, `ruff`, `mypy`,
`pytest-asyncio`).

### Running Tests

```bash
uv run pytest
```

The test suite uses `pytest` with `pytest-asyncio` for async tool tests. Tests mock
external dependencies (ChromaDB, httpx, subprocess) to run without network access or a
real database.

```bash
# Run with verbose output
uv run pytest -v

# Run a specific test file
uv run pytest tests/test_server.py

# Run a specific test
uv run pytest tests/test_indexer.py::test_chunk_text_splits_long
```

### Test Structure

| File | Tests |
|---|---|
| `tests/test_config.py` | `Settings` defaults, environment variable overrides |
| `tests/test_indexer.py` | CHM extraction, HTML parsing, text chunking, guide indexing |
| `tests/test_scraper.py` | TOC extraction, URL grouping, file download, skip-existing logic |
| `tests/test_server.py` | `list_guides`, `search_docs`, `lookup_class` tool functions |

### Linting

```bash
# Check for issues
uv run ruff check src/ tests/

# Auto-fix issues
uv run ruff check --fix src/ tests/

# Format code
uv run ruff format src/ tests/
```

Ruff is configured in `pyproject.toml` with:

| Setting | Value |
|---|---|
| Target version | Python 3.13 |
| Line length | 120 |
| Rule sets | E, F, W, I, UP, B, SIM, TCH, RUF |
| Source paths | `src/`, `tests/` |

### Type Checking

```bash
uv run mypy
```

MyPy is configured in strict mode:

| Setting | Value |
|---|---|
| Python version | 3.13 |
| Mode | `strict = true` |
| Package | `oarx_docs_mcp` |
| MyPy path | `src` |

### Code Quality Summary

```bash
# Run all checks
uv run ruff check src/ tests/ && uv run mypy && uv run pytest
```

---

## Tips and Best Practices

### Writing Effective Queries

1. **Be specific.** "AcDbLine constructor parameters" works better than "line".
2. **Use the actual API names.** "acedGetPoint" finds more relevant results than
   "get a point from the user".
3. **Combine natural language with API terms.** "how to use AcDbPolyline to create
   a closed polygon" leverages both semantic and keyword matching.
4. **Use guide filters** when you know which API you are targeting.

### Understanding Scores

| Score Range | Interpretation |
|---|---|
| 0.80 -- 1.00 | Excellent match; highly relevant |
| 0.60 -- 0.79 | Good match; likely relevant |
| 0.40 -- 0.59 | Moderate match; may contain useful context |
| 0.00 -- 0.39 | Weak match; likely not directly relevant |

### Handling Large Result Sets

- Start with the default `limit=10`.
- If the desired information is not in the first results, increase `limit` to 20--30.
- The maximum allowed `limit` is 50.
- Narrow results with the `guide` parameter rather than increasing `limit`.

### `lookup_class` vs `search_docs`

| Use Case | Recommended Tool |
|---|---|
| "What methods does AcDbLine have?" | `lookup_class(class_name="AcDbLine")` |
| "How do I draw a line?" | `search_docs(query="how to draw a line")` |
| "What is the acedCommand signature?" | `lookup_class(class_name="acedCommand")` |
| "Error handling best practices" | `search_docs(query="error handling ObjectARX")` |

`lookup_class` is best when you know the exact name and want all documentation for that
entity. `search_docs` is best for conceptual questions or when you are unsure of the
exact API name.
