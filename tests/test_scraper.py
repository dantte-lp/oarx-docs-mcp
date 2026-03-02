"""Tests for scraper module."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

from oarx_docs_mcp.config import TOC_URL, WEB_GUIDES
from oarx_docs_mcp.scraper import download_guide, extract_guide_urls, fetch_toc

if TYPE_CHECKING:
    from pathlib import Path


SAMPLE_TOC: dict[str, Any] = {
    "books": [
        {
            "ttl": "AutoLISP and DCL",
            "id": "book2",
            "type": "dev",
            "children": [
                {
                    "ttl": "AutoLISP: Developer's Guide",
                    "children": [
                        {
                            "ln": "/cloudhelp/2026/ENU/AutoCAD-AutoLISP/files/GUID-AAA.htm",
                            "id": "GUID-AAA",
                            "type": "dev",
                            "ttl": "Introduction to AutoLISP",
                        },
                        {
                            "ln": "/cloudhelp/2026/ENU/AutoCAD-AutoLISP/files/GUID-BBB.htm",
                            "id": "GUID-BBB",
                            "type": "dev",
                            "ttl": "Using AutoLISP",
                        },
                    ],
                },
                {
                    "ttl": "AutoLISP: Reference",
                    "children": [
                        {
                            "ln": "/cloudhelp/2026/ENU/AutoCAD-AutoLISP-Reference/files/GUID-CCC.htm",
                            "id": "GUID-CCC",
                            "type": "dev",
                            "ttl": "defun Function",
                        },
                    ],
                },
            ],
        },
        {
            "ttl": "ObjectARX",
            "id": "book4",
            "type": "dev",
            "children": [
                {
                    "ln": "/cloudhelp/2026/ENU/OARX-DevGuide/files/GUID-DDD.htm",
                    "id": "GUID-DDD",
                    "type": "dev",
                    "ttl": "Getting Started",
                },
            ],
        },
    ]
}


def test_extract_guide_urls_finds_web_guides() -> None:
    """extract_guide_urls should group URLs by web guide section."""
    result = extract_guide_urls(SAMPLE_TOC, WEB_GUIDES)
    assert len(result["AutoCAD-AutoLISP"]) == 2
    assert len(result["AutoCAD-AutoLISP-Reference"]) == 1
    assert all(url.startswith("https://") for url in result["AutoCAD-AutoLISP"])


def test_extract_guide_urls_ignores_non_web_guides() -> None:
    """OARX-* paths should not be included (they come from CHM files)."""
    result = extract_guide_urls(SAMPLE_TOC, WEB_GUIDES)
    # OARX-DevGuide is not in WEB_GUIDES, so it should not appear
    for urls in result.values():
        for url in urls:
            assert "OARX-DevGuide" not in url


def test_extract_guide_urls_empty_toc() -> None:
    result = extract_guide_urls({"books": []}, WEB_GUIDES)
    assert all(len(urls) == 0 for urls in result.values())


def test_fetch_toc_calls_httpx() -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = {"books": []}
    mock_response.raise_for_status = MagicMock()

    with patch("oarx_docs_mcp.scraper.httpx.get", return_value=mock_response) as mock_get:
        result = fetch_toc(TOC_URL)

    mock_get.assert_called_once()
    assert result == {"books": []}


def test_download_guide_writes_files(tmp_path: Path) -> None:
    """download_guide should save HTML files to the output directory."""
    urls = [
        "https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-AutoLISP/files/GUID-AAA.htm",
        "https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-AutoLISP/files/GUID-BBB.htm",
    ]

    mock_response = MagicMock()
    mock_response.content = b"<html><body>Test content</body></html>"
    mock_response.raise_for_status = MagicMock()

    mock_client = MagicMock()
    mock_client.get.return_value = mock_response
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)

    with patch("oarx_docs_mcp.scraper.httpx.Client", return_value=mock_client):
        count = download_guide("AutoCAD-AutoLISP", urls, tmp_path)

    assert count == 2
    guide_dir = tmp_path / "AutoCAD-AutoLISP"
    assert guide_dir.exists()
    assert (guide_dir / "GUID-AAA.htm").exists()
    assert (guide_dir / "GUID-BBB.htm").exists()


def test_download_guide_skips_existing(tmp_path: Path) -> None:
    """download_guide should skip files that already exist."""
    guide_dir = tmp_path / "AutoCAD-AutoLISP"
    guide_dir.mkdir(parents=True)
    (guide_dir / "GUID-AAA.htm").write_text("<html>existing</html>")

    urls = [
        "https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-AutoLISP/files/GUID-AAA.htm",
    ]

    mock_client = MagicMock()
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)

    with patch("oarx_docs_mcp.scraper.httpx.Client", return_value=mock_client):
        count = download_guide("AutoCAD-AutoLISP", urls, tmp_path)

    assert count == 1
    # Should not have called get since file exists
    mock_client.get.assert_not_called()
