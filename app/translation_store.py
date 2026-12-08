"""The English translations of the reading archives, read a page at a time.

``scripts/build_english.py`` writes ``data/read-en/<book id>.zip`` for a book whose translation
lines up with its Hebrew: a ``header.json`` and a member ``<unit index>/<page>.json`` per page,
the unit index being the Hebrew archive's. A book without such a file is simply not translated.
"""

from __future__ import annotations

import json
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

Ref = tuple[int, ...]


@dataclass(frozen=True)
class TranslatedPage:
    """The translated sections of one page, and the license of the translation."""

    license: str | None
    sections: Mapping[Ref, str]


class TranslationStore:
    """The books that have an English translation, and a page-at-a-time reader of it."""

    def __init__(self, directory: Path):
        """Open the headers of the archives in a directory.

        Args:
            directory: Holds one ``<book id>.zip`` per translated book; it may be missing or
                empty, which means nothing is translated.

        Raises:
            ValueError: If an archive's header is not readable.
        """
        self._directory = directory
        # book id -> unit index -> (license, pages)
        self._units: dict[str, dict[int, tuple[str | None, frozenset[int]]]] = {}
        for path in sorted(directory.glob("*.zip")) if directory.is_dir() else []:
            try:
                with zipfile.ZipFile(path) as archive:
                    header = json.loads(archive.read("header.json"))
                self._units[header["id"]] = {
                    int(unit["index"]): (unit.get("license"), frozenset(unit["pages"]))
                    for unit in header["units"]
                }
            except (OSError, zipfile.BadZipFile, KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{path.name}: {exc!r}") from exc

    def books(self) -> frozenset[str]:
        """The ids of the books that have a translation."""
        return frozenset(self._units)

    def page(self, book_id: str, unit_index: int, page: int) -> TranslatedPage | None:
        """The translation of one page, or ``None`` if there is none.

        Args:
            book_id: The book.
            unit_index: The unit's index in the Hebrew archive.
            page: The page number.
        """
        entry = self._units.get(book_id, {}).get(unit_index)
        if entry is None or page not in entry[1]:
            return None
        with zipfile.ZipFile(self._directory / f"{book_id}.zip") as archive:
            rows = json.loads(archive.read(f"{unit_index}/{page}.json"))["sections"]
        return TranslatedPage(entry[0], {tuple(row[0]): row[1] for row in rows})
