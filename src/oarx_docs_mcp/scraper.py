"""Scraper: download web-only documentation from Autodesk CloudHelp."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import httpx

from oarx_docs_mcp.config import (
    ACD_GUIDES,
    ACD_TOC_URL,
    CLOUDHELP_BASE,
    TOC_URL,
    WEB_GUIDES,
    Settings,
)

if TYPE_CHECKING:
    from pathlib import Path

PRODUCTS: list[tuple[str, dict[str, str]]] = [
    (TOC_URL, WEB_GUIDES),
    (ACD_TOC_URL, ACD_GUIDES),
]


def fetch_toc(toc_url: str, timeout: float = 30.0) -> dict[str, Any]:
    """Download and parse the TOC JSON from Autodesk help."""
    resp = httpx.get(toc_url, timeout=timeout, follow_redirects=True)
    resp.raise_for_status()
    result: dict[str, Any] = resp.json()
    return result


def extract_guide_urls(toc: dict[str, Any], guides: dict[str, str]) -> dict[str, list[str]]:
    """Extract HTML page URLs from TOC, grouped by guide section.

    Returns a dict mapping guide section name (e.g. "AutoCAD-AutoLISP")
    to a list of absolute URLs.
    """
    guide_urls: dict[str, list[str]] = {name: [] for name in guides}

    def walk(node: dict[str, Any] | list[Any]) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return

        ln = node.get("ln", "")
        if ln and ".htm" in ln:
            for guide_name in guide_urls:
                if f"/{guide_name}/" in ln:
                    url = ln if ln.startswith("http") else CLOUDHELP_BASE + ln
                    guide_urls[guide_name].append(url)
                    break

        for child in node.get("children", []):
            walk(child)

    for book in toc.get("books", []):
        walk(book)

    return guide_urls


def download_guide(
    guide_name: str,
    urls: list[str],
    output_dir: Path,
    timeout: float = 15.0,
    max_concurrent: int = 10,
) -> int:
    """Download all HTML files for a guide section.

    Returns the number of files successfully downloaded.
    """
    guide_dir = output_dir / guide_name
    guide_dir.mkdir(parents=True, exist_ok=True)

    downloaded = 0
    with httpx.Client(timeout=timeout, follow_redirects=True, http2=False) as client:
        for url in urls:
            filename = url.rsplit("/", 1)[-1]
            target = guide_dir / filename
            if target.exists():
                downloaded += 1
                continue

            try:
                resp = client.get(url)
                resp.raise_for_status()
                target.write_bytes(resp.content)
                downloaded += 1
            except httpx.HTTPError as exc:
                print(f"  Failed to download {filename}: {exc}")

    return downloaded


def run_scraper(settings: Settings | None = None) -> None:
    """Run the full scraping pipeline: fetch TOC -> download web-only guides."""
    if settings is None:
        settings = Settings()

    settings.extract_dir.mkdir(parents=True, exist_ok=True)

    total_downloaded = 0
    for toc_url, guides in PRODUCTS:
        print(f"\nFetching TOC from {toc_url}...")
        toc = fetch_toc(toc_url)

        guide_urls = extract_guide_urls(toc, guides)

        for guide_name, desc in guides.items():
            urls = guide_urls.get(guide_name, [])
            if not urls:
                print(f"Skipping {guide_name}: no URLs found in TOC")
                continue

            guide_dir = settings.extract_dir / guide_name
            existing = sum(1 for f in guide_dir.glob("*.htm*")) if guide_dir.exists() else 0
            if existing >= len(urls):
                print(f"Skipping {guide_name}: already downloaded ({existing} files)")
                total_downloaded += existing
                continue

            print(f"Downloading {guide_name} ({desc}): {len(urls)} pages...")
            count = download_guide(guide_name, urls, settings.extract_dir)
            print(f"  {count}/{len(urls)} files downloaded")
            total_downloaded += count

    print(f"\nDone! Total: {total_downloaded} web doc files in {settings.extract_dir}")


if __name__ == "__main__":
    run_scraper()
