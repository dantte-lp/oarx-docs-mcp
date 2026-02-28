"""Indexer: CHM/web HTML -> chunks -> ChromaDB + BM25."""

from __future__ import annotations

import contextlib
import pickle
import re
import subprocess
from typing import TYPE_CHECKING, Any

import chromadb
from bs4 import BeautifulSoup
from chromadb import Documents, EmbeddingFunction, Embeddings
from rank_bm25 import BM25Okapi

from oarx_docs_mcp.config import (
    ACD_GUIDES,
    GUIDES,
    OFFLINE_CHM_GUIDES,
    OFFLINE_HELP_DIR,
    OFFLINE_WRAPPED_DIR,
    WEB_GUIDES,
    Settings,
)

if TYPE_CHECKING:
    from pathlib import Path

    from chromadb.api.types import Metadata


class BGEM3EmbeddingFunction(EmbeddingFunction[Documents]):
    """ChromaDB embedding function using BGE-M3."""

    def __init__(self, model_name: str = "BAAI/bge-m3") -> None:
        self._model_name = model_name
        self._model: Any = None

    def _get_model(self) -> Any:
        if self._model is None:
            from FlagEmbedding import BGEM3FlagModel

            self._model = BGEM3FlagModel(self._model_name, use_fp16=True)
        return self._model

    def __call__(self, input: Documents) -> Embeddings:
        model = self._get_model()
        result = model.encode(list(input), return_dense=True)
        return result["dense_vecs"].tolist()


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


def parse_html_content(html: str, source: str) -> dict[str, Any] | None:
    """Parse an HTML string and extract title, text, and metadata."""
    soup = BeautifulSoup(html, "lxml")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    for tag in soup(["script", "style", "nav"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)
    if len(text) < 50:
        return None

    metas: dict[str, str] = {}
    for m in soup.find_all("meta"):
        name = m.get("name", "")
        if name:
            metas[name] = m.get("content", "")

    return {
        "title": title,
        "text": text,
        "path": source,
        "topic_type": metas.get("topic-type", ""),
        "book": metas.get("book", ""),
    }


def _extract_sections(html: str) -> list[tuple[str, str]]:
    """Extract (heading, body_text) sections from HTML.

    Splits content at heading boundaries (h1-h4 and Doc-O-Matic Element14/Element99).
    Returns a list of (section_heading, section_text) tuples.
    """
    soup = BeautifulSoup(html, "lxml")

    for tag in soup(["script", "style", "nav"]):
        tag.decompose()

    # Heading selectors: standard h1-h4 + Doc-O-Matic section headers
    heading_tags = {"h1", "h2", "h3", "h4"}
    # Doc-O-Matic uses div.Element14 and div.Element99 as section headers
    doc_o_matic_classes = {"Element14", "Element99"}

    def is_heading(tag: Any) -> bool:
        if tag.name in heading_tags:
            return True
        if tag.name == "div":
            classes = tag.get("class", [])
            return bool(set(classes) & doc_o_matic_classes)
        return False

    # Walk through the body collecting sections
    body = soup.find("body") or soup
    sections: list[tuple[str, str]] = []
    current_heading = ""
    current_parts: list[str] = []

    for element in body.descendants:
        if not hasattr(element, "name") or element.name is None:
            # NavigableString
            continue
        if is_heading(element):
            # Flush previous section
            text = "\n".join(current_parts).strip()
            if text:
                sections.append((current_heading, text))
            current_heading = element.get_text(strip=True)
            current_parts = []
        elif element.name in ("p", "pre", "li", "td", "th", "dt", "dd", "div"):
            # Only collect leaf-level block elements (skip if they contain headings)
            if not element.find(heading_tags) and not element.find(
                "div", class_=lambda c: c and set(c if isinstance(c, list) else [c]) & doc_o_matic_classes
            ):
                txt = element.get_text(separator=" ", strip=True)
                if txt and txt not in "\n".join(current_parts):
                    current_parts.append(txt)

    # Flush last section
    text = "\n".join(current_parts).strip()
    if text:
        sections.append((current_heading, text))

    return sections


def parse_html_sections(html: str, source: str) -> dict[str, Any] | None:
    """Parse HTML and extract structured sections with title and metadata.

    Returns dict with 'title', 'sections' [(heading, text)], 'path', and metadata.
    Falls back to flat text if no sections are found.
    """
    soup = BeautifulSoup(html, "lxml")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    metas: dict[str, str] = {}
    for m in soup.find_all("meta"):
        name = m.get("name", "")
        if name:
            metas[name] = m.get("content", "")

    sections = _extract_sections(html)

    # Calculate total text length
    total_len = sum(len(t) for _, t in sections)
    if total_len < 50:
        return None

    return {
        "title": title,
        "sections": sections,
        "path": source,
        "topic_type": metas.get("topic-type", ""),
        "book": metas.get("book", ""),
    }


def chunk_sections(
    title: str,
    sections: list[tuple[str, str]],
    chunk_size: int = 800,
    overlap: int = 200,
) -> list[str]:
    """Create chunks from structured sections with title prefix.

    Each chunk is prefixed with the page title for embedding context.
    Consecutive small sections are merged until chunk_size is reached.
    Oversized sections are split with char-based fallback.
    """
    if not sections:
        return []

    title_prefix = f"# {title}\n" if title else ""
    prefix_len = len(title_prefix)
    effective_size = chunk_size - prefix_len

    if effective_size < 100:
        title_prefix = ""
        effective_size = chunk_size

    chunks: list[str] = []
    accumulator: list[str] = []
    acc_len = 0

    def flush() -> None:
        nonlocal acc_len
        if accumulator:
            chunks.append(title_prefix + "\n".join(accumulator))
            accumulator.clear()
            acc_len = 0

    for heading, body in sections:
        section_header = f"## {heading}\n" if heading else ""
        section_text = (section_header + body).strip()

        if not section_text:
            continue

        section_len = len(section_text)

        if section_len > effective_size:
            # Flush accumulator first
            flush()
            # Split oversized section
            sub_chunks = chunk_text(body, chunk_size=effective_size - len(section_header), overlap=overlap)
            for sc in sub_chunks:
                chunks.append(title_prefix + section_header + sc)
        elif acc_len + section_len + 1 > effective_size:
            # Adding this section would exceed limit — flush first
            flush()
            accumulator.append(section_text)
            acc_len = section_len
        else:
            accumulator.append(section_text)
            acc_len += section_len + 1  # +1 for newline separator

    flush()

    # Fallback if nothing produced
    if not chunks:
        full_text = "\n".join(f"{h}\n{t}" for h, t in sections)
        return [title_prefix + c for c in chunk_text(full_text, chunk_size=effective_size, overlap=overlap)]

    return chunks


def parse_html_file(path: Path, *, sections: bool = False) -> dict[str, Any] | None:
    """Parse an HTML file and extract title, text content, and metadata."""
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if sections:
        return parse_html_sections(content, str(path))
    return parse_html_content(content, str(path))


def parse_wrapped_js(path: Path, *, sections: bool = False) -> dict[str, Any] | None:
    """Parse a .htm.js wrapped topic file from Autodesk offline help.

    Format: var topic = "...escaped HTML...";
    Optionally followed by a // SIG // signature block.
    """
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    # Strip signature block
    sig_idx = content.find("// SIG //")
    if sig_idx != -1:
        content = content[:sig_idx]

    # Extract HTML from JS wrapper
    match = re.match(r'^var\s+topic\s*=\s*"(.*)";\s*$', content.strip(), re.DOTALL)
    if not match:
        return None

    html = match.group(1)
    html = html.replace('\\"', '"').replace("\\'", "'")
    html = html.replace("\\r\\n", "\n").replace("\\n", "\n")
    html = html.replace("\\t", "\t").replace("\\\\", "\\")

    if sections:
        return parse_html_sections(html, str(path))
    return parse_html_content(html, str(path))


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
    *,
    section_aware: bool = True,
) -> int:
    """Index all HTML files from an extracted guide directory into ChromaDB.

    When section_aware=True, splits content at HTML heading boundaries and
    prepends the page title to each chunk for better embedding context.

    Returns the number of chunks indexed.
    """
    htm_files = sorted(guide_dir.rglob("*.htm")) + sorted(guide_dir.rglob("*.html"))
    total_chunks = 0
    batch_ids: list[str] = []
    batch_docs: list[str] = []
    batch_meta: list[Metadata] = []

    for htm_file in htm_files:
        if section_aware:
            parsed = parse_html_file(htm_file, sections=True)
            if parsed is None:
                continue
            chunks = chunk_sections(
                parsed["title"], parsed["sections"],
                chunk_size=chunk_size, overlap=chunk_overlap,
            )
        else:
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
                    "topic_type": parsed.get("topic_type", ""),
                    "book": parsed.get("book", ""),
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


def index_offline_help(
    offline_dir: Path,
    wrapped_subdir: str,
    collection: chromadb.Collection,
    chunk_size: int = 800,
    chunk_overlap: int = 200,
    *,
    section_aware: bool = True,
) -> int:
    """Index AutoCAD 2026 Offline Help wrapped .htm.js files.

    Returns the number of chunks indexed.
    """
    wrapped_dir = offline_dir / wrapped_subdir
    if not wrapped_dir.exists():
        print(f"Skipping offline help: {wrapped_dir} not found")
        return 0

    js_files = sorted(wrapped_dir.glob("*.htm.js"))
    total_chunks = 0
    batch_ids: list[str] = []
    batch_docs: list[str] = []
    batch_meta: list[Metadata] = []

    for js_file in js_files:
        if section_aware:
            parsed = parse_wrapped_js(js_file, sections=True)
            if parsed is None:
                continue
            chunks = chunk_sections(
                parsed["title"], parsed["sections"],
                chunk_size=chunk_size, overlap=chunk_overlap,
            )
        else:
            parsed = parse_wrapped_js(js_file)
            if parsed is None:
                continue
            chunks = chunk_text(parsed["text"], chunk_size=chunk_size, overlap=chunk_overlap)

        for i, chunk in enumerate(chunks):
            doc_id = f"ACD-Offline:{js_file.stem}:{i}"
            batch_ids.append(doc_id)
            batch_docs.append(chunk)
            batch_meta.append(
                {
                    "guide": "ACD-Offline",
                    "title": parsed["title"],
                    "source_file": js_file.name,
                    "topic_type": parsed.get("topic_type", ""),
                    "book": parsed.get("book", ""),
                }
            )
            total_chunks += 1

            if len(batch_ids) >= 500:
                collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)
                batch_ids, batch_docs, batch_meta = [], [], []

    if batch_ids:
        collection.add(ids=batch_ids, documents=batch_docs, metadatas=batch_meta)

    return total_chunks


def build_bm25_index(collection: chromadb.Collection, bm25_path: Path) -> None:
    """Build a BM25 index from all documents in the ChromaDB collection and save to disk."""
    print("Building BM25 index...")
    # Fetch all documents from the collection
    all_data = collection.get(include=["documents"])
    doc_ids: list[str] = list(all_data["ids"])
    documents: list[str] = list(all_data["documents"]) if all_data["documents"] else []

    if not documents:
        print("  No documents found, skipping BM25 index")
        return

    # Tokenize documents for BM25
    tokenized = [doc.lower().split() for doc in documents]
    bm25 = BM25Okapi(tokenized)

    # Save BM25 index
    bm25_path.parent.mkdir(parents=True, exist_ok=True)
    with bm25_path.open("wb") as f:
        pickle.dump({"bm25": bm25, "doc_ids": doc_ids}, f)

    print(f"  BM25 index saved: {len(doc_ids)} documents -> {bm25_path}")


def run_indexer(settings: Settings | None = None) -> None:
    """Run the full indexing pipeline: extract CHMs -> parse -> store in ChromaDB."""
    if settings is None:
        settings = Settings()

    settings.extract_dir.mkdir(parents=True, exist_ok=True)
    settings.chromadb_dir.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(settings.chromadb_dir))
    embedding_fn = BGEM3EmbeddingFunction(model_name=settings.embedding_model)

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
        guide_dir = settings.extract_dir / chm_name
        if not guide_dir.exists():
            chm_path = settings.chm_dir / f"{chm_name}.chm"
            if not chm_path.exists():
                print(f"Skipping {chm_name}: {chm_path} not found and no extracted dir")
                continue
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

    # Index AutoCAD 2026 Offline Help (wrapped JS files)
    if OFFLINE_HELP_DIR.exists():
        print(f"Indexing AutoCAD 2026 Offline Help from {OFFLINE_HELP_DIR}...")
        count = index_offline_help(
            OFFLINE_HELP_DIR, OFFLINE_WRAPPED_DIR, collection, settings.chunk_size, settings.chunk_overlap
        )
        print(f"  {count} chunks indexed")
        total += count

        # Index CHM files from offline help
        for chm_name in OFFLINE_CHM_GUIDES:
            chm_path = OFFLINE_HELP_DIR / f"{chm_name}.chm"
            if not chm_path.exists():
                print(f"Skipping offline CHM {chm_name}: not found")
                continue
            guide_dir = settings.extract_dir / f"offline-{chm_name}"
            if not guide_dir.exists():
                print(f"Extracting offline CHM {chm_name}...")
                extract_chm(chm_path, guide_dir, settings.seven_zip_path)
            print(f"Indexing offline-{chm_name}...")
            count = index_guide(
                guide_dir, f"offline-{chm_name}", collection, settings.chunk_size, settings.chunk_overlap
            )
            print(f"  {count} chunks indexed")
            total += count
    else:
        print(f"Skipping offline help: {OFFLINE_HELP_DIR} not found")

    print(f"\nDone! Total: {total} chunks in ChromaDB at {settings.chromadb_dir}")

    # Build BM25 index
    build_bm25_index(collection, settings.bm25_path)


if __name__ == "__main__":
    run_indexer()
