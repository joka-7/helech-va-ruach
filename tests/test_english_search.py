"""Tests for app/english_search.py and /api/search?lang=en, on a small archive and the real ones."""

import gc
import json
import warnings
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.english_search import (
    EnglishHit,
    EnglishSearchError,
    EnglishSearchIndex,
    empty_group,
    kwic,
    query_words,
)
from app.main import app

PAGES = {
    "0/1.json": [
        [[1], "From when do we read? In the evening."],
        [[2], ""],
        [[3], "Love your neighbor."],
    ],
    "1/1.json": [[[1], "The rabbis loved Shabbat."]],
    "1/2.json": [[[1, 4], "Shabbat begins at dusk; love of Shabbat."]],
}


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    path = tmp_path / "read-en"
    path.mkdir()
    with zipfile.ZipFile(path / "book.zip", "w") as out:
        out.writestr("header.json", json.dumps({"id": "book", "units": []}))
        for name, sections in PAGES.items():
            out.writestr(name, json.dumps({"sections": sections}))
    return path


@pytest.fixture
def index(directory: Path, tmp_path: Path) -> EnglishSearchIndex:
    return EnglishSearchIndex(directory, tmp_path / "cache")


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


class TestQueryWords:
    @pytest.mark.parametrize(
        ("raw", "words"),
        [
            ("Love your Neighbor", ("love", "your", "neighbor")),
            ('"don\'t" stop!', ("don't", "stop")),
            ("שבת", ()),
            ("", ()),
        ],
    )
    def test_lowercases_and_drops_punctuation_and_other_scripts(self, raw, words):
        assert query_words(raw) == words


class TestEnglishSearchIndex:
    def test_finds_a_word_in_reading_order_with_its_place(self, index):
        total, hits = index.search("book", ("shabbat",), None, 10, 0)
        assert total == 2
        assert hits == [EnglishHit(1, 1, (1,)), EnglishHit(1, 2, (1, 4))]

    def test_finds_other_forms_of_a_word(self, index):
        assert index.search("book", ("love",), None, 10, 0)[0] == 3

    def test_finds_words_only_in_a_row_as_a_phrase(self, index):
        assert index.search("book", ("love", "your", "neighbor"), None, 10, 0)[0] == 1
        assert index.search("book", ("neighbor", "love"), None, 10, 0)[0] == 0

    def test_counts_every_match_but_returns_the_slice_asked_for(self, index):
        total, hits = index.search("book", ("love",), None, 1, 1)
        assert (total, hits) == (3, [EnglishHit(1, 1, (1,))])

    def test_can_be_limited_to_one_unit(self, index):
        total, hits = index.search("book", ("love",), 1, 10, 0)
        assert (total, {hit.unit for hit in hits}) == (2, {1})

    @pytest.mark.parametrize(
        ("book", "words"),
        [
            ("book", ()),
            ("book", ("nothing", "like", "this")),
            ("other", ("love",)),  # no translation of this book
            ("../book", ("love",)),  # not a book id
        ],
    )
    def test_finds_nothing_for_no_words_unknown_words_or_an_untranslated_book(
        self, index, book, words
    ):
        assert index.search(book, words, None, 10, 0) == (0, [])

    def test_does_not_read_a_query_as_search_syntax(self, index):
        assert index.search("book", ("love", "or", "NOT"), None, 10, 0)[0] == 0

    def test_reads_the_text_of_a_hit_and_nothing_for_a_missing_one(self, index):
        assert index.paragraph("book", EnglishHit(1, 1, (1,))) == "The rabbis loved Shabbat."
        assert index.paragraph("book", EnglishHit(9, 1, (1,))) is None
        assert index.paragraph("book", EnglishHit(1, 1, (7,))) is None

    def test_reuses_its_file_until_the_archive_changes(self, directory, tmp_path):
        cache = tmp_path / "cache"
        EnglishSearchIndex(directory, cache).search("book", ("love",), None, 1, 0)
        built = (cache / "helech-va-ruach-en-book.sqlite").stat().st_mtime_ns
        EnglishSearchIndex(directory, cache).search("book", ("love",), None, 1, 0)
        assert (cache / "helech-va-ruach-en-book.sqlite").stat().st_mtime_ns == built
        with zipfile.ZipFile(directory / "book.zip", "a") as out:
            out.writestr("1/3.json", json.dumps({"sections": [[[1], "Another love."]]}))
        assert EnglishSearchIndex(directory, cache).search("book", ("love",), None, 10, 0)[0] == 4

    def test_closes_every_database_connection_it_opens(self, directory, tmp_path):
        # Arrange: a cache the second index finds already built, so building, checking and
        # searching all open a connection.
        cache = tmp_path / "cache"
        make = lambda: EnglishSearchIndex(directory, cache)  # noqa: E731

        # Act
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            make().search("book", ("love",), None, 1, 0)
            make().search("book", ("love",), None, 1, 0)
            gc.collect()

        # Assert
        assert [w for w in caught if issubclass(w.category, ResourceWarning)] == []

    def test_raises_when_the_archive_is_not_readable(self, directory, tmp_path):
        (directory / "broken.zip").write_bytes(b"not a zip")
        with pytest.raises(EnglishSearchError):
            EnglishSearchIndex(directory, tmp_path / "cache").search(
                "broken", ("love",), None, 1, 0
            )


class TestKwic:
    @pytest.mark.parametrize(
        ("text", "words", "expected"),
        [
            ("a b c Love your neighbor d e", ("love", "your"), ("b c", "Love your", "neighbor d")),
            ("He loved it", ("love",), ("He", "loved", "it")),
            ("Nothing here at all", ("zebra",), ("", "", "Nothing here")),
        ],
    )
    def test_shows_the_words_around_the_first_match(self, text, words, expected):
        assert kwic(text, words, 2, 2) == expected


class TestEmptyGroup:
    def test_has_no_results_and_knows_if_it_was_a_phrase(self):
        group = empty_group(" two words ")
        assert (group["query"], group["isPhrase"], group["total"], group["results"]) == (
            "two words",
            True,
            0,
            [],
        )


class TestEnglishSearchEndpoint:
    def test_gives_results_shaped_like_the_hebrew_ones(self, client):
        book = client.get("/api/books").json()["default"]
        group = client.get(
            "/api/search", params={"q": "Sabbath", "lang": "en", "book": book, "limit": 3}
        ).json()["groups"][0]
        assert group["total"] >= 1
        first = group["results"][0]
        assert first["lang"] == "en"
        assert first["fullParagraph"] and first["citationEn"] and first["ref"]

    def test_pages_through_the_same_results(self, client):
        params = {"q": "the", "lang": "en"}

        def places(offset):
            body = client.get("/api/search", params={**params, "limit": 2, "offset": offset})
            results = body.json()["groups"][0]["results"]
            return [(*r["ref"], r["unit"]["he"]) for r in results]

        first, second = places(0), places(2)
        assert len(first) == len(second) == 2
        assert not set(first) & set(second)

    def test_marks_which_books_have_an_english_translation(self, client):
        books = client.get("/api/books").json()["books"]
        assert all(isinstance(book["hasEnglish"], bool) for book in books)

    def test_finds_nothing_for_an_unknown_unit_of_a_book(self, client):
        body = client.get(
            "/api/search", params={"q": "the", "lang": "en", "unit": "אין כזה"}
        ).json()
        assert body["groups"][0]["total"] == 0

    @pytest.mark.parametrize("q", ["שבת", "   ", ",", "!!!"])
    def test_refuses_a_query_without_english_words(self, client, q):
        assert client.get("/api/search", params={"q": q, "lang": "en"}).status_code == 400

    def test_still_searches_hebrew_by_default(self, client):
        body = client.get("/api/search", params={"q": "שבת", "limit": 1}).json()
        assert "lang" not in body["groups"][0]["results"][0]


class TestEnglishSearchIndexCache:
    def test_raises_when_the_index_cannot_be_written(self, directory, tmp_path):
        blocked = tmp_path / "blocked"
        blocked.write_text("a file, not a directory")
        with pytest.raises(EnglishSearchError):
            EnglishSearchIndex(directory, blocked).search("book", ("love",), None, 1, 0)
