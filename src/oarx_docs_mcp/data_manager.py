"""Database auto-download manager.

Supports three sources:
- github (default): Download pre-built DB from GitHub Release assets
- huggingface: Download from HuggingFace Hub dataset
- local: Use existing database at OARX_DATA_DIR
"""

from __future__ import annotations

import io
import logging
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING

import platformdirs
import zstandard

if TYPE_CHECKING:
    from oarx_docs_mcp.config import Settings

logger = logging.getLogger(__name__)


class DataManager:
    """Manages database download, caching, and verification."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def cache_dir(self) -> Path:
        """Platform-appropriate cache directory."""
        return Path(platformdirs.user_cache_dir("oarx-docs-mcp"))

    def ensure_database(self) -> Path:
        """Ensure database is available. Download if needed. Returns data directory."""
        source = self.settings.db_source

        if source == "local":
            return self._ensure_local()
        elif source == "huggingface":
            return self._ensure_huggingface()
        else:
            return self._ensure_github()

    def _ensure_local(self) -> Path:
        """Use database at OARX_DATA_DIR."""
        data_dir = self.settings.data_dir
        if not (data_dir / "chromadb").exists():
            msg = f"Local database not found at {data_dir}. Run the indexer first or set OARX_DB_SOURCE=github."
            raise FileNotFoundError(msg)
        return data_dir

    def _ensure_github(self) -> Path:
        """Download database from GitHub Release if not cached."""
        version = self.settings.db_version
        db_dir = self.cache_dir / f"v{version}"

        if self._is_valid_cache(db_dir):
            logger.info("Using cached database at %s", db_dir)
            return db_dir

        db_dir.mkdir(parents=True, exist_ok=True)

        chroma_asset = f"chroma-db-v{version}.tar.zst"
        chroma_url = self._github_asset_url(chroma_asset)
        self._download_and_extract(chroma_url, db_dir)

        bm25_asset = f"bm25-index-v{version}.pkl.zst"
        bm25_url = self._github_asset_url(bm25_asset)
        self._download_file(bm25_url, db_dir / "bm25_index.pkl")

        logger.info("Database downloaded and extracted to %s", db_dir)
        return db_dir

    def _ensure_huggingface(self) -> Path:
        """Download database from HuggingFace Hub."""
        try:
            from huggingface_hub import hf_hub_download
        except ImportError:
            msg = "huggingface-hub not installed. Install with: uv pip install oarx-docs-mcp[huggingface]"
            raise ImportError(msg) from None

        version = self.settings.db_version
        db_dir = self.cache_dir / f"v{version}"

        if self._is_valid_cache(db_dir):
            logger.info("Using cached database at %s", db_dir)
            return db_dir

        db_dir.mkdir(parents=True, exist_ok=True)

        owner = self.settings.github_repo.split("/")[0]
        repo_id = f"{owner}/oarx-docs-db"
        chroma_path = hf_hub_download(
            repo_id=repo_id,
            filename=f"chroma-db-v{version}.tar.zst",
            repo_type="dataset",
        )
        self._extract_tar_zst(Path(chroma_path), db_dir)

        bm25_path = hf_hub_download(
            repo_id=repo_id,
            filename=f"bm25-index-v{version}.pkl.zst",
            repo_type="dataset",
        )
        self._decompress_zst(Path(bm25_path), db_dir / "bm25_index.pkl")

        logger.info("Database downloaded from HuggingFace to %s", db_dir)
        return db_dir

    def _is_valid_cache(self, db_dir: Path) -> bool:
        """Check if cached database is complete."""
        return (
            (db_dir / "chromadb").exists()
            and (db_dir / "chromadb" / "chroma.sqlite3").exists()
            and (db_dir / "bm25_index.pkl").exists()
        )

    def _github_asset_url(self, asset_name: str) -> str:
        """Build GitHub release asset download URL."""
        repo = self.settings.github_repo
        version = self.settings.db_version
        return f"https://github.com/{repo}/releases/download/v{version}/{asset_name}"

    def _download_and_extract(self, url: str, target_dir: Path) -> None:
        """Download a .tar.zst file and extract to target_dir."""
        import httpx
        from rich.progress import Progress

        logger.info("Downloading %s ...", url)
        with Progress() as progress:
            task = progress.add_task("Downloading database...", total=None)
            with httpx.stream("GET", url, follow_redirects=True, timeout=300) as resp:
                resp.raise_for_status()
                total = int(resp.headers.get("content-length", 0))
                if total:
                    progress.update(task, total=total)
                buffer = io.BytesIO()
                for chunk in resp.iter_bytes(chunk_size=65536):
                    buffer.write(chunk)
                    progress.advance(task, len(chunk))

        buffer.seek(0)
        self._extract_tar_zst_from_bytes(buffer, target_dir)

    def _download_file(self, url: str, target_path: Path) -> None:
        """Download and decompress a .zst file."""
        import httpx
        from rich.progress import Progress

        logger.info("Downloading %s ...", url)
        with Progress() as progress:
            task = progress.add_task("Downloading index...", total=None)
            with httpx.stream("GET", url, follow_redirects=True, timeout=300) as resp:
                resp.raise_for_status()
                total = int(resp.headers.get("content-length", 0))
                if total:
                    progress.update(task, total=total)
                buffer = io.BytesIO()
                for chunk in resp.iter_bytes(chunk_size=65536):
                    buffer.write(chunk)
                    progress.advance(task, len(chunk))

        buffer.seek(0)
        dctx = zstandard.ZstdDecompressor()
        with target_path.open("wb") as f:
            dctx.copy_stream(buffer, f)

    def _extract_tar_zst(self, archive_path: Path, target_dir: Path) -> None:
        """Extract a .tar.zst file to target directory."""
        with archive_path.open("rb") as fh:
            self._extract_tar_zst_from_bytes(fh, target_dir)

    def _extract_tar_zst_from_bytes(self, fh: io.IOBase, target_dir: Path) -> None:
        """Extract tar.zst from a file-like object."""
        dctx = zstandard.ZstdDecompressor()
        with dctx.stream_reader(fh) as reader:
            with tarfile.open(fileobj=reader, mode="r|") as tar:  # type: ignore[arg-type]
                tar.extractall(path=target_dir, filter="data")

    def _decompress_zst(self, src: Path, dst: Path) -> None:
        """Decompress a .zst file."""
        dctx = zstandard.ZstdDecompressor()
        with src.open("rb") as fh, dst.open("wb") as out:
            dctx.copy_stream(fh, out)
