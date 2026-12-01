"""Write ``static/first-pages/<book>.json``: the first page of every book, shipped with the page.

The Study tab opens a book at its first page. Shipping that page means the book opens at once,
offline and while the server is asleep; ``/api/read`` gives the same and stays as the fallback.
A first page larger than ``MAX_BYTES`` is left out and is read from the server. The test in
``tests/test_build_first_pages.py`` fails when a file no longer matches the archives, so rebuild
after changing them:

    python scripts/build_first_pages.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.read_store import BookInfo, ReadStore  # noqa: E402
from app.reader import page_json  # noqa: E402

OUT = ROOT / "static" / "first-pages"
MAX_BYTES = 100_000


def first_page(store: ReadStore, book: BookInfo) -> dict[str, Any]:
    """The first page of the book's first unit, as ``/api/read`` answers for it."""
    unit = book.units[0]
    page = unit.pages[0]
    return page_json(
        book,
        0,
        page,
        store.page(book.id, 0, page),
        store.commentaries_for(book.id, unit.en),
    )


def render(data: dict[str, Any]) -> str:
    """The file's text: compact, so a rebuild changes only what changed."""
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def shipped_pages(store: ReadStore) -> dict[str, str]:
    """File text by book id, for every book whose first page is small enough to ship."""
    pages = {book.id: render(first_page(store, book)) for book in store.books()}
    return {book_id: text for book_id, text in pages.items() if len(text.encode()) <= MAX_BYTES}


def main() -> None:
    """Write one file per book, and remove files of books that no longer qualify."""
    periods = json.loads((ROOT / "data" / "periods.json").read_text(encoding="utf-8"))
    store = ReadStore(ROOT / "data" / "read", periods=periods)
    pages = shipped_pages(store)
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in OUT.glob("*.json"):
        if stale.stem not in pages:
            stale.unlink()
    for book_id, text in pages.items():
        (OUT / f"{book_id}.json").write_text(text, encoding="utf-8")
    print(f"Wrote {len(pages)} files to {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
