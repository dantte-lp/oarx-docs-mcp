"""Configuration for oarx-docs-mcp."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path


def _default_7z_path() -> str:
    """Find 7z executable: check env, then PATH, then common Windows location."""
    env_val = os.environ.get("OARX_7Z_PATH")
    if env_val:
        return env_val
    found = shutil.which("7z")
    if found:
        return found
    # Common Windows install path
    win_path = Path("C:/Program Files/7-Zip/7z.exe")
    if win_path.exists():
        return str(win_path)
    return "7z"


@dataclass
class Settings:
    """Application settings, configurable via environment variables."""

    chm_dir: Path = field(default_factory=lambda: Path(os.environ.get("OARX_CHM_DIR", "/docs")))
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("OARX_DATA_DIR", "/app/data")))
    embedding_model: str = field(default_factory=lambda: os.environ.get("OARX_EMBEDDING_MODEL", "all-MiniLM-L6-v2"))
    chunk_size: int = field(default_factory=lambda: int(os.environ.get("OARX_CHUNK_SIZE", "800")))
    chunk_overlap: int = field(default_factory=lambda: int(os.environ.get("OARX_CHUNK_OVERLAP", "200")))
    seven_zip_path: str = field(default_factory=_default_7z_path)

    @property
    def chromadb_dir(self) -> Path:
        return self.data_dir / "chromadb"

    @property
    def extract_dir(self) -> Path:
        return self.data_dir / "extracted"


GUIDES: dict[str, str] = {
    "arxref": "ObjectARX C++ Reference",
    "arxmgd": "Managed .NET Reference",
    "arxdev": "ObjectARX Developer's Guide",
    "arxmgd_dev": "Managed .NET Developer's Guide",
    "arxiop": "Interoperability Guide",
    "arxmgr": "Migration Guide",
    "arxdoc": "Documentation Index",
    "readarx": "Readme",
}
