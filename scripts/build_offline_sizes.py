#!/usr/bin/env python3
"""Write ``static/offline/sizes.json``: how much saving each book takes.

The settings show a size beside every choice before the visitor taps, so the page needs them
without asking the server. They are measured from the archives the reader answers from
(``data/read/<id>.zip`` and ``data/read-en/<id>.zip``), as the UTF-8 size of the pages (close to
what the saved answers take), and rounded to the kilobyte:

    {"ahead": bytes, "bundle": bytes, "main": ["<id>", ...],
     "books": {"<id>": [its pages, with its English and commentaries]}}

A book's commentaries are the books whose header names it in ``commentaryOn``. ``main`` is the
books with a search dataset of their own (``data/<id>.json.gz``), and ``bundle`` their pages:
the settings' one-tap choice. ``ahead`` is what the coming days take when kept ready:
``AHEAD_PAGES`` average pages.

    python -m scripts.build_offline_sizes
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
READ_DIR = ROOT / "data" / "read"
ENGLISH_DIR = ROOT / "data" / "read-en"
DATASET_DIR = ROOT / "data"
TARGET = ROOT / "static" / "offline" / "sizes.json"
AHEAD_PAGES = 40
HEADER = "header.json"


def _pages(archive: Path) -> tuple[dict[str, Any], int, int]:
    """An archive's header, the bytes of its pages and how many there are."""
    with zipfile.ZipFile(archive) as opened:
        header = json.loads(opened.read(HEADER)) if HEADER in opened.namelist() else {}
        pages = [info.file_size for info in opened.infolist() if info.filename != HEADER]
    return header, sum(pages), len(pages)


def sizes(
    read_dir: Path = READ_DIR, english_dir: Path = ENGLISH_DIR, dataset_dir: Path = DATASET_DIR
) -> dict[str, Any]:
    """The sizes, from the archives in ``read_dir`` and ``english_dir``."""
    own: dict[str, int] = {}
    commentaries: dict[str, int] = {}
    page_count = 0
    for archive in sorted(read_dir.glob("*.zip")):
        header, size, count = _pages(archive)
        own[archive.stem] = size
        page_count += count
        target = header.get("commentaryOn")
        if target:
            commentaries[target] = commentaries.get(target, 0) + size
    books: dict[str, list[int]] = {}
    for book_id, size in own.items():
        english = english_dir / f"{book_id}.zip"
        extra = (_pages(english)[1] if english.exists() else 0) + commentaries.get(book_id, 0)
        books[book_id] = [round(size, -3), round(size + extra, -3)]
    ahead = sum(own.values()) * AHEAD_PAGES // max(page_count, 1)
    main = sorted(
        path.name.removesuffix(".json.gz")
        for path in dataset_dir.glob("*.json.gz")
        if path.name.removesuffix(".json.gz") in books
    )
    bundle = sum(books[book_id][0] for book_id in main)
    return {"ahead": round(ahead, -3), "bundle": bundle, "main": main, "books": books}


def render(read_dir: Path = READ_DIR, english_dir: Path = ENGLISH_DIR) -> str:
    """The file's exact text."""
    return json.dumps(sizes(read_dir, english_dir), ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(render(), encoding="utf-8")
    print(f"Wrote {TARGET.stat().st_size} bytes", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
