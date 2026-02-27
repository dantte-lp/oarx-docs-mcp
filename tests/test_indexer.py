"""Tests for indexer module."""

from pathlib import Path
from unittest.mock import patch

import pytest

from oarx_docs_mcp.indexer import extract_chm


def test_extract_chm_calls_7z(tmp_path: Path) -> None:
    chm_file = tmp_path / "test.chm"
    chm_file.write_bytes(b"fake chm")
    output_dir = tmp_path / "output"

    with patch("subprocess.run") as mock_run:
        mock_run.return_value.returncode = 0
        extract_chm(chm_file, output_dir)

    mock_run.assert_called_once()
    cmd = mock_run.call_args[0][0]
    assert cmd[0] == "7z"
    assert str(chm_file) in cmd
    assert output_dir.exists()


def test_extract_chm_raises_on_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        extract_chm(tmp_path / "nonexistent.chm", tmp_path / "out")
