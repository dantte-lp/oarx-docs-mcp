"""Tests for config module."""

from pathlib import Path

from oarx_docs_mcp.config import Settings


def test_default_settings() -> None:
    settings = Settings()
    assert settings.chm_dir == Path("/docs")
    assert settings.data_dir == Path("/app/data")
    assert settings.chromadb_dir == Path("/app/data/chromadb")
    assert settings.extract_dir == Path("/app/data/extracted")
    assert settings.embedding_model == "all-MiniLM-L6-v2"
    assert settings.chunk_size == 800
    assert settings.chunk_overlap == 200


def test_settings_from_env(monkeypatch: object) -> None:
    import pytest

    mp = pytest.MonkeyPatch()
    mp.setenv("OARX_CHM_DIR", "/custom/docs")
    mp.setenv("OARX_DATA_DIR", "/custom/data")
    mp.setenv("OARX_CHUNK_SIZE", "500")
    s = Settings()
    assert s.chm_dir == Path("/custom/docs")
    assert s.data_dir == Path("/custom/data")
    assert s.chunk_size == 500
    mp.undo()
