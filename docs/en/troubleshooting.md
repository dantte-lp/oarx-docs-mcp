# Troubleshooting

Common issues and solutions for oarx-docs-mcp.

---

### ChromaDB collection not found

```
chromadb.errors.NotFoundError: Collection oarx_docs not found
```

The indexer has not been run yet, or the `OARX_DATA_DIR` does not point to the directory
containing the ChromaDB database. Run the indexer first:

```bash
uv run python -m oarx_docs_mcp.indexer
```

### 7z not found

```
FileNotFoundError: [Errno 2] No such file or directory: '7z'
```

Install 7-Zip and either add it to your `PATH` or set the `OARX_7Z_PATH` environment
variable:

```bash
export OARX_7Z_PATH="/usr/bin/7z"
```

### CHM files not found -- skipping all guides

```
Skipping arxref: /docs/arxref.chm not found
```

Set `OARX_CHM_DIR` to the directory containing your `.chm` files:

```bash
export OARX_CHM_DIR="D:\Downloads\objectarx\CDROM1\docs"
```

If you do not have the ObjectARX SDK, this is expected. The indexer will still process
any web guides that have been downloaded by the scraper.

### Scraper timeout or connection errors

```
httpx.ConnectTimeout: ...
```

The Autodesk CloudHelp servers may be temporarily unreachable. The scraper skips
already-downloaded files, so you can safely re-run it later:

```bash
uv run python -m oarx_docs_mcp.scraper
```

### Embedding model download fails

On first run, the `all-MiniLM-L6-v2` model (~80 MB) is downloaded from Hugging Face
Hub. If this fails due to network restrictions, you can pre-download the model:

```bash
uv run python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"
```

Or set `HF_HUB_OFFLINE=1` after placing the model files in the Hugging Face cache
directory.

### Server starts but Claude cannot connect

Verify that:

1. The `command` and `args` in your MCP configuration are correct.
2. The `OARX_DATA_DIR` environment variable in the MCP config points to the directory
   containing the `chromadb/` subdirectory.
3. The `uv` executable is on your `PATH` (or use an absolute path in the config).
4. You have restarted Claude Code / Claude Desktop after changing the configuration.

### Permission denied on data directory (containers)

Ensure the `data/` directory is writable by the container user. For the indexer service,
the volume is mounted read-write. For the server service, read-only access is
sufficient.

```bash
# Fix permissions if needed
chmod -R 755 data/
```
