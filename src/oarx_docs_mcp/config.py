"""Configuration for oarx-docs-mcp."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Settings:
    """Application settings, configurable via environment variables."""

    chm_dir: Path = field(default_factory=lambda: Path(os.environ.get("OARX_CHM_DIR", "/docs")))
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("OARX_DATA_DIR", "/app/data")))
    embedding_model: str = field(default_factory=lambda: os.environ.get("OARX_EMBEDDING_MODEL", "all-MiniLM-L6-v2"))
    chunk_size: int = field(default_factory=lambda: int(os.environ.get("OARX_CHUNK_SIZE", "800")))
    chunk_overlap: int = field(default_factory=lambda: int(os.environ.get("OARX_CHUNK_OVERLAP", "200")))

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
