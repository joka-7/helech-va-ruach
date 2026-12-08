"""Tests for scripts/build_english.py, on synthetic data (no network)."""

import json
import zipfile

import pytest

from scripts import build_english as build
from scripts.build_dataset import SPECS


def unit(he: str, refs: list[list[int]]) -> dict:
    return {
        "he": he,
        "version": "v",
        "license": "CC-BY",
        "citationScheme": "chapter-segment",
        "sections": [{"ref": ref, "segments": [f"text {ref}"]} for ref in refs],
    }


HEBREW = {"א": {(1, 1): 0, (1, 2): 0}, "ב": {(1, 1): 1}}


class TestMatchUnits:
    @pytest.mark.parametrize(
        ("translated", "kept", "matched"),
        [
            ([unit("א", [[1, 1], [1, 2]])], {0: 2}, 2),
            ([unit("א", [[1, 1], [9, 9]])], {0: 1}, 1),  # a ref the Hebrew lacks is dropped
            ([unit("ג", [[1, 1]])], {}, 0),  # a unit the Hebrew lacks
            ([unit("א", [[1, 1]]), unit("ב", [[1, 1]])], {0: 1, 1: 1}, 2),
        ],
    )
    def test_keeps_the_sections_the_hebrew_has_the_same_ref_for(self, translated, kept, matched):
        found, count = build.match_units(translated, HEBREW)
        assert {index: len(u["sections"]) for index, u in found.items()} == kept
        assert count == matched


class TestWriteEnglishArchive:
    def test_writes_a_header_and_a_member_per_page_under_the_hebrew_unit_index(self, tmp_path):
        target = tmp_path / "x.zip"
        kept = {2: unit("א", [[1, 1], [2, 1]])}
        build.write_english_archive(target, next(iter(SPECS.values())), kept)
        with zipfile.ZipFile(target) as archive:
            header = json.loads(archive.read("header.json"))
            page = json.loads(archive.read("2/2.json"))
        assert header["units"] == [
            {"index": 2, "he": "א", "version": "v", "license": "CC-BY", "pages": [1, 2]}
        ]
        assert page["sections"] == [[[2, 1], "text [2, 1]"]]


class TestHebrewSections:
    def test_a_book_without_a_reading_archive_is_an_error(self):
        with pytest.raises(build.EnglishBuildError, match="no reading archive"):
            build.hebrew_sections("no-such-book")

    def test_gives_the_refs_of_a_real_book_by_unit(self):
        refs = build.hebrew_sections("kuzari")
        assert (1, 1) in next(iter(refs.values()))
