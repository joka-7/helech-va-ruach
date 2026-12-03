"""The books the app can search, which are enabled, and which are loaded.

Each book is one dataset file (see ``scripts/build_dataset.py``). Only the
default book is loaded at boot; any other enabled book is read the first time
a request asks for it and then stays in memory. Which books are available is
configuration (``ENABLED_BOOKS``), validated when the library is built so a
typo or a missing data file stops the server at startup instead of failing a
visitor's request.
"""

from __future__ import annotations

import gzip
import json
import logging
import threading
from collections.abc import Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .corpus import Corpus, load_corpus
from .lru import BoundedLRU, CacheStats
from .memory_guard import MemoryGuard, MemoryPressureError, read_int_env

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_BOOK = "kitzur-shulchan-arukh"
# More than the ten books enabled on Render, so that a search across all of them
# does not drop one book to load the next.
DEFAULT_MAX_CACHED_BOOKS = 12

# The dataset file writes its descriptive fields first and its (large)
# "units" list last, so everything up to this marker is a complete JSON
# object once closed -- enough to describe a book without loading it.
_HEADER_END = b',"units":'
_HEADER_READ_BYTES = 4096


class BookError(Exception):
    """Base class for errors about the book library."""


class UnknownBookError(BookError, LookupError):
    """A request named a book that does not exist or is not enabled."""


class BookConfigError(BookError, ValueError):
    """The configured set of books is invalid; raised at startup."""


@dataclass(frozen=True)
class Book:
    """One searchable book: who it is, and where its dataset lives."""

    id: str
    he: str
    en: str
    data_file: str
    group: str  # one of GROUPS: where the book sits in the library
    expected_mb: int = 10  # what loading it adds to the process, measured; the guard makes room

    @property
    def data_path(self) -> Path:
        return DATA_DIR / self.data_file


# The periods a work can be from, earliest first; the reader's library lists books by them.
PERIODS: tuple[str, ...] = ("sages", "geonim", "rishonim", "achronim", "modern", "contemporary")

GROUPS: dict[str, tuple[str, str]] = {
    "halakha": ("הלכה", "Halakhah"),
    "mussar": ("מוסר", "Mussar"),
    "machshava": ("מחשבת ישראל", "Jewish Thought"),
    "chasidut": ("חסידות", "Chasidut"),
    "commentary": ("פרשנויות", "Commentaries"),
}

KNOWN_BOOKS: tuple[Book, ...] = (
    Book(
        "kitzur-shulchan-arukh",
        "קיצור שולחן ערוך",
        "Kitzur Shulchan Arukh",
        "kitzur-shulchan-arukh.json.gz",
        "halakha",
        expected_mb=20,
    ),
    Book(
        "shulchan-arukh",
        "שולחן ערוך",
        "Shulchan Arukh",
        "shulchan-arukh.json.gz",
        "halakha",
        expected_mb=50,
    ),
    Book(
        "mishneh-torah",
        "משנה תורה",
        "Mishneh Torah",
        "mishneh-torah.json.gz",
        "halakha",
        expected_mb=55,
    ),
    Book("tur", "טור", "Tur", "tur.json.gz", "halakha", expected_mb=55),
    Book(
        "mesillat-yesharim",
        "מסילת ישרים",
        "Mesillat Yesharim",
        "mesillat-yesharim.json.gz",
        "mussar",
    ),
    Book("kuzari", "הכוזרי", "Kuzari", "kuzari.json.gz", "machshava"),
    Book(
        "mishnah-berurah",
        "משנה ברורה",
        "Mishnah Berurah",
        "mishnah-berurah.json.gz",
        "halakha",
        expected_mb=70,
    ),
    Book(
        "duties-of-the-heart",
        "חובות הלבבות",
        "Duties of the Heart",
        "duties-of-the-heart.json.gz",
        "machshava",
    ),
    Book("nefesh-hachayim", "נפש החיים", "Nefesh HaChayim", "nefesh-hachayim.json.gz", "machshava"),
    Book("orot", "אורות", "Orot", "orot.json.gz", "machshava"),
    Book(
        "shemirat-halashon",
        "שמירת הלשון",
        "Shemirat HaLashon",
        "shemirat-halashon.json.gz",
        "mussar",
    ),
    Book(
        "orchot-tzadikim", "אורחות צדיקים", "Orchot Tzadikim", "orchot-tzadikim.json.gz", "mussar"
    ),
    Book(
        "sefer-hachinukh",
        "ספר החינוך",
        "Sefer HaChinukh",
        "sefer-hachinukh.json.gz",
        "halakha",
        expected_mb=20,
    ),
    Book(
        "netivot-olam",
        "נתיבות עולם",
        "Netivot Olam",
        "netivot-olam.json.gz",
        "machshava",
        expected_mb=15,
    ),
    Book("horeb", "חורב", "Horeb", "horeb.json.gz", "machshava", expected_mb=20),
    Book(
        "gevurot-hashem",
        "גבורות השם",
        "Gevurot Hashem",
        "gevurot-hashem.json.gz",
        "machshava",
        expected_mb=15,
    ),
    Book(
        "sefer-haikkarim",
        "ספר העקרים",
        "Sefer HaIkkarim",
        "sefer-haikkarim.json.gz",
        "machshava",
        expected_mb=15,
    ),
    Book(
        "guide-for-the-perplexed",
        "מורה נבוכים",
        "Guide for the Perplexed",
        "guide-for-the-perplexed.json.gz",
        "machshava",
    ),
    Book("olat-reiyah", "עולת ראיה", "Olat Reiyah", "olat-reiyah.json.gz", "machshava"),
    Book(
        "shemonah-kevatzim",
        "שמונה קבצים",
        "Shemonah Kevatzim",
        "shemonah-kevatzim.json.gz",
        "machshava",
        expected_mb=30,
    ),
    Book("midbar-shur", "מדבר שור", "Midbar Shur", "midbar-shur.json.gz", "machshava"),
    Book(
        "lenevukhei-hador",
        "לנבוכי הדור",
        "For the Perplexed of the Generation",
        "lenevukhei-hador.json.gz",
        "machshava",
    ),
    Book("tanya", "תניא", "Tanya", "tanya.json.gz", "chasidut"),
    Book("sefat-emet", "שפת אמת", "Sefat Emet", "sefat-emet.json.gz", "chasidut", expected_mb=35),
    Book("orot-hakodesh", "אורות הקודש", "Orot HaKodesh", "orot-hakodesh.json.gz", "machshava"),
    Book(
        "orot-hateshuvah", "אורות התשובה", "Orot HaTeshuvah", "orot-hateshuvah.json.gz", "machshava"
    ),
    Book("orot-hatorah", "אורות התורה", "Orot HaTorah", "orot-hatorah.json.gz", "machshava"),
    Book("musar-avikha", "מוסר אביך", "Musar Avikha", "musar-avikha.json.gz", "machshava"),
    Book(
        "middot-haraayah",
        'מידות הראי"ה',
        "Middot HaRa'ayah",
        "middot-haraayah.json.gz",
        "machshava",
    ),
    Book("maamar-hador", "מאמר הדור", "Ma'amar Hador", "maamar-hador.json.gz", "machshava"),
    Book(
        "peninei-halakhah",
        "פניני הלכה",
        "Peninei Halakhah",
        "peninei-halakhah.json.gz",
        "halakha",
        expected_mb=65,
    ),
)


def read_header(path: Path) -> dict[str, Any]:
    """Read a dataset's descriptive fields without parsing the whole file.

    Args:
        path: A dataset written by ``scripts/build_dataset.py``.

    Returns:
        Every field that precedes the ``units`` list.

    Raises:
        BookConfigError: If the file does not start with a header followed by
            ``units``.
    """
    with gzip.open(path, "rb") as handle:
        head = handle.read(_HEADER_READ_BYTES)
    end = head.find(_HEADER_END)
    if end < 0:
        raise BookConfigError(f"{path}: no dataset header found ahead of 'units'")
    header: dict[str, Any] = json.loads(head[:end] + b"}")
    return header


class BookLibrary:
    """The enabled books, loaded lazily and shared by every request."""

    def __init__(
        self,
        enabled: Sequence[Book],
        default: str = DEFAULT_BOOK,
        max_cached_books: int = DEFAULT_MAX_CACHED_BOOKS,
        guard: MemoryGuard | None = None,
    ):
        """
        Args:
            enabled: The books to serve, in the order they should be listed.
            default: The id of the book used when a request names none. It is never dropped
                from memory.
            max_cached_books: How many books to keep in memory at once.
            guard: Makes room before a book is loaded; none means no memory check.

        Raises:
            BookConfigError: If ``enabled`` is empty or repeats an id, the
                default is not among them, or a data file is missing.
        """
        if not enabled:
            raise BookConfigError("at least one book must be enabled")
        self._books = {book.id: book for book in enabled}
        if len(self._books) != len(enabled):
            raise BookConfigError("a book is listed more than once")
        if default not in self._books:
            raise BookConfigError(f"the default book {default!r} must be enabled")
        for book in enabled:
            if not book.data_path.is_file():
                raise BookConfigError(f"data file for {book.id!r} is missing: {book.data_path}")
        self.default = default
        self._locks = {book_id: threading.Lock() for book_id in self._books}
        self._loaded: BoundedLRU[str, Corpus] = BoundedLRU(max_cached_books, pinned=[default])
        self._guard = guard
        if guard is not None:
            guard.register_evictor(self.evict_oldest)
        self._headers: dict[str, dict[str, Any]] = {}
        self._failed: dict[str, str] = {}
        self._background: threading.Thread | None = None
        self._background_lock = threading.Lock()

    @classmethod
    def from_environ(
        cls, environ: Mapping[str, str], guard: MemoryGuard | None = None
    ) -> BookLibrary:
        """Build the library from ``ENABLED_BOOKS`` (comma-separated ids).

        Unset means just the default book. ``MAX_CACHED_BOOKS`` bounds how many stay loaded.

        Raises:
            BookConfigError: If a listed id is not a known book, or the
                resulting set is invalid (see ``__init__``).
        """
        known = {book.id: book for book in KNOWN_BOOKS}
        ids = [part.strip() for part in environ.get("ENABLED_BOOKS", DEFAULT_BOOK).split(",")]
        ids = [book_id for book_id in ids if book_id]
        unknown = [book_id for book_id in ids if book_id not in known]
        if unknown:
            raise BookConfigError(
                f"ENABLED_BOOKS names unknown books {unknown}; known: {sorted(known)}"
            )
        max_cached = read_int_env(environ, "MAX_CACHED_BOOKS", DEFAULT_MAX_CACHED_BOOKS)
        return cls([known[book_id] for book_id in ids], max_cached_books=max_cached, guard=guard)

    def books(self) -> list[Book]:
        """The enabled books, in configured order."""
        return list(self._books.values())

    def book(self, book_id: str) -> Book:
        """The enabled book with this id.

        Raises:
            UnknownBookError: If there is no such enabled book.
        """
        try:
            return self._books[book_id]
        except KeyError:
            raise UnknownBookError(book_id) from None

    def header(self, book_id: str) -> dict[str, Any]:
        """The book's descriptive fields (license, source, ...) without loading it."""
        book = self.book(book_id)
        if book.id not in self._headers:
            self._headers[book.id] = read_header(book.data_path)
        return self._headers[book.id]

    def load_in_background(self) -> None:
        """Start loading every enabled book that is not loaded yet, one after another.

        Does nothing while an earlier call is still loading. The caller does not wait; a
        search across the books uses what is loaded and asks again later.
        """
        with self._background_lock:
            if self._background is not None and self._background.is_alive():
                return
            self._background = threading.Thread(target=self._load_all, daemon=True)
            self._background.start()

    def wait_for_background(self, timeout: float) -> bool:
        """Wait for the background loading to end; ``True`` if it has (or never started)."""
        thread = self._background
        if thread is not None:
            thread.join(timeout)
            return not thread.is_alive()
        return True

    def failed(self) -> list[str]:
        """The books the background loading could not load, in the order tried."""
        return list(self._failed)

    def _load_all(self) -> None:
        for book_id in self._books:
            if book_id in self._failed:
                continue
            try:
                self.corpus(book_id)
            except MemoryPressureError:  # no room now: stop, a later search asks again
                logger.warning("no room to load book %s; background loading stops", book_id)
                return
            except Exception as exc:  # one bad book must not stop the rest: recorded and logged
                self._failed[book_id] = repr(exc)
                logger.exception("loading book %s failed", book_id)

    def is_loaded(self, book_id: str) -> bool:
        return book_id in self._loaded

    def loaded_ids(self) -> list[str]:
        """The ids of the books in memory, least recently used first."""
        return self._loaded.keys()

    def cache_stats(self) -> CacheStats:
        """Hits, misses and evictions of the book cache."""
        return self._loaded.stats()

    def evict_oldest(self) -> bool:
        """Drop the least recently used book that is not the default; whether one was dropped.

        A request that already holds the book keeps using it; the memory is freed once the
        last of them finishes.
        """
        return self._loaded.evict_oldest() is not None

    def corpus(self, book_id: str) -> Corpus:
        """The book's corpus, loading it on first use.

        A lock per book keeps two simultaneous first requests from each
        reading the dataset, which would briefly hold two copies in memory.
        The memory guard, if there is one, makes room first.

        Raises:
            UnknownBookError: If there is no such enabled book.
            MemoryPressureError: If there is no room for the book even after
                dropping every other cached one.
        """
        book = self.book(book_id)
        loaded = self._loaded.get(book.id)
        if loaded is not None:
            return loaded
        with self._locks[book.id]:
            loaded = self._loaded.peek(book.id)
            if loaded is None:
                with self._guard.loading(book.expected_mb) if self._guard else nullcontext():
                    loaded = self._loaded.put(book.id, load_corpus(book.data_path))
            return loaded
