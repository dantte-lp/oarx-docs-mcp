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
    embedding_model: str = field(default_factory=lambda: os.environ.get("OARX_EMBEDDING_MODEL", "BAAI/bge-m3"))
    chunk_size: int = field(default_factory=lambda: int(os.environ.get("OARX_CHUNK_SIZE", "800")))
    chunk_overlap: int = field(default_factory=lambda: int(os.environ.get("OARX_CHUNK_OVERLAP", "200")))
    seven_zip_path: str = field(default_factory=_default_7z_path)
    reranker_model: str = field(
        default_factory=lambda: os.environ.get("OARX_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
    )
    bm25_index_path: str = field(default_factory=lambda: os.environ.get("OARX_BM25_INDEX", ""))
    db_source: str = field(default_factory=lambda: os.environ.get("OARX_DB_SOURCE", "github"))
    db_version: str = field(default_factory=lambda: os.environ.get("OARX_DB_VERSION", "0.1.0"))
    github_repo: str = field(default_factory=lambda: os.environ.get("OARX_GITHUB_REPO", "dantte-lp/oarx-docs-mcp"))

    @property
    def chromadb_dir(self) -> Path:
        return self.data_dir / "chromadb"

    @property
    def extract_dir(self) -> Path:
        return self.data_dir / "extracted"

    @property
    def bm25_path(self) -> Path:
        if self.bm25_index_path:
            return Path(self.bm25_index_path)
        return self.data_dir / "bm25_index.pkl"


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

TOC_URL = "https://help.autodesk.com/view/OARX/2026/ENU/data/toctree.json"
CLOUDHELP_BASE = "https://help.autodesk.com"

WEB_GUIDES: dict[str, str] = {
    "AutoCAD-Customization": "Customization Guide",
    "AutoCAD-DXF": "DXF Reference",
    "AutoCAD-AutoLISP": "AutoLISP Developer's Guide",
    "AutoCAD-AutoLISP-Reference": "AutoLISP Functions Reference",
    "AutoCAD-AutoLISP-Tutorials": "AutoLISP Tutorials",
    "AutoCAD-ActiveX": "ActiveX Developer's Guide",
    "AutoCAD-ActiveX-Reference": "ActiveX/VBA Reference",
    "AutoCAD-ActiveX-SSO": "ActiveX/VBA Shared Reference",
    "AutoCAD-ActiveX-ATO": "ActiveX Automation Objects",
    "AutoCAD-ActiveX-CAO": "ActiveX Common Automation Objects",
    "AutoCAD-ActiveX-CSP": "CAD Standards Plug-ins Guide",
    "AutoCAD-JavaScript": "JavaScript Developer's Guide",
    "AutoCAD-JavaScript-Reference": "JavaScript API Reference",
    "AutoCAD-Core-Console": "AutoCAD Core Console",
}

ACD_TOC_URL = "https://help.autodesk.com/view/ACD/2026/ENU/data/toctree.json"

ACD_GUIDES: dict[str, str] = {
    "AutoCAD-Core": "AutoCAD Core Help",
    "AutoCAD-GettingStarted": "AutoCAD Getting Started",
    "AutoCAD-WhatsNew": "AutoCAD What's New",
    "AutoCAD-OnBoarding": "AutoCAD Onboarding",
    "AutoCAD-DidYouKnow": "AutoCAD Tips & Tricks",
    "AutoCAD-Platform": "AutoCAD Platform Guide",
    "AutoCAD-Installation-Header": "AutoCAD Installation Guide",
}

OFFLINE_HELP_DIR = Path(
    os.environ.get(
        "OARX_OFFLINE_HELP_DIR",
        "C:/Program Files/Autodesk/Offline Help for AutoCAD 2026 - English/Help",
    )
)

OFFLINE_WRAPPED_DIR = "wrapped-filesACD"

OFFLINE_CHM_GUIDES: dict[str, str] = {
    "AdRefMan": "AutoCAD Reference Manual",
    "acetutil": "ACETUTIL Express Tools Reference",
    "ole_err": "OLE Error Reference",
}

ALL_GUIDES: dict[str, str] = {
    **GUIDES,
    **WEB_GUIDES,
    **ACD_GUIDES,
    "ACD-Offline": "AutoCAD 2026 Offline Help",
    **{f"offline-{k}": v for k, v in OFFLINE_CHM_GUIDES.items()},
}
