"""Daily study: what the worldwide cycles reach on a date, mapped onto this app's books.

``scripts/build_daily.mjs`` reads each cycle from ``@hebcal/learning`` for a range of dates
into ``data/daily-hebcal.json.gz``, keeping its names and numbering. This module maps a
day's reading onto a book, a unit and a page of the reading archives. A reading whose page
is not in the edition held here is still listed, marked unavailable, with a link to
Sefaria, so a gap in the books shows instead of the day silently going missing.
"""

from __future__ import annotations

import gzip
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any

from .hebrew import he_number
from .read_store import SECTIONS_PER_BLOCK, BookInfo, ReadStore, UnitInfo
from .reader import SEFARIA

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "daily-hebcal.json.gz"


class DailyError(Exception):
    """Base class for errors about the daily-study cycles."""


class DailyDataError(DailyError, ValueError):
    """The exported cycles, or a reading in them, are not what this code expects."""


class UnknownCycleError(DailyError, LookupError):
    """A request named a cycle that does not exist."""


class NoReadingError(DailyError, LookupError):
    """The cycle has no reading on that date (before it starts, after it ends, or a rest day)."""


@dataclass(frozen=True)
class Portion:
    """One thing to study on a day: a page of a book, or just a note where there is no page."""

    label_he: str
    label_en: str
    book: str | None = None
    unit: str | None = None  # the unit's Hebrew name, as /api/read takes it
    page: int | None = None
    available: bool = False  # whether this edition has the page
    sefaria_url: str | None = None


@dataclass(frozen=True)
class CycleInfo:
    """A cycle as the app lists it."""

    id: str
    he: str
    en: str
    hebcal: str  # its key in the exported file
    books: tuple[str, ...]


CYCLES: tuple[CycleInfo, ...] = (
    CycleInfo(
        "rambam-1",
        "רמב״ם יומי (פרק אחד)",
        "Daily Rambam (1 chapter)",
        "rambam1",
        ("mishneh-torah",),
    ),
    CycleInfo(
        "rambam-3",
        "רמב״ם יומי (3 פרקים)",
        "Daily Rambam (3 chapters)",
        "rambam3",
        ("mishneh-torah",),
    ),
    CycleInfo(
        "kitzur-shulchan-arukh",
        "קיצור שולחן ערוך יומי",
        "Daily Kitzur Shulchan Arukh",
        "kitzur",
        ("kitzur-shulchan-arukh",),
    ),
    CycleInfo(
        "arukh-hashulchan",
        "ערוך השולחן יומי",
        "Daily Arukh HaShulchan",
        "arukhHaShulchan",
        ("arukh-hashulchan",),
    ),
    CycleInfo(
        "shemirat-halashon",
        "שמירת הלשון יומי",
        "Daily Shemirat HaLashon",
        "shemiratHaLashon",
        ("shemirat-halashon",),
    ),
    CycleInfo(
        "chafetz-chaim", "חפץ חיים יומי", "Daily Chafetz Chaim", "chofetzChaim", ("chafetz-chaim",)
    ),
    CycleInfo(
        "sefer-hamitzvot",
        "ספר המצוות יומי",
        "Daily Sefer HaMitzvot",
        "seferHaMitzvot",
        ("sefer-hamitzvot",),
    ),
    CycleInfo(
        "dirshu-daf-halacha",
        "דירשו: דף הלכה (משנה ברורה)",
        "Dirshu Daf Halacha (Mishnah Berurah)",
        "dirshuDafHalacha",
        ("mishnah-berurah",),
    ),
    CycleInfo("tanya-yomi", "תניא יומי", "Daily Tanya", "tanyaYomi", ("tanya",)),
)


class _Books:
    """Finds a unit and page in the reading archives and shapes a :class:`Portion` for it."""

    def __init__(self, store: ReadStore):
        self._store = store

    def book(self, book_id: str) -> BookInfo:
        return self._store.book(book_id)

    def unit(self, book_id: str, unit_en: str) -> UnitInfo:
        """The unit with this English name, compared without regard to case.

        Raises:
            DailyDataError: If the book has no such unit.
        """
        wanted = unit_en.casefold()
        for unit in self._store.book(book_id).units:
            if unit.en.casefold() == wanted:
                return unit
        raise DailyDataError(f"{book_id}: no unit {unit_en!r}")

    def portion(
        self,
        book_id: str,
        unit_en: str,
        page: int,
        label: str | None = None,
        item: int | None = None,
    ) -> Portion:
        """A page of a unit, marked unavailable if this edition lacks it.

        Args:
            book_id: The book.
            unit_en: The unit's English name.
            page: The page: a chapter, or for a unit read in blocks the block.
            label: Both languages' label, where the default (unit and page) does not fit.
            item: For a unit read in blocks, the section the reading starts at, which
                says which block holds it (and replaces ``page``).
        """
        unit = self.unit(book_id, unit_en)
        if item is not None and unit.page_kind == "block":
            page = (item - 1) // SECTIONS_PER_BLOCK + 1
        slug = unit.sefaria_title.replace(" ", "_")
        return Portion(
            label_he=label or f"{unit.he} {he_number(page)}",
            label_en=label or f"{unit.en} {page}",
            book=book_id,
            unit=unit.he,
            page=page,
            available=page in unit.pages,
            sefaria_url=f"{SEFARIA}{slug}.{page}",
        )


def _whole(value: object) -> int:
    """A number the export gives as a number or as text (``7`` or ``"7"``).

    Raises:
        DailyDataError: If it is neither a whole number nor text for one.
    """
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise DailyDataError(f"not a whole number: {value!r}")
    try:
        return int(value)
    except ValueError:
        raise DailyDataError(f"not a whole number: {value!r}") from None


MAX_SPAN = 20


def _span(first: int, last: int) -> range:
    if last < first or last - first > MAX_SPAN:
        raise DailyDataError(f"a reading from {first} to {last}")
    return range(first, last + 1)


def _rambam(books: _Books, reading: Mapping[str, Any]) -> list[Portion]:
    unit = f"Mishneh Torah, {reading['name']}"
    perek = reading["perek"]
    chapters = re.fullmatch(r"(\d+):\d+-(\d+):\d+", perek) if isinstance(perek, str) else None
    if chapters:  # a stretch of an overview, from one chapter's halacha to another's
        span = _span(int(chapters.group(1)), int(chapters.group(2)))
        return [books.portion("mishneh-torah", unit, chapter) for chapter in span]
    found = re.fullmatch(r"(\d+)-(\d+)", perek) if isinstance(perek, str) else None
    if found:  # a list in the introductions (the mitzvot, the transmission): items a to b
        first, last = int(found.group(1)), int(found.group(2))
        label = f"{books.unit('mishneh-torah', unit).he} {first}–{last}"
        english = f"{unit} {first}–{last}"
        portion = books.portion("mishneh-torah", unit, 1, item=first)
        return [replace(portion, label_he=label, label_en=english)]
    return [books.portion("mishneh-torah", unit, _whole(perek))]


def _rambam_three(books: _Books, reading: list[Mapping[str, Any]]) -> list[Portion]:
    return [portion for chapter in reading for portion in _rambam(books, chapter)]


def _siman(position: str, bare: bool = False) -> int | None:
    """The siman of a ``"30:4"`` position (or ``"30:E"``, the end of the siman).

    Args:
        position: The export's position.
        bare: Whether a plain number (``"300"``) is a whole siman. In the Kitzur it is not:
            there it is a paragraph of one of the cycle's extra weeks.

    Returns:
        The siman, or ``None`` if ``position`` is not one (``"8"``, ``"Klalim"``).
    """
    found = re.match(r"(\d+)(?::(?:\d+|E))?$" if bare else r"(\d+):(?:\d+|E)$", position)
    return int(found.group(1)) if found else None


def _last_siman(reading: Mapping[str, Any], first: int, bare: bool = False) -> int:
    """The siman a reading ends in: its ``e`` position's, or the first's if ``e`` has none."""
    end = _siman(reading.get("e", ""), bare)
    return first if end is None else end


def _kitzur(books: _Books, reading: Mapping[str, Any]) -> list[Portion]:
    first = _siman(reading["b"])
    if first is None:
        # "Klalim", or seifim numbered outside the simanim (the cycle's extra weeks): there is
        # no siman to open, so the day is a note, in the cycle's own words.
        note = reading["b"] if reading.get("e") is None else f"{reading['b']}–{reading['e']}"
        return [Portion(label_he=note, label_en=note)]
    last = _last_siman(reading, first)
    # The export has typos in the end of a few readings (``1234:3`` for ``124:3``): where the
    # end does not follow the start, the start is all that can be trusted.
    simanim = range(first, last + 1) if 0 <= last - first <= MAX_SPAN else range(first, first + 1)
    return [
        books.portion("kitzur-shulchan-arukh", "Kitzur Shulchan Arukh", siman) for siman in simanim
    ]


def _arukh_hashulchan(books: _Books, reading: Mapping[str, Any]) -> list[Portion]:
    found = re.fullmatch(r"(\d+)\.\d+-(?:(\d+)\.)?\d+", reading["v"])
    if found is None:
        raise DailyDataError(f"not an Arukh HaShulchan reading: {reading['v']!r}")
    first = int(found.group(1))
    last = int(found.group(2) or first)
    unit = f"Arukh HaShulchan, {reading['k']}"
    # One day in the export runs across dozens of simanim: open its two ends, not all of them.
    simanim = range(first, last + 1) if 0 <= last - first <= MAX_SPAN else (first, last)
    return [books.portion("arukh-hashulchan", unit, siman) for siman in simanim]


_SHEMIRAT_UNITS = {
    (1, "Hakdamah"): "Book I, Introduction",
    (1, "Shar Hazechira"): "Book I, The Gate of Remembering",
    (1, "Shar Hatvuna"): "Book I, The Gate of Discerning",
    (1, "Shar Hatorah"): "Book I, The Gate of Torah",
    (1, "Chasimas Hasefer"): "Book I, Epilogue",
    (2, "x"): "Book II",
    (2, "Chasimas Hasefer"): "Book II, Epilogue",
}


def _chapter(position: object) -> int:
    """The chapter of a ``chapter.paragraph`` position the export gives as a number or text."""
    return _whole(str(position).partition(".")[0])


def _shemirat_halashon(books: _Books, reading: Mapping[str, Any]) -> list[Portion]:
    try:
        part = _SHEMIRAT_UNITS[(reading["bk"], reading["k"])]
    except KeyError:
        raise DailyDataError(f"Shemirat HaLashon: unknown part {reading!r}") from None
    unit = books.unit("shemirat-halashon", f"Shemirat HaLashon, {part}")
    # Where the unit is one block (the introduction), there is one page to open.
    first = 1 if unit.page_kind == "block" else _chapter(reading["b"])
    last = 1 if unit.page_kind == "block" else _chapter(reading["e"])
    return [books.portion("shemirat-halashon", unit.en, chapter) for chapter in _span(first, last)]


_CHAFETZ_INTRODUCTION = "Introduction to the Laws of the Prohibition of Lashon Hara and Rechilut"
_CHAFETZ_INTRODUCTIONS = {
    "Psichah": f"{_CHAFETZ_INTRODUCTION}, Opening Comments",
    "Lavin": f"{_CHAFETZ_INTRODUCTION}, Negative Commandments",
    "Asin": f"{_CHAFETZ_INTRODUCTION}, Positive Commandments",
    "Arurin": f"{_CHAFETZ_INTRODUCTION}, Curses",
}
_CHAFETZ_PARTS = {
    "HilchosLH": "Part One, The Prohibition Against Lashon Hara",
    "HilchosRechilus": "Part Two, The Prohibition Against Rechilut",
}


def _principle_and_seif(position: float) -> tuple[int, int]:
    """The principle and paragraph of a position the export gives as a number, ``9.5``.

    A paragraph numbered 10 or more is indistinguishable from one numbered 1 in this form
    (``9.1`` for both 9:1 and 9:10); the export has no other.
    """
    principle, _, seif = f"{position}".partition(".")
    return int(principle), int(seif or 0)


def _chafetz_chaim(books: _Books, reading: Mapping[str, Any]) -> list[Portion]:
    kind = reading["k"]
    if kind in _CHAFETZ_PARTS:
        first = _principle_and_seif(reading["b"])
        last = _principle_and_seif(reading.get("e", reading["b"]))
        # A reading can run on into the next principle: then its two ends are what to open.
        ends = (
            [first, last]
            if first[0] != last[0]
            else [(first[0], seif) for seif in _span(first[1], last[1])]
        )
        part = _CHAFETZ_PARTS[kind]
        return [
            books.portion("chafetz-chaim", f"Chafetz Chaim, {part}, Principle {principle}", seif)
            for principle, seif in ends
        ]
    if kind in _CHAFETZ_INTRODUCTIONS:
        return [books.portion("chafetz-chaim", f"Chafetz Chaim, {_CHAFETZ_INTRODUCTIONS[kind]}", 1)]
    if kind == "Hakdamah":
        return [books.portion("chafetz-chaim", "Chafetz Chaim, Preface", 1)]
    if kind == "Tziyurim":
        return [
            books.portion(
                "chafetz-chaim", f"Chafetz Chaim, Illustrations, Illustration {number}", 1
            )
            for number in _span(_whole(reading["b"]), _whole(reading["e"]))
        ]
    raise DailyDataError(f"Chafetz Chaim: unknown part {reading!r}")


_SEFER_HAMITZVOT_NAMES = {"P": "Positive Commandments", "N": "Negative Commandments"}


def _sefer_hamitzvot(books: _Books, reading: Mapping[str, Any]) -> list[Portion]:
    portions: list[Portion] = []
    for item in str(reading["reading"]).split(", "):
        mitzvah = re.fullmatch(r"([PN])(\d+)", item)
        roots = re.fullmatch(r"Principle (\d+)-(\d+)", item)
        if mitzvah:
            unit = f"Sefer HaMitzvot, {_SEFER_HAMITZVOT_NAMES[mitzvah.group(1)]}"
            portions.append(books.portion("sefer-hamitzvot", unit, int(mitzvah.group(2))))
        elif roots:
            portions.extend(
                books.portion("sefer-hamitzvot", "Sefer HaMitzvot, Shorashim", principle)
                for principle in _span(int(roots.group(1)), int(roots.group(2)))
            )
        elif "Introduction to Sefer" in item:
            unit = "Sefer HaMitzvot, Introductions, The Rambam's Introduction"
            portions.append(books.portion("sefer-hamitzvot", unit, 1))
        else:  # a part of the cycle that is not a mitzvah of this book (the text of a prayer)
            portions.append(Portion(label_he=item, label_en=item))
    return portions


def _dirshu(books: _Books, reading: Mapping[str, Any]) -> list[Portion]:
    first = _siman(reading["b"], bare=True)
    if first is None:
        raise DailyDataError(f"Dirshu: not a reading {reading!r}")
    sections = _span(first, _last_siman(reading, first, bare=True))
    return [books.portion("mishnah-berurah", "Mishnah Berurah", siman) for siman in sections]


_TANYA_UNITS = {
    "Likkutei Amarim": "Tanya, Part I; Likkutei Amarim",
    "Shaar HaYichud VehaEmunah": "Tanya, Part II; Shaar HaYichud VehaEmunah",
    "Iggeret HaTeshuvah": "Tanya, Part III; Iggeret HaTeshuvah",
    "Iggeret HaKodesh": "Tanya, Part IV; Iggeret HaKodesh",
    "Kuntres Acharon": "Tanya, Part V; Kuntres Acharon",
}


def _tanya(books: _Books, reading: Mapping[str, Any]) -> list[Portion]:
    try:
        name = _TANYA_UNITS[reading["book"]]
    except KeyError:
        raise DailyDataError(f"Tanya: unknown book {reading!r}") from None
    section = reading.get("section")
    if (
        section is not None
    ):  # a front section of the book, such as the title page or the approbations
        name = f"{name}, {section}"
    unit = books.unit("tanya", name)
    # A unit that is one block (the title page, the foreword) has one page to open and no chapters.
    page = 1 if unit.page_kind == "block" else _whole(reading["chap"])
    portion = books.portion("tanya", unit.en, page)
    return [
        replace(portion, label_he=unit.he, label_en=unit.en)
        if unit.page_kind == "block"
        else portion
    ]


_MAPPERS: dict[str, Callable[[_Books, Any], list[Portion]]] = {
    "rambam1": _rambam,
    "rambam3": _rambam_three,
    "kitzur": _kitzur,
    "arukhHaShulchan": _arukh_hashulchan,
    "shemiratHaLashon": _shemirat_halashon,
    "chofetzChaim": _chafetz_chaim,
    "seferHaMitzvot": _sefer_hamitzvot,
    "dirshuDafHalacha": _dirshu,
    "tanyaYomi": _tanya,
}


class DailyStudy:
    """The exported cycles and the reading archives they are mapped onto."""

    def __init__(self, store: ReadStore, path: Path = DATA_PATH):
        """
        Args:
            store: The reading archives.
            path: The file written by ``scripts/build_daily.mjs``.

        Raises:
            DailyDataError: If the file is missing or malformed, lacks a cycle, or a
                cycle's book is not among the archives.
        """
        self._books = _Books(store)
        try:
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                raw = json.load(handle)
            self.first_day = date.fromisoformat(raw["firstDay"])
            self.last_day = date.fromisoformat(raw["lastDay"])
            self._readings: dict[str, dict[str, Any]] = raw["cycles"]
        except (OSError, KeyError, ValueError) as exc:
            raise DailyDataError(f"{path.name}: {exc!r}") from exc
        for cycle in CYCLES:
            if cycle.hebcal not in self._readings:
                raise DailyDataError(f"{path.name} has no cycle {cycle.hebcal!r}")
            for book in cycle.books:
                self._books.book(book)

    def cycles(self) -> tuple[CycleInfo, ...]:
        """The cycles, in the order they are offered."""
        return CYCLES

    def cycle(self, cycle_id: str) -> CycleInfo:
        """The cycle with this id.

        Raises:
            UnknownCycleError: If there is none.
        """
        for cycle in CYCLES:
            if cycle.id == cycle_id:
                return cycle
        raise UnknownCycleError(cycle_id)

    def last_reading_day(self, cycle_id: str) -> date:
        """The last date the cycle has a reading for (some cycles end before the export does)."""
        days = self._readings[self.cycle(cycle_id).hebcal]
        return date.fromisoformat(max(days))

    def month(self, cycle_id: str, year: int, month: int) -> list[tuple[date, list[Portion]]]:
        """What the cycle reaches on each day of a month that has a reading.

        Raises:
            UnknownCycleError: If the cycle does not exist.
            DailyDataError: If a reading cannot be mapped onto the books.
        """
        cycle = self.cycle(cycle_id)
        days = self._readings[cycle.hebcal]
        prefix = f"{year:04d}-{month:02d}-"
        return sorted(
            (date.fromisoformat(key), _MAPPERS[cycle.hebcal](self._books, reading))
            for key, reading in days.items()
            if key.startswith(prefix)
        )

    def day(self, cycle_id: str, day: date) -> list[Portion]:
        """What the cycle reaches on ``day``.

        Raises:
            UnknownCycleError: If the cycle does not exist.
            NoReadingError: If it has no reading on that date.
            DailyDataError: If the reading cannot be mapped onto the books.
        """
        cycle = self.cycle(cycle_id)
        reading = self._readings[cycle.hebcal].get(day.isoformat())
        if reading is None:
            raise NoReadingError(day.isoformat())
        return _MAPPERS[cycle.hebcal](self._books, reading)
