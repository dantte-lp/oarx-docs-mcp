# Configuration Reference

This document provides a complete reference for all configuration options in
**oarx-docs-mcp**. All settings are managed through the `Settings` dataclass in
`config.py` and can be overridden with environment variables.

---

## Settings Dataclass

The `Settings` dataclass is the single source of truth for application configuration.
Each field reads from an environment variable at construction time, falling back to a
default value.

```python
@dataclass
class Settings:
    chm_dir: Path          # OARX_CHM_DIR       default: /docs
    data_dir: Path         # OARX_DATA_DIR      default: /app/data
    embedding_model: str   # OARX_EMBEDDING_MODEL  default: all-MiniLM-L6-v2
    chunk_size: int        # OARX_CHUNK_SIZE     default: 800
    chunk_overlap: int     # OARX_CHUNK_OVERLAP  default: 200
    seven_zip_path: str    # OARX_7Z_PATH        default: (auto-detected)
```

### Fields

| Field | Type | Env Variable | Default | Description |
|---|---|---|---|---|
| `chm_dir` | `Path` | `OARX_CHM_DIR` | `/docs` | Directory containing `.chm` files from the ObjectARX 2026 SDK |
| `data_dir` | `Path` | `OARX_DATA_DIR` | `/app/data` | Root data directory for all persistent storage |
| `embedding_model` | `str` | `OARX_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-transformer model name |
| `chunk_size` | `int` | `OARX_CHUNK_SIZE` | `800` | Maximum text chunk size in characters |
| `chunk_overlap` | `int` | `OARX_CHUNK_OVERLAP` | `200` | Overlap between consecutive chunks in characters |
| `seven_zip_path` | `str` | `OARX_7Z_PATH` | *(auto)* | Path to the `7z` executable |

### Derived Properties

| Property | Type | Value |
|---|---|---|
| `chromadb_dir` | `Path` | `{data_dir}/chromadb` |
| `extract_dir` | `Path` | `{data_dir}/extracted` |

These are computed from `data_dir` and cannot be set independently.

### 7-Zip Auto-Detection

The `seven_zip_path` field uses a three-step discovery process:

1. Check the `OARX_7Z_PATH` environment variable.
2. Search for `7z` on the system `PATH` using `shutil.which()`.
3. Check the common Windows install location: `C:\Program Files\7-Zip\7z.exe`.
4. Fall back to the bare command name `7z` (which will fail at runtime if not found).

---

## Guide Registries

The `config.py` module defines three dictionaries that map guide keys to human-readable
descriptions.

### `GUIDES` -- CHM Guides (8 entries)

These guides correspond to `.chm` files shipped with the ObjectARX 2026 SDK.

```python
GUIDES: dict[str, str] = {
    "arxref":     "ObjectARX C++ Reference",
    "arxmgd":     "Managed .NET Reference",
    "arxdev":     "ObjectARX Developer's Guide",
    "arxmgd_dev": "Managed .NET Developer's Guide",
    "arxiop":     "Interoperability Guide",
    "arxmgr":     "Migration Guide",
    "arxdoc":     "Documentation Index",
    "readarx":    "Readme",
}
```

| Key | Description | Source File | Approximate Size |
|---|---|---|---|
| `arxref` | ObjectARX C++ Reference | `arxref.chm` | 16 MB |
| `arxmgd` | Managed .NET Reference | `arxmgd.chm` | 10 MB |
| `arxdev` | ObjectARX Developer's Guide | `arxdev.chm` | 2 MB |
| `arxmgd_dev` | Managed .NET Developer's Guide | `arxmgd_dev.chm` | 1 MB |
| `arxiop` | Interoperability Guide | `arxiop.chm` | < 1 MB |
| `arxmgr` | Migration Guide | `arxmgr.chm` | < 1 MB |
| `arxdoc` | Documentation Index | `arxdoc.chm` | < 1 MB |
| `readarx` | Readme | `readarx.chm` | < 1 MB |

### `WEB_GUIDES` -- Web Guides (14 entries)

These guides are downloaded from Autodesk CloudHelp by the scraper.

```python
WEB_GUIDES: dict[str, str] = {
    "AutoCAD-Customization":        "Customization Guide",
    "AutoCAD-DXF":                  "DXF Reference",
    "AutoCAD-AutoLISP":             "AutoLISP Developer's Guide",
    "AutoCAD-AutoLISP-Reference":   "AutoLISP Functions Reference",
    "AutoCAD-AutoLISP-Tutorials":   "AutoLISP Tutorials",
    "AutoCAD-ActiveX":              "ActiveX Developer's Guide",
    "AutoCAD-ActiveX-Reference":    "ActiveX/VBA Reference",
    "AutoCAD-ActiveX-SSO":          "ActiveX/VBA Shared Reference",
    "AutoCAD-ActiveX-ATO":          "ActiveX Automation Objects",
    "AutoCAD-ActiveX-CAO":          "ActiveX Common Automation Objects",
    "AutoCAD-ActiveX-CSP":          "CAD Standards Plug-ins Guide",
    "AutoCAD-JavaScript":           "JavaScript Developer's Guide",
    "AutoCAD-JavaScript-Reference": "JavaScript API Reference",
    "AutoCAD-Core-Console":         "AutoCAD Core Console",
}
```

| Key | Description | Content Area |
|---|---|---|
| `AutoCAD-Customization` | Customization Guide | UI customization, CUI, menus, toolbars |
| `AutoCAD-DXF` | DXF Reference | Drawing Exchange Format specification |
| `AutoCAD-AutoLISP` | AutoLISP Developer's Guide | AutoLISP programming language guide |
| `AutoCAD-AutoLISP-Reference` | AutoLISP Functions Reference | Complete AutoLISP function reference |
| `AutoCAD-AutoLISP-Tutorials` | AutoLISP Tutorials | Step-by-step AutoLISP tutorials |
| `AutoCAD-ActiveX` | ActiveX Developer's Guide | ActiveX/COM automation guide |
| `AutoCAD-ActiveX-Reference` | ActiveX/VBA Reference | ActiveX object model reference |
| `AutoCAD-ActiveX-SSO` | ActiveX/VBA Shared Reference | Shared ActiveX/VBA objects |
| `AutoCAD-ActiveX-ATO` | ActiveX Automation Objects | Automation type objects |
| `AutoCAD-ActiveX-CAO` | ActiveX Common Automation Objects | Common automation objects |
| `AutoCAD-ActiveX-CSP` | CAD Standards Plug-ins Guide | Standards checker plug-in API |
| `AutoCAD-JavaScript` | JavaScript Developer's Guide | JavaScript API guide |
| `AutoCAD-JavaScript-Reference` | JavaScript API Reference | JavaScript API reference |
| `AutoCAD-Core-Console` | AutoCAD Core Console | Headless AutoCAD operations |

### `ALL_GUIDES` -- Combined Dictionary (22 entries)

```python
ALL_GUIDES: dict[str, str] = {**GUIDES, **WEB_GUIDES}
```

This is the union of `GUIDES` and `WEB_GUIDES`, used by the MCP server's `list_guides`
tool and for validation in the other tools.

---

## Web Scraper URLs

| Constant | Value |
|---|---|
| `TOC_URL` | `https://help.autodesk.com/view/OARX/2026/ENU/data/toctree.json` |
| `CLOUDHELP_BASE` | `https://help.autodesk.com` |

The scraper fetches `TOC_URL` to discover all documentation page URLs, then constructs
absolute URLs by prepending `CLOUDHELP_BASE` to relative paths found in the TOC JSON.

---

## Embedding Model Configuration

| Property | Value |
|---|---|
| Default model | `all-MiniLM-L6-v2` |
| Env variable | `OARX_EMBEDDING_MODEL` |
| Vector dimension | 384 |
| Max sequence length | 256 tokens |
| Wrapper class | `chromadb.utils.embedding_functions.SentenceTransformerEmbeddingFunction` |

The model is used in two places:

1. **Indexer** -- to generate embeddings for each text chunk during indexing.
2. **Server** -- to generate query embeddings at search time.

Both components instantiate the model using the same `Settings.embedding_model` value,
ensuring consistency between stored vectors and query vectors.

> **Warning:** Changing the embedding model after indexing will cause search results to
> be meaningless. If you change `OARX_EMBEDDING_MODEL`, you **must** re-run the indexer
> to regenerate all stored embeddings.

### Alternative Models

Any model compatible with `sentence-transformers` can be used. Some options:

| Model | Dimensions | Size | Notes |
|---|---|---|---|
| `all-MiniLM-L6-v2` | 384 | 80 MB | Default; fast, good quality |
| `all-MiniLM-L12-v2` | 384 | 120 MB | Slightly better quality, slower |
| `all-mpnet-base-v2` | 768 | 420 MB | Higher quality, larger index |
| `paraphrase-MiniLM-L6-v2` | 384 | 80 MB | Optimized for paraphrase detection |

---

## Chunk Size Tuning

| Parameter | Default | Env Variable | Typical Range |
|---|---|---|---|
| `chunk_size` | `800` | `OARX_CHUNK_SIZE` | 400 -- 1500 |
| `chunk_overlap` | `200` | `OARX_CHUNK_OVERLAP` | 50 -- 400 |

### How Chunking Works

The `chunk_text()` function uses a character-based sliding window:

1. Starting at position 0, take up to `chunk_size` characters.
2. If the chunk ends mid-word, back up to the last space character within the window.
3. Advance the start position by `chunk_size - chunk_overlap` characters.
4. Repeat until the end of the text.

```
Text:     |==========|==========|==========|==========|
Chunk 1:  |==================|
Chunk 2:           |==================|
Chunk 3:                    |==================|
                   ← overlap →
```

### Tuning Guidelines

| Goal | chunk_size | chunk_overlap | Trade-off |
|---|---|---|---|
| More precise results | 400 -- 600 | 100 -- 150 | More chunks, larger index, finer granularity |
| Broader context | 1000 -- 1500 | 200 -- 400 | Fewer chunks, smaller index, more context per result |
| Balance (default) | 800 | 200 | Good for API reference + narrative docs |

> **Note:** After changing chunk parameters, you must re-run the indexer to rebuild the
> ChromaDB collection.

---

## ChromaDB Storage

### Paths

| Purpose | Path |
|---|---|
| Database root | `{data_dir}/chromadb/` |
| Extracted HTML files | `{data_dir}/extracted/` |

### Collection Configuration

| Property | Value |
|---|---|
| Collection name | `oarx_docs` |
| Distance metric | `cosine` (set via `hnsw:space`) |
| Index type | HNSW (default ChromaDB index) |

### Metadata Schema

Each document in the collection has the following metadata fields:

| Field | Type | Description | Example |
|---|---|---|---|
| `guide` | `str` | Guide key from `ALL_GUIDES` | `"arxref"` |
| `title` | `str` | Page title extracted from `<title>` tag | `"AcDbLine Class"` |
| `source_file` | `str` | Original HTML filename | `"AcDbLine.htm"` |

### Document ID Format

```
{guide_name}:{file_stem}:{chunk_index}
```

Examples:

```
arxref:AcDbLine:0
arxref:AcDbLine:1
AutoCAD-AutoLISP:GUID-AAA:0
```

---

## Container Volume Mounts

### Indexer Service

| Host Path | Container Path | Mode | Purpose |
|---|---|---|---|
| `./data` | `/app/data` | read-write | ChromaDB database + extracted HTML |
| SDK docs directory | `/docs` | read-only | CHM files from ObjectARX SDK |

### Server Service

| Host Path | Container Path | Mode | Purpose |
|---|---|---|---|
| `./data` | `/app/data` | read-only | Pre-built ChromaDB database |

### Container Environment Variables

| Variable | Indexer | Server |
|---|---|---|
| `OARX_CHM_DIR` | `/docs` | *(not needed)* |
| `OARX_DATA_DIR` | `/app/data` | `/app/data` |

These are set in `compose.yaml` and match the container-internal defaults in the
`Settings` dataclass, so they only need to be explicitly set when the mount points
differ from the defaults.

---

## Full Configuration Example

### Native (development)

```bash
export OARX_CHM_DIR="D:\Downloads\objectarx\CDROM1\docs"
export OARX_DATA_DIR="./data"
export OARX_EMBEDDING_MODEL="all-MiniLM-L6-v2"
export OARX_CHUNK_SIZE="800"
export OARX_CHUNK_OVERLAP="200"
```

### Container (compose.yaml)

```yaml
services:
  indexer:
    environment:
      - OARX_CHM_DIR=/docs
      - OARX_DATA_DIR=/app/data
    volumes:
      - ./data:/app/data
      - /path/to/sdk/docs:/docs:ro

  server:
    environment:
      - OARX_DATA_DIR=/app/data
    volumes:
      - ./data:/app/data:ro
```

### Claude Code (MCP config)

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "/path/to/mcp/oarx-docs-mcp",
        "python", "-m", "oarx_docs_mcp"
      ],
      "env": {
        "OARX_DATA_DIR": "/path/to/mcp/oarx-docs-mcp/data"
      }
    }
  }
}
```
