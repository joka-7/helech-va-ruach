"""Tests for app/translation_store.py, on archives written as scripts/build_english.py does."""

import json
import zipfile
from pathlib import Path

import pytest

from app.translation_store import TranslationStore


def write_archive(directory: Path, book_id: str = "b") -> None:
    header = {"id": book_id, "units": [{"index": 1, "he": "ב", "license": "CC-BY", "pages": [3]}]}
    page = {"sections": [[[3, 1], "First."], [[3, 2], "Second."]]}
    with zipfile.ZipFile(directory / f"{book_id}.zip", "w") as archive:
        archive.writestr("header.json", json.dumps(header))
        archive.writestr("1/3.json", json.dumps(page))


class TestTranslationStore:
    def test_lists_the_translated_books(self, tmp_path):
        write_archive(tmp_path, "b")
        assert TranslationStore(tmp_path).books() == {"b"}

    @pytest.mark.parametrize(
        ("book", "unit", "page", "found"),
        [
            ("b", 1, 3, True),
            ("b", 1, 4, False),  # a page the translation lacks
            ("b", 0, 3, False),  # a unit the translation lacks
            ("other", 1, 3, False),  # a book that is not translated
        ],
    )
    def test_gives_a_page_only_where_the_translation_has_it(
        self, tmp_path, book, unit, page, found
    ):
        write_archive(tmp_path)
        page_found = TranslationStore(tmp_path).page(book, unit, page)
        assert (page_found is not None) is found
        if found:
            assert page_found.license == "CC-BY"
            assert page_found.sections == {(3, 1): "First.", (3, 2): "Second."}

    def test_a_missing_directory_means_nothing_is_translated(self, tmp_path):
        store = TranslationStore(tmp_path / "none")
        assert store.books() == frozenset()
        assert store.page("b", 1, 3) is None

    def test_an_unreadable_header_stops_startup(self, tmp_path):
        (tmp_path / "b.zip").write_bytes(b"not a zip")
        with pytest.raises(ValueError, match=r"b\.zip"):
            TranslationStore(tmp_path)
