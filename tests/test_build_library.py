"""Tests for scripts/build_library.py: the book list shipped with the page."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app, read_store

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "build_library", ROOT / "scripts" / "build_library.py"
)
build_library = importlib.util.module_from_spec(_SPEC)
sys.modules["build_library"] = build_library
_SPEC.loader.exec_module(build_library)

client = TestClient(app)

_CATALOG = json.loads((ROOT / "scripts" / "catalog.json").read_text(encoding="utf-8"))
CATALOG_CORE = {entry["id"]: entry["core"] for entry in _CATALOG if "core" in entry}
CATALOG_ALIASES = {entry["id"]: entry["aliases"] for entry in _CATALOG if "aliases" in entry}
CATALOG_AUTHORS = {entry["id"]: entry["author"] for entry in _CATALOG if "author" in entry}


@pytest.fixture(scope="module")
def shipped():
    return json.loads((build_library.OUT).read_text(encoding="utf-8"))["books"]


class TestShippedLibrary:
    def test_the_file_is_what_the_archives_give_now(self):
        periods = json.loads((ROOT / "data" / "periods.json").read_text(encoding="utf-8"))
        assert build_library.OUT.read_text(encoding="utf-8") == build_library.render(
            build_library.library_data(
                read_store, periods, CATALOG_CORE, CATALOG_ALIASES, CATALOG_AUTHORS
            )
        ), "rebuild with: python scripts/build_library.py"

    def test_it_lists_the_books_the_api_lists_with_the_same_fields(self, shipped):
        api = client.get("/api/library").json()["books"]
        assert [b["id"] for b in shipped] == [b["id"] for b in api]
        keep = ("he", "en", "group", "period", "license", "otherLicenses", "textSource", "source")
        for mine, theirs in zip(shipped, api, strict=True):
            assert {k: mine[k] for k in keep} == {k: theirs[k] for k in keep}

    @pytest.mark.parametrize("book", ["kuzari", "kaf-hachayim", "peninei-halakhah"])
    def test_a_books_units_are_what_the_api_gives(self, shipped, book):
        mine = next(b for b in shipped if b["id"] == book)["unitList"]
        theirs = client.get("/api/read/units", params={"book": book}).json()["units"]
        assert mine == theirs


class TestCoreBooks:
    def test_the_shulchan_arukh_leads_its_field_and_a_minor_book_is_not_core(self, shipped):
        by_id = {book["id"]: book for book in shipped}
        assert by_id["shulchan-arukh"]["core"] == 1
        assert by_id["ohr-zarua"]["core"] is None

    def test_ranks_within_a_field_are_distinct(self, shipped):
        for group in {book["group"]["id"] for book in shipped}:
            ranks = [b["core"] for b in shipped if b["group"]["id"] == group and b["core"]]
            assert len(ranks) == len(set(ranks)), group


class TestAliases:
    def test_a_book_is_found_by_its_authors_abbreviation(self, shipped):
        by_id = {book["id"]: book for book in shipped}
        assert "רמב״ם" in by_id["mishneh-torah"]["aliases"]
        assert by_id["ohr-zarua"]["aliases"] == []

    def test_every_alias_is_a_non_empty_string_and_none_repeats_in_a_book(self, shipped):
        for book in shipped:
            assert all(isinstance(alias, str) and alias.strip() for alias in book["aliases"]), book[
                "id"
            ]
            assert len(book["aliases"]) == len(set(book["aliases"])), book["id"]


class TestAuthors:
    def test_a_book_names_its_author_in_both_languages(self, shipped):
        by_id = {book["id"]: book for book in shipped}
        assert by_id["tanya"]["author"] == {
            "he": "שניאור זלמן מליאדי",
            "en": "Shneur Zalman of Liadi",
        }
        assert by_id["kol-bo"]["author"] is None

    def test_every_author_has_a_name_in_both_languages(self, shipped):
        for book in shipped:
            author = book["author"]
            assert author is None or (author["he"].strip() and author["en"].strip()), book["id"]

    def test_one_person_is_spelled_one_way(self, shipped):
        hebrew_by_english = {}
        for book in shipped:
            if book["author"]:
                names = hebrew_by_english.setdefault(book["author"]["en"], set())
                names.add(book["author"]["he"])
        assert all(len(names) == 1 for names in hebrew_by_english.values())
