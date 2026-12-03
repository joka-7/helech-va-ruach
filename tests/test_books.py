"""Tests for app/books.py: the book registry, configuration, and lazy loading."""

import gzip
import re
import threading

import pytest

import app.books as books_module
from app.books import (
    DEFAULT_BOOK,
    KNOWN_BOOKS,
    Book,
    BookConfigError,
    BookLibrary,
    UnknownBookError,
    read_header,
)
from app.main import library
from app.memory_guard import MemoryConfig, MemoryGuard, MemoryPressureError

KITZUR = KNOWN_BOOKS[0]
KUZARI = next(book for book in KNOWN_BOOKS if book.id == "kuzari")
TANYA = next(book for book in KNOWN_BOOKS if book.id == "tanya")
MISSING_FILE = Book("ghost", "רוח", "Ghost", "does-not-exist.json.gz", "mussar")


class TestReadHeader:
    def test_reads_the_real_datasets_descriptive_fields_without_its_units(self):
        header = read_header(KITZUR.data_path)
        assert header["book"] == "kitzur-shulchan-arukh"
        assert header["citationScheme"] == "chapter"
        assert header["unitCount"] == 1
        assert "units" not in header

    def test_rejects_a_file_with_no_header_ahead_of_units(self, tmp_path):
        path = tmp_path / "bad.json.gz"
        with gzip.open(path, "wb") as handle:
            handle.write(b'{"book":"x"}')
        with pytest.raises(BookConfigError):
            read_header(path)


class TestBookLibraryConfiguration:
    @pytest.mark.parametrize(
        ("enabled", "default"),
        [
            ([], DEFAULT_BOOK),  # nothing enabled
            ([KITZUR, KITZUR], DEFAULT_BOOK),  # a book listed twice
            ([KITZUR], "kuzari"),  # default is not among the enabled books
            ([KITZUR, MISSING_FILE], DEFAULT_BOOK),  # data file is missing
        ],
    )
    def test_rejects_an_invalid_set_of_books(self, enabled, default):
        with pytest.raises(BookConfigError):
            BookLibrary(enabled, default)

    @pytest.mark.parametrize(
        ("environ", "expected_ids"),
        [
            ({}, ["kitzur-shulchan-arukh"]),
            ({"ENABLED_BOOKS": "kitzur-shulchan-arukh"}, ["kitzur-shulchan-arukh"]),
            ({"ENABLED_BOOKS": " kitzur-shulchan-arukh , "}, ["kitzur-shulchan-arukh"]),
            (
                {"ENABLED_BOOKS": "kitzur-shulchan-arukh,mesillat-yesharim,kuzari"},
                ["kitzur-shulchan-arukh", "mesillat-yesharim", "kuzari"],
            ),
            (
                {"ENABLED_BOOKS": "kuzari,kitzur-shulchan-arukh"},
                ["kuzari", "kitzur-shulchan-arukh"],
            ),
        ],
    )
    def test_from_environ_reads_enabled_books(self, environ, expected_ids):
        library = BookLibrary.from_environ(environ)
        assert [book.id for book in library.books()] == expected_ids
        assert library.default == DEFAULT_BOOK

    @pytest.mark.parametrize("value", ["nope", "kuzari,nope", ""])
    def test_from_environ_rejects_unknown_or_empty_values(self, value):
        with pytest.raises(BookConfigError):
            BookLibrary.from_environ({"ENABLED_BOOKS": value})


class TestBookLibraryLookup:
    def test_unknown_book_raises(self):
        library = BookLibrary([KITZUR])
        with pytest.raises(UnknownBookError):
            library.book("nope")
        with pytest.raises(UnknownBookError):
            library.corpus("nope")

    def test_header_describes_a_book_without_loading_it(self):
        library = BookLibrary([KITZUR])
        assert library.header("kitzur-shulchan-arukh")["license"] == "Public Domain"
        assert not library.is_loaded("kitzur-shulchan-arukh")


class TestBookLibraryLoading:
    def test_loads_on_first_use_and_returns_the_same_corpus_after(self, monkeypatch):
        loads = []

        def fake_load(path):
            loads.append(path)
            return object()

        monkeypatch.setattr(books_module, "load_corpus", fake_load)
        library = BookLibrary([KITZUR])
        assert not library.is_loaded("kitzur-shulchan-arukh")

        first = library.corpus("kitzur-shulchan-arukh")

        assert library.is_loaded("kitzur-shulchan-arukh")
        assert library.corpus("kitzur-shulchan-arukh") is first
        assert loads == [KITZUR.data_path]

    def test_simultaneous_first_requests_load_the_book_once(self, monkeypatch):
        entered = threading.Event()
        release = threading.Event()
        calls = []

        def slow_load(path):
            calls.append(path)
            entered.set()
            release.wait(timeout=5)
            return object()

        monkeypatch.setattr(books_module, "load_corpus", slow_load)
        library = BookLibrary([KITZUR])
        start = threading.Barrier(5)
        seen = []

        def request():
            start.wait()
            seen.append(library.corpus("kitzur-shulchan-arukh"))

        threads = [threading.Thread(target=request) for _ in range(4)]
        for thread in threads:
            thread.start()
        start.wait()
        entered.wait(timeout=5)
        release.set()
        for thread in threads:
            thread.join(timeout=5)

        assert len(calls) == 1
        assert len({id(corpus) for corpus in seen}) == 1


class TestBookLibraryMemory:
    @pytest.fixture(autouse=True)
    def fake_corpus(self, monkeypatch):
        monkeypatch.setattr(books_module, "load_corpus", lambda path: object())

    def test_the_least_recently_used_book_goes_first_and_the_default_stays(self):
        library = BookLibrary([KITZUR, KUZARI, TANYA], max_cached_books=2)

        library.corpus("kitzur-shulchan-arukh")
        library.corpus("kuzari")
        library.corpus("tanya")

        assert sorted(library.loaded_ids()) == ["kitzur-shulchan-arukh", "tanya"]
        assert library.cache_stats().evictions == 1

    def test_a_book_used_again_is_kept_over_an_older_one(self):
        library = BookLibrary([KITZUR, KUZARI, TANYA], max_cached_books=3)
        for book in (KUZARI, TANYA, KITZUR):
            library.corpus(book.id)
        library.corpus("kuzari")

        library.evict_oldest()

        assert library.loaded_ids() == ["kitzur-shulchan-arukh", "kuzari"]

    def test_a_load_that_cannot_fit_is_refused_and_leaves_the_book_unloaded(self):
        guard = MemoryGuard(MemoryConfig(400, 480, wait_seconds=0), lambda: 478.0, lambda: None)
        library = BookLibrary([KITZUR, KUZARI], guard=guard)

        with pytest.raises(MemoryPressureError):
            library.corpus("kuzari")

        assert not library.is_loaded("kuzari")

    def test_the_guard_drops_a_cached_book_to_make_room(self):
        books_loaded = []
        guard = MemoryGuard(
            MemoryConfig(400, 480, wait_seconds=0),
            lambda: 330.0 + 60.0 * len(books_loaded),
            lambda: None,
        )
        library = BookLibrary([KITZUR, KUZARI, TANYA], guard=guard)
        books_loaded.extend(["kitzur-shulchan-arukh"])
        library.corpus("kitzur-shulchan-arukh")
        library.corpus("kuzari")
        books_loaded[:] = library.loaded_ids()

        library.corpus("tanya")

        assert "kuzari" not in library.loaded_ids()
        assert guard.snapshot()["forcedEvictions"] == 1


class TestDatasets:
    """Every shipped dataset, as loaded by the app, holds up its end of the contract."""

    @pytest.mark.parametrize("book_id", [book.id for book in KNOWN_BOOKS])
    def test_header_matches_the_loaded_corpus(self, book_id):
        header = library.header(book_id)
        corpus = library.corpus(book_id)
        assert corpus.book == book_id == header["book"]
        assert len(corpus.units) == header["unitCount"]
        assert corpus.license == header["license"]

    @pytest.mark.parametrize("book_id", [book.id for book in KNOWN_BOOKS])
    def test_unit_names_are_unique_within_the_book(self, book_id):
        names = [t.he for t in library.corpus(book_id).units]
        assert len(set(names)) == len(names)

    @pytest.mark.parametrize("book_id", [book.id for book in KNOWN_BOOKS])
    def test_no_markup_or_entities_survive_in_the_text(self, book_id):
        leftovers = re.compile(r"<[A-Za-z/]|&[A-Za-z#0-9]+;")
        dirty = [
            (t.he, segment.text[:40])
            for t in library.corpus(book_id).units
            for segment in t.segments
            if leftovers.search(segment.text)
        ]
        assert dirty == []


class TestLoadInBackground:
    def test_loads_every_enabled_book_without_blocking_the_caller(self):
        library = BookLibrary(
            [book for book in KNOWN_BOOKS if book.id in ("kitzur-shulchan-arukh", "kuzari")]
        )
        library.load_in_background()
        assert library.wait_for_background(timeout=120)
        assert [library.is_loaded(book.id) for book in library.books()] == [True, True]

    def test_a_second_call_while_loading_starts_no_second_loader(self, monkeypatch):
        calls = []
        started = threading.Event()
        release = threading.Event()

        def slow_load(self):
            calls.append(1)
            started.set()
            release.wait(timeout=30)

        monkeypatch.setattr(BookLibrary, "_load_all", slow_load)
        library = BookLibrary([KITZUR])
        library.load_in_background()
        assert started.wait(timeout=30)
        library.load_in_background()
        release.set()
        assert library.wait_for_background(timeout=30)
        assert calls == [1]

    def test_a_book_that_fails_to_load_is_recorded_and_the_others_still_load(self, monkeypatch):
        real = books_module.load_corpus

        def flaky(path):
            if path.name == "kuzari.json.gz":
                raise ValueError("corrupt")
            return real(path)

        monkeypatch.setattr(books_module, "load_corpus", flaky)
        library = BookLibrary(
            [book for book in KNOWN_BOOKS if book.id in ("kitzur-shulchan-arukh", "kuzari")]
        )
        library.load_in_background()
        assert library.wait_for_background(timeout=120)
        assert library.failed() == ["kuzari"]
        assert library.is_loaded("kitzur-shulchan-arukh") and not library.is_loaded("kuzari")
