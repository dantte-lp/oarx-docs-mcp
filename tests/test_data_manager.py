"""Tests for data_manager module."""

from pathlib import Path
from unittest.mock import PropertyMock, patch

import pytest

from oarx_docs_mcp.config import Settings
from oarx_docs_mcp.data_manager import DataManager


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data", db_source="github", db_version="0.1.0")


@pytest.fixture
def manager(settings: Settings) -> DataManager:
    return DataManager(settings)


def test_cache_dir_uses_platformdirs(manager: DataManager) -> None:
    cache_dir = manager.cache_dir
    assert "oarx-docs-mcp" in str(cache_dir)


def test_database_exists_returns_path(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    settings = Settings(data_dir=tmp_path / "data", db_source="github", db_version="0.1.0")
    mgr = DataManager(settings)

    db_dir = cache_dir / "v0.1.0"
    chromadb_dir = db_dir / "chromadb"
    chromadb_dir.mkdir(parents=True)
    (chromadb_dir / "chroma.sqlite3").touch()
    (db_dir / "bm25_index.pkl").touch()

    with patch.object(type(mgr), "cache_dir", new_callable=PropertyMock, return_value=cache_dir):
        result = mgr.ensure_database()
    assert result == db_dir
    assert result.exists()


def test_github_download_url(manager: DataManager) -> None:
    url = manager._github_asset_url("chroma-db-v0.1.0.tar.zst")
    assert url == "https://github.com/dantte-lp/oarx-docs-mcp/releases/download/v0.1.0/chroma-db-v0.1.0.tar.zst"


def test_local_source_uses_data_dir(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    chromadb_dir = data_dir / "chromadb"
    chromadb_dir.mkdir(parents=True)
    (chromadb_dir / "chroma.sqlite3").touch()
    (data_dir / "bm25_index.pkl").touch()

    settings = Settings(data_dir=data_dir, db_source="local")
    mgr = DataManager(settings)
    result = mgr.ensure_database()
    assert result == data_dir


def test_local_source_missing_raises(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "nonexistent", db_source="local")
    mgr = DataManager(settings)
    with pytest.raises(FileNotFoundError, match="Local database not found"):
        mgr.ensure_database()


def test_huggingface_source_without_package(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", db_source="huggingface")
    mgr = DataManager(settings)
    # Mock huggingface_hub as not installed
    with patch.dict("sys.modules", {"huggingface_hub": None}):
        with pytest.raises(ImportError, match="huggingface-hub not installed"):
            mgr.ensure_database()


def test_is_valid_cache_incomplete(tmp_path: Path) -> None:
    db_dir = tmp_path / "cache" / "v0.1.0"
    db_dir.mkdir(parents=True)
    # Only chromadb dir, no bm25 — should be invalid
    (db_dir / "chromadb").mkdir()
    settings = Settings(data_dir=tmp_path / "data", db_source="github", db_version="0.1.0")
    mgr = DataManager(settings)
    assert not mgr._is_valid_cache(db_dir)


def test_is_valid_cache_complete(tmp_path: Path) -> None:
    db_dir = tmp_path / "cache" / "v0.1.0"
    chromadb_dir = db_dir / "chromadb"
    chromadb_dir.mkdir(parents=True)
    (chromadb_dir / "chroma.sqlite3").touch()
    (db_dir / "bm25_index.pkl").touch()
    settings = Settings(data_dir=tmp_path / "data", db_source="github", db_version="0.1.0")
    mgr = DataManager(settings)
    assert mgr._is_valid_cache(db_dir)
