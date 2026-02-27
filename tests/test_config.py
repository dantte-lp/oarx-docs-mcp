"""Tests for config module."""

from pathlib import Path

import pytest

from oarx_docs_mcp.config import Settings

OARX_ENV_VARS = [
    "OARX_CHM_DIR",
    "OARX_DATA_DIR",
    "OARX_EMBEDDING_MODEL",
    "OARX_CHUNK_SIZE",
    "OARX_CHUNK_OVERLAP",
]


def test_default_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in OARX_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    settings = Settings()
    assert settings.chm_dir == Path("/docs")
    assert settings.data_dir == Path("/app/data")
    assert settings.chromadb_dir == Path("/app/data/chromadb")
    assert settings.extract_dir == Path("/app/data/extracted")
    assert settings.embedding_model == "all-MiniLM-L6-v2"
    assert settings.chunk_size == 800
    assert settings.chunk_overlap == 200


def test_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OARX_CHM_DIR", "/custom/docs")
    monkeypatch.setenv("OARX_DATA_DIR", "/custom/data")
    monkeypatch.setenv("OARX_CHUNK_SIZE", "500")
    s = Settings()
    assert s.chm_dir == Path("/custom/docs")
    assert s.data_dir == Path("/custom/data")
    assert s.chunk_size == 500
