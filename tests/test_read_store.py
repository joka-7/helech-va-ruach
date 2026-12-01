"""Tests for app/read_store.py, against archives written by scripts/build_dataset.py."""

import importlib.util
import json
import sys
import zipfile
from pathlib import Path

import pytest

from app.read_store import (
    PageNotFoundError,
    ReadArchiveError,
    ReadStore,
    UnitNotFoundError,
    UnknownReadBookError,
    read_book_info,
)

_SPEC = importlib.util.spec_from_file_location(
    "build_dataset", Path(__file__).resolve().parent.parent / "scripts" / "build_dataset.py"
)
build_dataset = importlib.util.module_from_spec(_SPEC)
sys.modules["build_dataset"] = build_dataset
_SPEC.loader.exec_module(build_dataset)


def _dataset() -> dict:
    return {
        "source": "https://example.org",
        "textSource": "Ed",
        "license": "Public Domain",
        "otherLicenses": [],
        "wordCount": 3,
        "units": [
            {
                "he": "ספר, הקדמה",
                "en": "B, Intro",
                "workHe": "ספר",
                "work": "B",
                "sefariaTitle": "B, Intro",
                "citationScheme": "section",
                "version": "v1",
                "sections": [{"ref": [1], "segments": ["א"]}],
            },
            {
                "he": "ספר",
                "en": "B",
                "workHe": "ספר",
                "work": "B",
                "sefariaTitle": "B",
                "citationScheme": "chapter",
                "version": "v1",
                "sections": [
                    {"ref": [1, 1], "segments": ["ב"]},
                    {"ref": [1, 2], "segments": ["ג"]},
                    {"ref": [3, 1], "segments": ["ד"]},
                ],
            },
        ],
    }


def _write(directory: Path, book_id: str, order: int, **overrides) -> Path:
    entry = {
        "id": book_id,
        "he": "ספר",
        "en": book_id,
        "group": "mussar",
        "licensePreference": ["Public Domain"],
        "texts": ["B"],
        **overrides,
    }
    path = directory / f"{book_id}.zip"
    build_dataset.write_read_archive(path, _dataset(), build_dataset.spec_from_entry(entry), order)
    return path


class TestReadBookInfo:
    def test_reads_the_header_the_builder_wrote(self, tmp_path):
        book = read_book_info(_write(tmp_path, "b", 3))
        assert (book.id, book.group, book.order, book.license) == (
            "b",
            "mussar",
            3,
            "Public Domain",
        )
        assert [(u.he, u.page_kind, u.pages) for u in book.units] == [
            ("ספר, הקדמה", "block", (1,)),
            ("ספר", "chapter", (1, 3)),
        ]

    def test_rejects_a_file_that_is_not_a_zip(self, tmp_path):
        path = tmp_path / "b.zip"
        path.write_text("not a zip")
        with pytest.raises(ReadArchiveError):
            read_book_info(path)

    def test_rejects_a_zip_with_no_header(self, tmp_path):
        path = tmp_path / "b.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("0/1.json", "{}")
        with pytest.raises(ReadArchiveError):
            read_book_info(path)

    def test_rejects_a_format_it_does_not_read(self, tmp_path):
        path = _write(tmp_path, "b", 0)
        with zipfile.ZipFile(path) as source:
            header = json.loads(source.read("header.json"))
        header["format"] = 99
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("header.json", json.dumps(header))
        with pytest.raises(ReadArchiveError, match="format"):
            read_book_info(path)

    def test_rejects_an_archive_named_for_another_book(self, tmp_path):
        path = _write(tmp_path, "b", 0)
        path.rename(tmp_path / "other.zip")
        with pytest.raises(ReadArchiveError, match="holds the book"):
            read_book_info(tmp_path / "other.zip")


class TestPageLicenses:
    def test_a_pages_own_license_survives_the_archive(self, tmp_path):
        dataset = _dataset()
        dataset["units"][1]["pageLicenses"] = {"3": "CC-BY-SA"}
        path = tmp_path / "b.zip"
        spec = build_dataset.spec_from_entry(
            {
                "id": "b",
                "he": "ספר",
                "en": "b",
                "group": "mussar",
                "licensePreference": ["Public Domain"],
                "texts": ["B"],
            }
        )
        build_dataset.write_read_archive(path, dataset, spec, 0)
        book = read_book_info(path)
        assert dict(book.units[1].page_licenses) == {3: "CC-BY-SA"}
        assert dict(book.units[0].page_licenses) == {}


class TestCommentaries:
    def _commentary(self, directory):
        dataset = _dataset()
        dataset["units"] = [
            {
                **dataset["units"][1],
                "he": "מפרש על ספר",
                "en": "Glossator on B",
                "commentsOn": "B",
            },
            {**dataset["units"][0], "he": "מפרש", "en": "Glossator", "commentsOn": None},
        ]
        entry = {
            "id": "gloss",
            "he": "מפרש",
            "en": "Glossator",
            "group": "commentary",
            "licensePreference": ["Public Domain"],
            "texts": ["G"],
            "commentaryOn": "b",
        }
        build_dataset.write_read_archive(
            directory / "gloss.zip", dataset, build_dataset.spec_from_entry(entry), 1
        )

    def test_a_unit_lists_the_commentaries_that_are_on_it(self, tmp_path):
        _write(tmp_path, "b", 0)
        self._commentary(tmp_path)
        store = ReadStore(tmp_path)
        assert [(book.id, index) for book, index in store.commentaries_for("b", "B")] == [
            ("gloss", 0)
        ]

    def test_names_are_compared_without_regard_to_case(self, tmp_path):
        _write(tmp_path, "b", 0)
        self._commentary(tmp_path)
        assert ReadStore(tmp_path).commentaries_for("b", "b")

    @pytest.mark.parametrize(("book", "unit"), [("b", "Other"), ("gloss", "B"), ("nope", "B")])
    def test_a_unit_nothing_comments_on_has_none(self, tmp_path, book, unit):
        _write(tmp_path, "b", 0)
        self._commentary(tmp_path)
        assert ReadStore(tmp_path).commentaries_for(book, unit) == []

    def test_a_commentary_remembers_which_book_it_is_on(self, tmp_path):
        self._commentary(tmp_path)
        assert read_book_info(tmp_path / "gloss.zip").commentary_on == "b"


class TestNotes:
    def test_a_sections_notes_survive_the_archive_and_are_read_with_the_page(self, tmp_path):
        dataset = _dataset()
        dataset["units"][1]["sections"][0]["notes"] = {"gloss": [1, 2]}
        dataset["units"][1]["sections"][2]["notes"] = {"gloss": [3]}
        spec = build_dataset.spec_from_entry(
            {
                "id": "b",
                "he": "ספר",
                "en": "b",
                "group": "mussar",
                "licensePreference": ["Public Domain"],
                "texts": ["B"],
            }
        )
        build_dataset.write_read_archive(tmp_path / "b.zip", dataset, spec, 0)
        store = ReadStore(tmp_path)
        index = store.unit_index("b", "ספר")
        assert dict(store.page("b", index, 1).notes) == {0: {"gloss": (1, 2)}}
        assert dict(store.page("b", index, 3).notes) == {0: {"gloss": (3,)}}

    def test_a_page_with_no_notes_has_none(self, tmp_path):
        _write(tmp_path, "b", 0)
        store = ReadStore(tmp_path)
        assert dict(store.page("b", store.unit_index("b", "ספר"), 1).notes) == {}


class TestReadStore:
    def test_lists_books_in_catalog_order_not_file_order(self, tmp_path):
        _write(tmp_path, "a", 2)
        _write(tmp_path, "z", 1)
        assert [book.id for book in ReadStore(tmp_path).books()] == ["z", "a"]

    @pytest.mark.parametrize("directory", ["missing", "empty"])
    def test_a_missing_or_empty_directory_stops_startup(self, tmp_path, directory):
        (tmp_path / "empty").mkdir()
        with pytest.raises(ReadArchiveError, match="no reading archives"):
            ReadStore(tmp_path / directory)

    def test_reads_one_page_as_refs_and_text(self, tmp_path):
        _write(tmp_path, "b", 0)
        store = ReadStore(tmp_path)
        index = store.unit_index("b", "ספר")
        assert store.page("b", index, 1).sections == (((1, 1), "ב"), ((1, 2), "ג"))
        assert store.page("b", index, 3).sections == (((3, 1), "ד"),)

    def test_a_book_the_store_lacks_is_unknown(self, tmp_path):
        _write(tmp_path, "b", 0)
        with pytest.raises(UnknownReadBookError):
            ReadStore(tmp_path).book("nope")

    def test_a_unit_the_book_lacks_is_not_found(self, tmp_path):
        _write(tmp_path, "b", 0)
        with pytest.raises(UnitNotFoundError):
            ReadStore(tmp_path).unit_index("b", "אין")

    def test_a_page_the_unit_lacks_is_not_found(self, tmp_path):
        _write(tmp_path, "b", 0)
        store = ReadStore(tmp_path)
        with pytest.raises(PageNotFoundError):
            store.page("b", store.unit_index("b", "ספר"), 2)


class TestScan:
    def test_walks_every_page_of_the_book_in_reading_order(self, tmp_path):
        _write(tmp_path, "b", 0)
        found = [(unit, page) for unit, page, _ in ReadStore(tmp_path).scan("b")]
        assert found == [(0, 1), (1, 1), (1, 3)]

    def test_can_be_limited_to_one_unit(self, tmp_path):
        _write(tmp_path, "b", 0)
        found = [(unit, page) for unit, page, _ in ReadStore(tmp_path).scan("b", unit_index=1)]
        assert found == [(1, 1), (1, 3)]

    def test_a_book_the_store_lacks_is_unknown(self, tmp_path):
        _write(tmp_path, "b", 0)
        with pytest.raises(UnknownReadBookError):
            list(ReadStore(tmp_path).scan("zzz"))


class TestPeriod:
    def test_a_books_period_comes_from_the_periods_it_is_given(self, tmp_path):
        _write(tmp_path, "b", 0)
        assert ReadStore(tmp_path, periods={"b": "modern"}).book("b").period == "modern"

    def test_a_book_without_one_has_none(self, tmp_path):
        _write(tmp_path, "b", 0)
        assert ReadStore(tmp_path).book("b").period is None
