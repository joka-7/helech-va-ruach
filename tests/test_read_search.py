"""Tests for app/read_search.py, against archives written by scripts/build_dataset.py."""

import importlib.util
import sys
from pathlib import Path

import pytest

from app.read_search import find_in_text, search_book
from app.read_store import ReadStore
from app.search import Query

_SPEC = importlib.util.spec_from_file_location(
    "build_dataset", Path(__file__).resolve().parent.parent / "scripts" / "build_dataset.py"
)
build_dataset = importlib.util.module_from_spec(_SPEC)
sys.modules["build_dataset"] = build_dataset
_SPEC.loader.exec_module(build_dataset)

ROWS = {
    "ספר א": [
        ([1, 1], "אמר רבי עקיבא כל התורה כולה"),
        ([1, 2], "ואמר רבי ישמעאל דבר אחר"),
        ([2, 1], "אין כאן דבר"),
    ],
    "ספר ב": [([1, 1], "אמר רבי עקיבא שוב")],
}


@pytest.fixture
def store(tmp_path):
    units = [
        {
            "he": he,
            "en": he,
            "workHe": "ספר",
            "work": "B",
            "sefariaTitle": he,
            "citationScheme": "chapter",
            "version": "v1",
            "sections": [{"ref": ref, "segments": [text]} for ref, text in rows],
        }
        for he, rows in ROWS.items()
    ]
    dataset = {
        "source": "https://example.org",
        "textSource": "Ed",
        "license": "Public Domain",
        "otherLicenses": [],
        "wordCount": 1,
        "units": units,
    }
    spec = build_dataset.spec_from_entry(
        {
            "id": "b",
            "he": "ספר",
            "en": "B",
            "group": "mussar",
            "licensePreference": ["Public Domain"],
            "texts": ["B"],
        }
    )
    build_dataset.write_read_archive(tmp_path / "b.zip", dataset, spec, 0)
    return ReadStore(tmp_path)


class TestFindInText:
    @pytest.mark.parametrize(
        ("query", "found"),
        [
            ("רבי", [("exact", "רבי")] * 2),
            ("אמר", [("exact", "אמר"), ("withPrefix", "ואמר")]),
            ("רבי עקיבא", [("exact", "רבי עקיבא")]),
            ("עקיבא רבי", []),
            ("שלום", []),
        ],
    )
    def test_finds_a_word_or_phrase_with_an_attached_prefix_on_its_first_word(self, query, found):
        text = "אמר רבי עקיבא ואמר רבי ישמעאל"
        hits = find_in_text(text, Query.parse(query).words_norm, before=1, after=1)
        assert [(kind, match) for kind, _, match, _ in hits] == found

    @pytest.mark.parametrize(
        ("query", "found"),
        [
            ("אָמַר", [("exact", "אָמַר"), ("withPrefix", "וְאָמַר")]),
            ("אֲמַר", []),
            ("אָמַר רִבִּי", [("exact", "אָמַר רִבִּי"), ("withPrefix", "וְאָמַר רִבִּי")]),
            ("אָמַר רִבֵּי", []),
            ("אמר רִבִּי עקיבא", [("exact", "אָמַר רִבִּי עֲקִיבָא")]),
            ("וְאָמַר", [("exact", "וְאָמַר")]),
        ],
    )
    def test_a_pointed_word_finds_only_that_vocalization(self, query, found):
        text = "אָמַר רִבִּי עֲקִיבָא וְאָמַר רִבִּי יִשְׁמָעֵאל"
        q = Query.parse(query)
        hits = find_in_text(text, q.words_norm, before=0, after=0, pointed=q.pointed)
        assert [(kind, match) for kind, _, match, _ in hits] == found

    def test_a_word_printed_without_niqqud_agrees_with_any_vowels(self):
        q = Query.parse("אָמַר")
        hits = find_in_text("אמר רבי", q.words_norm, before=0, after=0, pointed=q.pointed)
        assert [match for _, _, match, _ in hits] == ["אמר"]

    def test_gives_the_words_around_the_match(self):
        [(_, before, match, after)] = find_in_text(
            "אחד שניים שלושה ארבעה חמישה", Query.parse("שלושה").words_norm, before=2, after=1
        )
        assert (before, match, after) == ("אחד שניים", "שלושה", "ארבעה")


class TestSearchBook:
    def test_finds_hits_in_reading_order_with_where_they_are(self, store):
        hits, more = search_book(store, "b", Query.parse("אמר"))
        assert [(h.unit_index, h.page, h.ref, h.kind) for h in hits] == [
            (0, 1, (1, 1), "exact"),
            (0, 1, (1, 2), "withPrefix"),
            (1, 1, (1, 1), "exact"),
        ]
        assert more is False

    def test_can_be_limited_to_one_unit(self, store):
        hits, _ = search_book(store, "b", Query.parse("אמר"), unit_index=1)
        assert [h.unit_index for h in hits] == [1]

    @pytest.mark.parametrize(
        ("limit", "offset", "pages", "more"),
        [(2, 0, [(0, 1), (0, 1)], True), (2, 2, [(1, 1)], False), (5, 3, [], False)],
    )
    def test_pages_through_the_hits(self, store, limit, offset, pages, more):
        hits, has_more = search_book(store, "b", Query.parse("אמר"), limit=limit, offset=offset)
        assert [(h.unit_index, h.page) for h in hits] == pages
        assert has_more is more
