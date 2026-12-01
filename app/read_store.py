"""The reading archives: every book, one zip each, read a page at a time.

Search keeps whole books indexed in memory (``app.books``). Reading needs none of
that: it shows one chapter, so each book is a zip (built by ``scripts/build_dataset.py``)
with a ``header.json`` and one small member per page, and a page is the only thing
decompressed. Opening every header at startup is cheap and checks the archives, so a
broken one stops the server then, not on a visitor's request.
"""

from __future__ import annotations

import json
import zipfile
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

ARCHIVE_FORMAT = 1
# A unit cited by one running number is read this many sections to a page; the builder
# (scripts/build_dataset.py) cuts the pages and a test keeps the two equal.
SECTIONS_PER_BLOCK = 50

Ref = tuple[int, ...]


class ReadError(Exception):
    """Base class for errors about the reading archives."""


class ReadArchiveError(ReadError, ValueError):
    """An archive is missing, malformed or of a format this code does not read."""


class UnknownReadBookError(ReadError, LookupError):
    """A request named a book that has no archive."""


class UnitNotFoundError(ReadError, LookupError):
    """A request named a unit the book does not have."""


class PageNotFoundError(ReadError, LookupError):
    """A request named a page the unit does not have."""


@dataclass(frozen=True)
class UnitInfo:
    """One readable unit of a book, as its archive's header describes it."""

    he: str
    en: str
    work_he: str
    work_en: str
    sefaria_title: str
    citation_scheme: str
    version: str | None
    license: str | None  # set only when it differs from the book's
    page_kind: str  # "chapter" or "block"
    pages: tuple[int, ...]
    # Pages that came from a version under a license other than the unit's own.
    page_licenses: Mapping[int, str] = field(default_factory=dict)
    # For a unit of a commentary: the English name of the unit it is on, in the book it is on.
    comments_on: str | None = None


@dataclass(frozen=True)
class BookInfo:
    """One readable book, as its archive's header describes it."""

    id: str
    he: str
    en: str
    group: str
    order: int
    source: str
    text_source: str
    license: str
    other_licenses: tuple[str, ...]
    word_count: int
    units: tuple[UnitInfo, ...]
    commentary_on: str | None = None  # the id of the book this one comments on
    period: str | None = None  # when it was written, one of app.books.PERIODS (from periods.json)


@dataclass(frozen=True)
class Page:
    """The text of one page: its sections in reading order, as ``(ref, text)``."""

    sections: tuple[tuple[Ref, str], ...]
    # Where the text marks which comments of a commentary hang on a section: section index (in
    # ``sections``) -> commentary book id -> the numbers of its comments. Empty if it marks none.
    notes: Mapping[int, Mapping[str, tuple[int, ...]]] = field(default_factory=dict)


def _unit(raw: dict[str, object]) -> UnitInfo:
    return UnitInfo(
        he=str(raw["he"]),
        en=str(raw["en"]),
        work_he=str(raw["workHe"]),
        work_en=str(raw["workEn"]),
        sefaria_title=str(raw["sefariaTitle"]),
        citation_scheme=str(raw["citationScheme"]),
        version=None if raw.get("version") is None else str(raw["version"]),
        license=None if raw.get("license") is None else str(raw["license"]),
        page_kind=str(raw["pageKind"]),
        pages=tuple(int(n) for n in raw["pages"]),  # type: ignore[attr-defined]
        page_licenses={
            int(page): str(license_name)
            for page, license_name in dict(raw.get("pageLicenses", {})).items()  # type: ignore[call-overload]
        },
        comments_on=None if raw.get("commentsOn") is None else str(raw["commentsOn"]),
    )


def read_book_info(path: Path) -> BookInfo:
    """Read and check an archive's ``header.json``.

    Raises:
        ReadArchiveError: If the file is not a zip with a readable header of this format,
            or its units are not uniquely named.
    """
    try:
        with zipfile.ZipFile(path) as archive:
            raw = json.loads(archive.read("header.json"))
        if raw["format"] != ARCHIVE_FORMAT:
            raise ReadArchiveError(f"{path.name}: archive format {raw['format']!r}")
        book = BookInfo(
            id=raw["id"],
            he=raw["he"],
            en=raw["en"],
            group=raw["group"],
            order=int(raw["order"]),
            source=raw["source"],
            text_source=raw["textSource"],
            license=raw["license"],
            other_licenses=tuple(raw["otherLicenses"]),
            word_count=int(raw["wordCount"]),
            units=tuple(_unit(unit) for unit in raw["units"]),
            commentary_on=raw.get("commentaryOn"),
        )
    except (OSError, zipfile.BadZipFile, KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, ReadArchiveError):
            raise
        raise ReadArchiveError(f"{path.name}: {exc!r}") from exc
    names = [unit.he for unit in book.units]
    if len(set(names)) != len(names):
        raise ReadArchiveError(f"{path.name}: unit names are not unique")
    if path.stem != book.id:
        raise ReadArchiveError(f"{path.name}: holds the book {book.id!r}")
    return book


def _read_page(archive: zipfile.ZipFile, unit_index: int, page: int) -> Page:
    rows = json.loads(archive.read(f"{unit_index}/{page}.json"))["sections"]
    return Page(
        sections=tuple((tuple(row[0]), row[1]) for row in rows),
        notes={
            index: {book: tuple(numbers) for book, numbers in row[2].items()}
            for index, row in enumerate(rows)
            if len(row) > 2
        },
    )


class ReadStore:
    """Every readable book, listed in catalog order, and a page-at-a-time reader."""

    def __init__(self, directory: Path, periods: Mapping[str, str] | None = None):
        """
        Args:
            directory: Holds one ``<book id>.zip`` per book.
            periods: The period each book was written in, by book id (``data/periods.json``).

        Raises:
            ReadArchiveError: If the directory is missing or empty, or an archive is bad.
        """
        self._directory = directory
        paths = sorted(directory.glob("*.zip")) if directory.is_dir() else []
        if not paths:
            raise ReadArchiveError(f"no reading archives in {directory}")
        books = sorted(
            (
                replace(info, period=(periods or {}).get(info.id))
                for info in (read_book_info(path) for path in paths)
            ),
            key=lambda book: book.order,
        )
        self._books = {book.id: book for book in books}
        # (book, unit's English name in lower case) -> the commentaries on it, as (book id, unit)
        self._commentaries: dict[tuple[str, str], list[tuple[str, int]]] = {}
        for book in books:
            for index, unit in enumerate(book.units):
                if book.commentary_on and unit.comments_on:
                    key = (book.commentary_on, unit.comments_on.casefold())
                    self._commentaries.setdefault(key, []).append((book.id, index))

    def books(self) -> list[BookInfo]:
        """The books, in catalog order."""
        return list(self._books.values())

    def book(self, book_id: str) -> BookInfo:
        """The book with this id.

        Raises:
            UnknownReadBookError: If there is no such book.
        """
        try:
            return self._books[book_id]
        except KeyError:
            raise UnknownReadBookError(book_id) from None

    def commentaries_for(self, book_id: str, unit_en: str) -> list[tuple[BookInfo, int]]:
        """The commentaries on a unit, each as its book and the index of its unit there.

        Args:
            book_id: The book the unit is in.
            unit_en: The unit's English name, compared without regard to case.

        Returns:
            In catalog order; empty if nothing comments on it (or there is no such book or unit).
        """
        found = self._commentaries.get((book_id, unit_en.casefold()), [])
        return sorted(
            ((self._books[book], index) for book, index in found), key=lambda pair: pair[0].order
        )

    def unit_index(self, book_id: str, unit_he: str) -> int:
        """Where the unit with this Hebrew name sits in the book.

        Raises:
            UnknownReadBookError: If there is no such book.
            UnitNotFoundError: If the book has no such unit.
        """
        for index, unit in enumerate(self.book(book_id).units):
            if unit.he == unit_he:
                return index
        raise UnitNotFoundError(unit_he)

    def page(self, book_id: str, unit_index: int, page: int) -> Page:
        """Read one page of one unit.

        Raises:
            UnknownReadBookError: If there is no such book.
            PageNotFoundError: If the unit has no such page.
        """
        unit = self.book(book_id).units[unit_index]
        if page not in unit.pages:
            raise PageNotFoundError(page)
        with zipfile.ZipFile(self._directory / f"{book_id}.zip") as archive:
            return _read_page(archive, unit_index, page)

    def scan(self, book_id: str, unit_index: int | None = None) -> Iterator[tuple[int, int, Page]]:
        """Every page of a book, or of one unit, in reading order.

        Args:
            book_id: The book to walk.
            unit_index: Walk only this unit of it.

        Yields:
            ``(unit index, page number, page)``, one page decompressed at a time.

        Raises:
            UnknownReadBookError: If there is no such book.
        """
        units = self.book(book_id).units
        wanted = range(len(units)) if unit_index is None else [unit_index]
        with zipfile.ZipFile(self._directory / f"{book_id}.zip") as archive:
            for index in wanted:
                for page in units[index].pages:
                    yield index, page, _read_page(archive, index, page)
