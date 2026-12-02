"""Write ``static/library.json``: every readable book and its units, shipped with the page.

The Study tab lists the books by period and their chapters before it has any text to show.
Shipping the list means it appears at once, offline and while the server is asleep (only a
chapter's text needs the server); ``/api/library`` and ``/api/read/units`` give the same and
stay as the fallback. ``tests/test_build_library.py`` fails when the file no longer matches the
archives, so rebuild after changing them:

    python scripts/build_library.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.books import GROUPS  # noqa: E402
from app.read_store import ReadStore  # noqa: E402

OUT = ROOT / "static" / "library.json"


def library_data(
    store: ReadStore,
    periods: dict[str, str],
    core: dict[str, int],
    aliases: dict[str, list[str]],
    authors: dict[str, dict[str, str]],
) -> dict[str, Any]:
    """The books in catalog order, each as ``/api/library`` gives it plus its ``unitList``.

    ``unitList`` is what ``/api/read/units`` answers for the book; ``core`` is the book's rank among
    the central books of its field (``None`` for the rest) and ``aliases`` the other names it is
    looked for by and ``author`` who wrote it (``None`` where that is not known), all from the
    catalog.
    """
    books = []
    for book in store.books():
        group_he, group_en = GROUPS[book.group]
        books.append(
            {
                "id": book.id,
                "he": book.he,
                "en": book.en,
                "group": {"id": book.group, "he": group_he, "en": group_en},
                "period": periods.get(book.id),
                "core": core.get(book.id),
                "aliases": aliases.get(book.id, []),
                "author": authors.get(book.id),
                "license": book.license,
                "otherLicenses": list(book.other_licenses),
                "textSource": book.text_source,
                "source": book.source,
                "unitList": [
                    {
                        "he": unit.he,
                        "en": unit.en,
                        "workHe": unit.work_he,
                        "workEn": unit.work_en,
                        "pageKind": unit.page_kind,
                        "pages": list(unit.pages),
                    }
                    for unit in book.units
                ],
            }
        )
    return {"books": books}


def render(data: dict[str, Any]) -> str:
    """The file's text: compact and in catalog order, so a rebuild changes only what changed."""
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def main() -> None:
    """Write the file."""
    periods = json.loads((ROOT / "data" / "periods.json").read_text(encoding="utf-8"))
    catalog = json.loads((ROOT / "scripts" / "catalog.json").read_text(encoding="utf-8"))
    core = {entry["id"]: entry["core"] for entry in catalog if "core" in entry}
    aliases = {entry["id"]: entry["aliases"] for entry in catalog if "aliases" in entry}
    authors = {entry["id"]: entry["author"] for entry in catalog if "author" in entry}
    store = ReadStore(ROOT / "data" / "read", periods=periods)
    OUT.write_text(render(library_data(store, periods, core, aliases, authors)), encoding="utf-8")
    print(f"Wrote {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
