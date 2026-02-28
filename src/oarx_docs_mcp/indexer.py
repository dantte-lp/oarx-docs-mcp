"""Indexer: CHM/web HTML -> chunks -> ChromaDB."""

from __future__ import annotations

import contextlib
import subprocess
from typing import TYPE_CHECKING, Any

import chromadb
from bs4 import BeautifulSoup
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from oarx_docs_mcp.config import ACD_GUIDES, GUIDES, WEB_GUIDES, Settings

if TYPE_CHECKING:
    from pathlib import Path

    from chromadb.api.types import Metadata


def extract_chm(chm_path: Path, output_dir: Path, seven_zip_path: str = "7z") -> Path:
    """Extract a CHM file to HTML using 7z."""
    if not chm_path.exists():
        raise FileNotFoundError(f"CHM file not found: {chm_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [seven_zip_path, "x", "-y", f"-o{output_dir}", str(chm_path)],
        check=True,
        capture_output=True,
    )
    return output_dir


def parse_html_file(path: Path) -> dict[str, Any] | None:
    """Parse an HTML file and extract title, text content, and metadata."""
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    soup = BeautifulSoup(content, "lxml")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else path.stem

    for tag in soup(["script", "style", "nav"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)

    return {
        "title": title,
        "text": text,
        "path": str(path),
    }


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 200) -> list[str]:
    """Split text into overlapping chunks by character count."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size

        if end < len(text):
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        start += max(1, chunk_size - overlap)

    return chunks


def index_guide(
    guide_dir: Path,
    guide_name: str,
    collection: chromadb.Collection,
    chunk_size: int = 800,
    chunk_overlap: int = 200,
) -> int:
    """Index all HTML files from an extracted guide directory into ChromaDB.

    Returns the number of chunks indexed.
    """
    htm_files = sorted(guide_dir.rglob("*.htm")) + sorted(guide_dir.rglob("*.html"))
    total_chunks = 0
    batch_ids: list[str] = []
    batch_docs: list[str] = []
    batch_meta: list[Metadata] = []

    for htm_file in htm_files:
        parsed = parse_html_file(htm_file)
        if parsed is None or len(parsed["text"]) < 50:
            continue

        chunks = chunk_text(parsed["text"], chunk_size=chunk_size, overlap=chunk_overlap)

        for i, chunk in enumerate(chunks):
            doc_id = f"{guide_name}:{htm_file.stem}:{i}"
            batch_ids.append(doc_id)
            batch_docs.append(chunk)
            batch_meta.append(
                {
                    "guide": guide_name,
                    "title": parsed["title"],
                    "source_file": htm_file.name,
                }
            )
            total_chunks += 1

            # Batch insert every 500 chunks
            if len(batch_ids) >= 500:
                collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)
                batch_ids, batch_docs, batch_meta = [], [], []

    # Final batch
    if batch_ids:
        collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)

    return total_chunks


def run_indexer(settings: Settings | None = None) -> None:
    """Run the full indexing pipeline: extract CHMs -> parse -> store in ChromaDB."""
    if settings is None:
        settings = Settings()

    settings.extract_dir.mkdir(parents=True, exist_ok=True)
    settings.chromadb_dir.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(settings.chromadb_dir))
    embedding_fn = SentenceTransformerEmbeddingFunction(model_name=settings.embedding_model)

    with contextlib.suppress(ValueError, chromadb.errors.NotFoundError):
        client.delete_collection("oarx_docs")
    collection = client.create_collection(
        name="oarx_docs",
        metadata={"hnsw:space": "cosine"},
        embedding_function=embedding_fn,  # type: ignore[arg-type]
    )

    total = 0

    # Index CHM-extracted guides
    for chm_name in GUIDES:
        chm_path = settings.chm_dir / f"{chm_name}.chm"
        if not chm_path.exists():
            print(f"Skipping {chm_name}: {chm_path} not found")
            continue

        guide_dir = settings.extract_dir / chm_name
        if not guide_dir.exists():
            print(f"Extracting {chm_name}...")
            extract_chm(chm_path, guide_dir, settings.seven_zip_path)

        print(f"Indexing {chm_name}...")
        count = index_guide(guide_dir, chm_name, collection, settings.chunk_size, settings.chunk_overlap)
        print(f"  {count} chunks indexed")
        total += count

    # Index web-downloaded guides
    for web_name in WEB_GUIDES:
        guide_dir = settings.extract_dir / web_name
        if not guide_dir.exists():
            print(f"Skipping {web_name}: not downloaded (run scraper first)")
            continue

        htm_count = sum(1 for _ in guide_dir.rglob("*.htm")) + sum(1 for _ in guide_dir.rglob("*.html"))
        if htm_count == 0:
            print(f"Skipping {web_name}: no HTML files found")
            continue

        print(f"Indexing {web_name}...")
        count = index_guide(guide_dir, web_name, collection, settings.chunk_size, settings.chunk_overlap)
        print(f"  {count} chunks indexed")
        total += count

    # Index ACD (AutoCAD Help) guides
    for acd_name in ACD_GUIDES:
        guide_dir = settings.extract_dir / acd_name
        if not guide_dir.exists():
            print(f"Skipping {acd_name}: not downloaded (run scraper first)")
            continue

        htm_count = sum(1 for _ in guide_dir.rglob("*.htm")) + sum(1 for _ in guide_dir.rglob("*.html"))
        if htm_count == 0:
            print(f"Skipping {acd_name}: no HTML files found")
            continue

        print(f"Indexing {acd_name}...")
        count = index_guide(guide_dir, acd_name, collection, settings.chunk_size, settings.chunk_overlap)
        print(f"  {count} chunks indexed")
        total += count

    print(f"\nDone! Total: {total} chunks in ChromaDB at {settings.chromadb_dir}")


if __name__ == "__main__":
    run_indexer()
