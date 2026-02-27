"""Indexer: CHM -> HTML -> chunks -> ChromaDB."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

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
