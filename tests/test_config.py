"""Tests for config module."""

from pathlib import Path

import pytest

from oarx_docs_mcp.config import ALL_GUIDES, OFFLINE_CHM_GUIDES, OFFLINE_HELP_DIR, Settings

OARX_ENV_VARS = [
    "OARX_CHM_DIR",
    "OARX_DATA_DIR",
    "OARX_EMBEDDING_MODEL",
    "OARX_CHUNK_SIZE",
    "OARX_CHUNK_OVERLAP",
    "OARX_RERANKER_MODEL",
    "OARX_BM25_INDEX",
]


def test_default_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in OARX_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    settings = Settings()
    assert settings.chm_dir == Path("/docs")
    assert settings.data_dir == Path("/app/data")
    assert settings.chromadb_dir == Path("/app/data/chromadb")
    assert settings.extract_dir == Path("/app/data/extracted")
    assert settings.embedding_model == "BAAI/bge-m3"
    assert settings.chunk_size == 800
    assert settings.chunk_overlap == 200
    assert settings.reranker_model == "BAAI/bge-reranker-v2-m3"
    assert settings.bm25_path == Path("/app/data/bm25_index.pkl")


def test_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OARX_CHM_DIR", "/custom/docs")
    monkeypatch.setenv("OARX_DATA_DIR", "/custom/data")
    monkeypatch.setenv("OARX_CHUNK_SIZE", "500")
    s = Settings()
    assert s.chm_dir == Path("/custom/docs")
    assert s.data_dir == Path("/custom/data")
    assert s.chunk_size == 500


def test_bm25_path_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OARX_BM25_INDEX", "/custom/bm25.pkl")
    s = Settings()
    assert s.bm25_path == Path("/custom/bm25.pkl")


def test_reranker_model_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OARX_RERANKER_MODEL", "custom/reranker")
    s = Settings()
    assert s.reranker_model == "custom/reranker"


def test_offline_help_dir_default() -> None:
    assert "Offline Help" in str(OFFLINE_HELP_DIR)


def test_offline_chm_guides_defined() -> None:
    assert "AdRefMan" in OFFLINE_CHM_GUIDES
    assert "acetutil" in OFFLINE_CHM_GUIDES
    assert "ole_err" in OFFLINE_CHM_GUIDES


def test_all_guides_includes_offline() -> None:
    assert "ACD-Offline" in ALL_GUIDES
    assert "offline-AdRefMan" in ALL_GUIDES
