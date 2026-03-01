# Installation

This guide covers installing and running **oarx-docs-mcp** natively or in a container,
and integrating it with Claude Code or Claude Desktop.

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | >= 3.13 | Required for native setup |
| [uv](https://docs.astral.sh/uv/) | latest | Python package manager |
| 7-Zip | any | Windows: [7-Zip](https://www.7-zip.org/); Linux: `p7zip-full` |
| ObjectARX 2026 SDK | -- | Optional; needed only for CHM guide files |
| Podman or Docker | any | Optional; needed only for container setup |

### 7-Zip Installation

<details>
<summary>Windows</summary>

Download and install from <https://www.7-zip.org/>. The default install path
(`C:\Program Files\7-Zip\7z.exe`) is auto-detected by the application.

Alternatively, install via a package manager:

```powershell
# winget
winget install 7zip.7zip

# scoop
scoop install 7zip
```

</details>

<details>
<summary>Linux (Debian/Ubuntu)</summary>

```bash
sudo apt-get update && sudo apt-get install -y p7zip-full
```

</details>

<details>
<summary>Linux (Fedora/RHEL)</summary>

```bash
sudo dnf install -y p7zip p7zip-plugins
```

</details>

### ObjectARX 2026 SDK (Optional)

The CHM documentation files are included in the ObjectARX 2026 SDK download from
Autodesk. After installation, the CHM files are typically located at:

```
<SDK install path>/CDROM1/docs/
```

The eight `.chm` files in that directory (`arxref.chm`, `arxmgd.chm`, etc.) are the
input for the CHM indexing path. If you do not have the SDK, you can still use the
14 web-based guides that are downloaded automatically by the scraper.

---

## Quick Start (Native)

### 1. Install Dependencies

```bash
cd mcp/oarx-docs-mcp
uv sync
```

This installs all runtime and development dependencies into a local `.venv`.

### 2. Download Web Documentation

```bash
uv run python -m oarx_docs_mcp.scraper
```

This fetches the table-of-contents from Autodesk CloudHelp and downloads approximately
2,900 HTML pages for the 14 web-based guide sets. Downloaded files are stored in
`data/extracted/`.

> **Note:** The scraper skips files that have already been downloaded, so it is safe to
> run multiple times. On a fast connection the initial download takes 5--10 minutes.

### 3. Index CHM Files (Optional)

If you have the ObjectARX 2026 SDK, set the `OARX_CHM_DIR` environment variable to
point to the directory containing the `.chm` files:

```bash
# Windows (PowerShell)
$env:OARX_CHM_DIR = "D:\Downloads\objectarx\CDROM1\docs"

# Linux / macOS
export OARX_CHM_DIR="/path/to/objectarx/docs"
```

### 4. Run the Indexer

```bash
uv run python -m oarx_docs_mcp.indexer
```

The indexer processes all available HTML files (both CHM-extracted and web-downloaded),
generates embeddings, and stores everything in ChromaDB at `data/chromadb/`.

> **Note:** First-time indexing takes approximately 10--30 minutes depending on CPU
> speed and the number of guides available. Subsequent runs recreate the collection from
> scratch.

### 5. Verify the Server Starts

```bash
uv run python -m oarx_docs_mcp
```

The server starts and waits for MCP messages on stdin. Press `Ctrl+C` to stop it.

---

## Container Setup

The project ships with a `Containerfile` and `compose.yaml` for Podman (or Docker).

### 1. Build the Image

```bash
cd mcp/oarx-docs-mcp
podman-compose build
```

### 2. Run the Scraper (Host)

The scraper should be run on the host (or in a separate step) before container indexing,
because it populates `data/extracted/` with web documentation:

```bash
uv run python -m oarx_docs_mcp.scraper
```

### 3. Run the Indexer

```bash
podman-compose --profile indexer up indexer
```

This starts the indexer service, which:

- Bind-mounts the ObjectARX SDK docs directory to `/docs` (read-only)
- Mounts `./data` to `/app/data` (read-write)
- Runs the indexing pipeline, then exits

> **Note:** Edit the `source:` path under the indexer `volumes:` section in
> `compose.yaml` to point to your local ObjectARX SDK docs directory.

### 4. Run the Server

```bash
podman-compose up server
```

The server starts with `stdin_open: true` and mounts `./data` in read-only mode.

---

## Claude Code Integration

Add the following to your `~/.claude.json` (or project-level `.claude.json`):

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "/absolute/path/to/mcp/oarx-docs-mcp",
        "python", "-m", "oarx_docs_mcp"
      ],
      "env": {
        "OARX_DATA_DIR": "/absolute/path/to/mcp/oarx-docs-mcp/data"
      }
    }
  }
}
```

<details>
<summary>Windows example</summary>

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "C:/Users/user/CAD-2/mcp/oarx-docs-mcp",
        "python", "-m", "oarx_docs_mcp"
      ],
      "env": {
        "OARX_DATA_DIR": "C:/Users/user/CAD-2/mcp/oarx-docs-mcp/data"
      }
    }
  }
}
```

</details>

After saving, restart Claude Code. The server will start automatically when a tool call
is made.

---

## Claude Desktop Integration

Add the following to Claude Desktop's MCP configuration file:

- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "oarx-docs": {
      "command": "uv",
      "args": [
        "run",
        "--directory", "/absolute/path/to/mcp/oarx-docs-mcp",
        "python", "-m", "oarx_docs_mcp"
      ],
      "env": {
        "OARX_DATA_DIR": "/absolute/path/to/mcp/oarx-docs-mcp/data"
      }
    }
  }
}
```

Restart Claude Desktop to pick up the new configuration.

---

## Environment Variables

All settings can be overridden with environment variables.

| Variable | Default | Description |
|---|---|---|
| `OARX_CHM_DIR` | `/docs` | Directory containing `.chm` files from the ObjectARX SDK |
| `OARX_DATA_DIR` | `/app/data` | Root data directory; ChromaDB and extracted files are stored under this path |
| `OARX_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-transformer model name (from Hugging Face Hub) |
| `OARX_CHUNK_SIZE` | `800` | Maximum chunk size in characters |
| `OARX_CHUNK_OVERLAP` | `200` | Overlap between consecutive chunks in characters |
| `OARX_7Z_PATH` | *(auto-detected)* | Explicit path to the `7z` executable |

> **Note:** When running natively (not in a container), you should set `OARX_DATA_DIR`
> to point to the project's `data/` directory. The container defaults (`/docs` and
> `/app/data`) are designed for the Containerfile.

---

## Troubleshooting

See [troubleshooting.md](troubleshooting.md) for common issues and solutions.
