"""Indexer: CHM -> HTML -> chunks -> ChromaDB."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING, Any

from bs4 import BeautifulSoup

if TYPE_CHECKING:
    from pathlib import Path


def extract_chm(chm_path: Path, output_dir: Path) -> Path:
    """Extract a CHM file to HTML using 7z."""
    if not chm_path.exists():
        raise FileNotFoundError(f"CHM file not found: {chm_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["7z", "x", "-y", f"-o{output_dir}", str(chm_path)],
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
